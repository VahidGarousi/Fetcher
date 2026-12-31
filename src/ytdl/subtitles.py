"""Subtitle/caption selection, cleaning, RTL BiDi formatting, dual-sub merge, and chapters."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
import html
import json
from pathlib import Path
import re
from typing import Literal

import httpx

from ytdl.models import Chapter, SubtitleTrack, SubtitleVariant, VideoInfo

SubtitleFormat = Literal["srt", "vtt", "txt"]

PREFERRED_VARIANT_EXTS = ("vtt", "srt", "json3", "srv3", "ttml")
RTL_LANG_PREFIXES = ("fa", "ar", "ur", "he", "ps")

RLE = "\u202b"
PDF = "\u202c"
UTF8_BOM = "\ufeff"

_TAG_RE = re.compile(r"<[^>]+>")
_TIME_LINE_RE = re.compile(
    r"^\s*((?:\d{1,2}:)?\d{2}:\d{2}[.,]\d{3})\s*-->\s*((?:\d{1,2}:)?\d{2}:\d{2}[.,]\d{3})"
)
_LATIN_OR_DIGIT_RE = re.compile(r"[A-Za-z0-9]")


@dataclass(frozen=True)
class SubtitleCue:
    """A single cleaned subtitle cue with second-based timestamps."""

    start: float
    end: float
    text: str


@dataclass(frozen=True)
class SelectedTrack:
    """Chosen subtitle track paired with its preferred downloadable variant."""

    track: SubtitleTrack
    variant: SubtitleVariant


class SubtitleDownloadError(RuntimeError):
    """Raised when downloading a subtitle track fails."""


def is_rtl_language(lang: str | None) -> bool:
    """Return True if ``lang`` represents an RTL language (e.g. Persian/Arabic)."""
    if not lang:
        return False
    base = lang.strip().lower().replace("_", "-").split("-", 1)[0]
    return base in RTL_LANG_PREFIXES


def _parse_timestamp(raw: str) -> float:
    cleaned = raw.strip().replace(",", ".")
    parts = cleaned.split(":")
    if len(parts) == 3:
        hours, mins, secs = int(parts[0]), int(parts[1]), float(parts[2])
        return hours * 3600.0 + mins * 60.0 + secs
    if len(parts) == 2:
        mins, secs = int(parts[0]), float(parts[1])
        return mins * 60.0 + secs
    return float(cleaned)


def _format_timestamp(seconds: float, *, sep: str) -> str:
    total_ms = max(0, int(round(seconds * 1000.0)))
    hours, rem = divmod(total_ms, 3_600_000)
    mins, rem = divmod(rem, 60_000)
    secs, ms = divmod(rem, 1000)
    return f"{hours:02d}:{mins:02d}:{secs:02d}{sep}{ms:03d}"


def _clean_text(raw: str) -> str:
    stripped = _TAG_RE.sub("", raw)
    unescaped = html.unescape(stripped)
    lines = [" ".join(line.split()) for line in unescaped.splitlines()]
    return "\n".join(line for line in lines if line)


def _pick_best_variant(track: SubtitleTrack) -> SubtitleVariant | None:
    by_ext = {v.ext.lower(): v for v in track.variants}
    for ext in PREFERRED_VARIANT_EXTS:
        if ext in by_ext:
            return by_ext[ext]
    return track.variants[0] if track.variants else None


def select_subtitle_tracks(
    info: VideoInfo, languages: Sequence[str]
) -> tuple[list[SelectedTrack], list[str]]:
    """Select tracks for ``languages``, preferring manual over auto-generated captions.

    Returns ``(selected_tracks, missing_languages)``.
    """
    manual = {t.lang.lower(): t for t in info.subtitles}
    auto = {t.lang.lower(): t for t in info.automatic_captions}
    selected: list[SelectedTrack] = []
    missing: list[str] = []
    seen_tracks: set[tuple[str, bool]] = set()

    for requested in languages:
        key = requested.strip().lower()
        if not key:
            continue
        track = manual.get(key) or auto.get(key)
        if track is None:
            # Match regional variants (e.g. "en" -> "en-US") while still preferring manual.
            track = next(
                (t for k, t in manual.items() if k.startswith(f"{key}-")),
                None,
            ) or next(
                (t for k, t in auto.items() if k.startswith(f"{key}-")),
                None,
            )
        if track is None:
            missing.append(requested.strip())
            continue
        variant = _pick_best_variant(track)
        if variant is None:
            missing.append(requested.strip())
            continue
        track_key = (track.lang.lower(), track.is_auto)
        if track_key in seen_tracks:
            continue
        seen_tracks.add(track_key)
        selected.append(SelectedTrack(track=track, variant=variant))

    return selected, missing


def deduplicate_cues(cues: Sequence[SubtitleCue]) -> list[SubtitleCue]:
    """Strip rolling duplicate progressive lines typical of YouTube auto-captions."""
    cleaned: list[SubtitleCue] = []
    prev_lines: list[str] = []
    for cue in cues:
        if cue.end <= cue.start:
            continue
        text = cue.text.strip()
        if not text:
            continue
        cur_lines = [line.strip() for line in text.splitlines() if line.strip()]
        if not cur_lines:
            continue
        # Remove lines already displayed in the immediately preceding rolling cue.
        deduped_lines: list[str] = []
        for line in cur_lines:
            if prev_lines and line == prev_lines[-1]:
                continue
            if line in prev_lines and len(cur_lines) > 1:
                continue
            deduped_lines.append(line)
        if not deduped_lines:
            prev_lines = cur_lines
            continue
        final_text = "\n".join(deduped_lines)
        if cleaned and cleaned[-1].text == final_text:
            # Extend previous cue window instead of emitting a duplicate.
            last = cleaned[-1]
            cleaned[-1] = SubtitleCue(start=last.start, end=max(last.end, cue.end), text=last.text)
        else:
            cleaned.append(SubtitleCue(start=cue.start, end=cue.end, text=final_text))
        prev_lines = cur_lines
    return cleaned


def parse_vtt_or_srt(content: str) -> list[SubtitleCue]:
    """Parse WebVTT or SRT subtitle text into deduplicated ``SubtitleCue`` items."""
    text = content.lstrip(UTF8_BOM).replace("\r\n", "\n").replace("\r", "\n")
    blocks = re.split(r"\n{2,}", text)
    raw_cues: list[SubtitleCue] = []
    for block in blocks:
        lines = [line for line in block.split("\n") if line.strip()]
        if not lines:
            continue
        header = lines[0].strip().upper()
        if header.startswith(("WEBVTT", "NOTE", "STYLE", "REGION")):
            continue
        time_idx = -1
        match = None
        for idx, line in enumerate(lines):
            candidate = _TIME_LINE_RE.match(line)
            if candidate:
                time_idx = idx
                match = candidate
                break
        if match is None or time_idx < 0:
            continue
        start = _parse_timestamp(match.group(1))
        end = _parse_timestamp(match.group(2))
        body = "\n".join(lines[time_idx + 1 :])
        cleaned = _clean_text(body)
        if cleaned and end > start:
            raw_cues.append(SubtitleCue(start=start, end=end, text=cleaned))
    return deduplicate_cues(raw_cues)


def parse_json3(content: str) -> list[SubtitleCue]:
    """Parse YouTube ``json3`` caption payload into deduplicated ``SubtitleCue`` items."""
    payload = json.loads(content.lstrip(UTF8_BOM))
    raw_cues: list[SubtitleCue] = []
    for event in payload.get("events") or []:
        if not isinstance(event, dict):
            continue
        segs = event.get("segs")
        if not isinstance(segs, list):
            continue
        start_ms = event.get("tStartMs")
        dur_ms = event.get("dDurationMs")
        if start_ms is None or dur_ms is None:
            continue
        text = "".join(str(seg.get("utf8") or "") for seg in segs if isinstance(seg, dict))
        cleaned = _clean_text(text)
        start = float(start_ms) / 1000.0
        end = (float(start_ms) + float(dur_ms)) / 1000.0
        if cleaned and end > start:
            raw_cues.append(SubtitleCue(start=start, end=end, text=cleaned))
    return deduplicate_cues(raw_cues)


def parse_subtitle_content(content: str, ext: str) -> list[SubtitleCue]:
    """Parse subtitle content by variant extension (``vtt``, ``srt``, ``json3``)."""
    normalized = ext.lower().lstrip(".")
    if normalized == "json3":
        return parse_json3(content)
    return parse_vtt_or_srt(content)


def apply_rtl_bidi(text: str, lang: str | None) -> str:
    """Wrap RTL lines containing mixed Latin/digits/punctuation with RLE/PDF markers."""
    if not is_rtl_language(lang):
        return text
    out_lines: list[str] = []
    for line in text.splitlines():
        if not line:
            continue
        if line.startswith(RLE) and line.endswith(PDF):
            out_lines.append(line)
        elif _LATIN_OR_DIGIT_RE.search(line) or any(ch in line for ch in ".,!?;:()[]"):
            out_lines.append(f"{RLE}{line}{PDF}")
        else:
            out_lines.append(line)
    return "\n".join(out_lines)


def format_srt(cues: Sequence[SubtitleCue], *, lang: str | None = None) -> str:
    """Render cues as SRT text, applying RTL BiDi markers when ``lang`` is RTL."""
    blocks: list[str] = []
    for idx, cue in enumerate(cues, start=1):
        start = _format_timestamp(cue.start, sep=",")
        end = _format_timestamp(cue.end, sep=",")
        body = apply_rtl_bidi(cue.text, lang)
        blocks.append(f"{idx}\n{start} --> {end}\n{body}")
    return ("\n\n".join(blocks) + "\n") if blocks else ""


def format_vtt(cues: Sequence[SubtitleCue], *, lang: str | None = None) -> str:
    """Render cues as WebVTT text."""
    blocks: list[str] = ["WEBVTT"]
    for cue in cues:
        start = _format_timestamp(cue.start, sep=".")
        end = _format_timestamp(cue.end, sep=".")
        body = apply_rtl_bidi(cue.text, lang)
        blocks.append(f"{start} --> {end}\n{body}")
    return "\n\n".join(blocks) + "\n"


def format_txt(cues: Sequence[SubtitleCue]) -> str:
    """Render deduplicated cues as a plain-text transcript without timestamps."""
    return ("\n".join(cue.text for cue in cues if cue.text.strip()) + "\n") if cues else ""


def export_subtitles(
    cues: Sequence[SubtitleCue],
    output_path: Path,
    *,
    fmt: SubtitleFormat = "srt",
    lang: str | None = None,
    bom: bool = False,
) -> Path:
    """Write cleaned subtitles to disk as UTF-8 (with optional UTF-8 BOM)."""
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    if fmt == "vtt":
        rendered = format_vtt(cues, lang=lang)
    elif fmt == "txt":
        rendered = format_txt(cues)
    else:
        rendered = format_srt(cues, lang=lang)
    encoding = "utf-8-sig" if bom else "utf-8"
    output_path.write_text(rendered, encoding=encoding)
    return output_path


def _overlap_ratio(primary: SubtitleCue, secondary: SubtitleCue) -> float:
    overlap = min(primary.end, secondary.end) - max(primary.start, secondary.start)
    if overlap <= 0:
        return 0.0
    shorter = max(min(primary.end - primary.start, secondary.end - secondary.start), 1e-6)
    return overlap / shorter


def merge_dual_language_srt(
    primary_cues: Sequence[SubtitleCue],
    secondary_cues: Sequence[SubtitleCue],
    *,
    primary_lang: str,
    secondary_lang: str,
    min_overlap: float = 0.2,
) -> str:
    """Merge primary and secondary cues into dual-language SRT (primary on top)."""
    blocks: list[str] = []
    for idx, p_cue in enumerate(primary_cues, start=1):
        matches = [
            s_cue for s_cue in secondary_cues if _overlap_ratio(p_cue, s_cue) >= min_overlap
        ]
        if not matches and secondary_cues:
            midpoint = (p_cue.start + p_cue.end) / 2.0
            covering = [s for s in secondary_cues if s.start <= midpoint <= s.end]
            matches = covering
        primary_text = apply_rtl_bidi(p_cue.text, primary_lang)
        lines = [primary_text]
        if matches:
            secondary_joined = " ".join(
                line for m in matches for line in m.text.splitlines() if line.strip()
            )
            if secondary_joined:
                lines.append(apply_rtl_bidi(secondary_joined, secondary_lang))
        start = _format_timestamp(p_cue.start, sep=",")
        end = _format_timestamp(p_cue.end, sep=",")
        blocks.append(f"{idx}\n{start} --> {end}\n" + "\n".join(lines))
    return ("\n\n".join(blocks) + "\n") if blocks else ""


def _escape_ffmetadata(value: str) -> str:
    return (
        value.replace("\\", "\\\\")
        .replace("=", "\\=")
        .replace(";", "\\;")
        .replace("#", "\\#")
        .replace("\n", "\\\n")
    )


def format_chapters_ffmetadata(chapters: Sequence[Chapter]) -> str:
    """Serialize chapter entries into valid ``;FFMETADATA1`` text."""
    lines = [";FFMETADATA1"]
    for chapter in chapters:
        start_ms = max(0, int(round(chapter.start_seconds * 1000.0)))
        end_ms = max(start_ms + 1, int(round(chapter.end_seconds * 1000.0)))
        lines.extend(
            [
                "",
                "[CHAPTER]",
                "TIMEBASE=1/1000",
                f"START={start_ms}",
                f"END={end_ms}",
                f"title={_escape_ffmetadata(chapter.title)}",
            ]
        )
    return "\n".join(lines) + "\n"


def download_subtitle_track(
    selected: SelectedTrack,
    *,
    timeout: float = 20.0,
    proxy_url: str | None = None,
    client: httpx.Client | None = None,
) -> list[SubtitleCue]:
    """Fetch and parse a selected subtitle variant via HTTP."""
    owns_client = client is None
    if owns_client:
        kwargs: dict[str, object] = {"follow_redirects": True, "timeout": timeout}
        cleaned_proxy = proxy_url.strip() if proxy_url else None
        if cleaned_proxy:
            kwargs["proxy"] = cleaned_proxy
        http = httpx.Client(**kwargs)  # type: ignore[arg-type]
    else:
        http = client
    assert http is not None
    try:
        response = http.get(selected.variant.url)
        response.raise_for_status()
        return parse_subtitle_content(response.text, selected.variant.ext)
    except (httpx.HTTPError, OSError, ValueError) as exc:
        raise SubtitleDownloadError(
            f"Failed to download {selected.track.lang} subtitle: {exc}"
        ) from exc
    finally:
        if owns_client:
            http.close()
