"""Direct yt-dlp backend adapter supporting multiple YouTube player clients."""

from __future__ import annotations

from collections.abc import Callable
import json
from pathlib import Path
import subprocess
import time
from typing import Any

from ytdl.errors import (
    AuthRequiredError,
    BackendError,
    FormatNotFoundError,
    NetworkTimeoutError,
    classify_ytdlp_error,
)
from ytdl.models import (
    Chapter,
    FormatKind,
    ImageAsset,
    MediaFormat,
    ProbeResult,
    ResolvedStream,
    StreamRef,
    SubtitleTrack,
    SubtitleVariant,
    VideoInfo,
    match_fallback_format,
    normalize_acodec_family,
    normalize_dynamic_range,
    normalize_vcodec_family,
)
from ytdl.platforms import (
    detect_platform,
    is_instagram_carousel_candidate,
    is_instagram_story_url,
    resolve_images_with_gallery_dl,
)

VALID_PLAYER_CLIENTS = ("default", "web", "ios", "android", "tv", "mweb")
DEFAULT_TIMEOUT_SECONDS = 30.0

RunnerFn = Callable[[list[str]], subprocess.CompletedProcess[str]]


def _default_runner(cmd: list[str], timeout: float) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )


def _classify_format_kind(raw: dict[str, Any]) -> FormatKind | None:
    vcodec = raw.get("vcodec") or "none"
    acodec = raw.get("acodec") or "none"
    ext = (raw.get("ext") or "").lower()
    if ext == "mhtml" or raw.get("protocol") == "mhtml":
        return None
    has_video = vcodec != "none"
    has_audio = acodec != "none"
    if has_video and has_audio:
        return "progressive"
    if has_video:
        return "video"
    if has_audio:
        return "audio"
    return None


def _parse_year(upload_date: str | None) -> int | None:
    if upload_date and len(upload_date) >= 4 and upload_date[:4].isdigit():
        return int(upload_date[:4])
    return None


def _normalize_subtitle_map(
    raw_map: Any, *, is_auto: bool
) -> tuple[SubtitleTrack, ...]:
    if not isinstance(raw_map, dict):
        return ()
    tracks: list[SubtitleTrack] = []
    for lang, raw_entries in raw_map.items():
        if not isinstance(raw_entries, list):
            continue
        variants: list[SubtitleVariant] = []
        track_name: str | None = None
        for entry in raw_entries:
            if not isinstance(entry, dict):
                continue
            url = entry.get("url")
            ext = entry.get("ext")
            if not url or not ext:
                continue
            name = str(entry["name"]) if entry.get("name") else None
            if track_name is None and name is not None:
                track_name = name
            variants.append(SubtitleVariant(ext=str(ext).lower(), url=str(url), name=name))
        if variants:
            tracks.append(
                SubtitleTrack(
                    lang=str(lang),
                    is_auto=is_auto,
                    variants=tuple(variants),
                    name=track_name,
                )
            )
    return tuple(tracks)


def _normalize_chapters(raw_chapters: Any) -> tuple[Chapter, ...]:
    if not isinstance(raw_chapters, list):
        return ()
    chapters: list[Chapter] = []
    for entry in raw_chapters:
        if not isinstance(entry, dict):
            continue
        start = entry.get("start_time")
        end = entry.get("end_time")
        if start is None or end is None:
            continue
        chapters.append(
            Chapter(
                start_seconds=float(start),
                end_seconds=float(end),
                title=str(entry.get("title") or "").strip(),
            )
        )
    chapters.sort(key=lambda c: (c.start_seconds, c.end_seconds))
    return tuple(chapters)


def normalize_ytdlp_info(
    payload: dict[str, Any],
    *,
    source_url: str,
    backend_name: str,
    player_client: str | None = None,
    images: tuple[ImageAsset, ...] = (),
) -> VideoInfo:
    """Convert raw ``yt-dlp --dump-single-json`` output into a ``VideoInfo``."""
    platform = detect_platform(str(payload.get("webpage_url") or source_url))
    # Support multi-item carousel payloads (e.g. Instagram /p/ posts returning entries[]).
    raw_formats: list[dict[str, Any]] = list(payload.get("formats") or [])
    if not raw_formats and isinstance(payload.get("entries"), list):
        for entry in payload["entries"]:
            if isinstance(entry, dict):
                entry_formats = entry.get("formats") or []
                if entry_formats:
                    raw_formats.extend(entry_formats)
                elif entry.get("url"):
                    raw_formats.append(entry)

    formats: list[MediaFormat] = []
    for raw in raw_formats:
        stream_url = raw.get("url")
        if not stream_url:
            continue
        kind = _classify_format_kind(raw)
        if kind is None:
            continue
        filesize = raw.get("filesize") or raw.get("filesize_approx")
        headers = dict(raw.get("http_headers") or {})
        raw_format_id = str(raw.get("format_id", ""))
        raw_note = str(raw["format_note"]) if raw.get("format_note") else None
        raw_vcodec = str(raw["vcodec"]) if raw.get("vcodec") else None
        raw_acodec = str(raw["acodec"]) if raw.get("acodec") else None
        note_lower = (raw_note or "").lower()
        lang_pref = raw.get("language_preference")
        is_original_audio = kind in {"audio", "progressive"} and (
            "original" in note_lower
            or (isinstance(lang_pref, (int, float)) and lang_pref > 0)
        )
        is_drc = raw_format_id.lower().endswith("-drc") or "drc" in note_lower
        dynamic_range = normalize_dynamic_range(
            str(raw["dynamic_range"]) if raw.get("dynamic_range") else None
        )
        bit_depth = 10 if dynamic_range and dynamic_range != "SDR" else None
        if raw.get("bit_depth") is not None:
            bit_depth = int(raw["bit_depth"])
        formats.append(
            MediaFormat(
                format_id=raw_format_id,
                ext=str(raw.get("ext") or "bin"),
                kind=kind,
                url=str(stream_url),
                backend_name=backend_name,
                width=int(raw["width"]) if raw.get("width") is not None else None,
                height=int(raw["height"]) if raw.get("height") is not None else None,
                fps=float(raw["fps"]) if raw.get("fps") is not None else None,
                vcodec=raw_vcodec,
                acodec=raw_acodec,
                abr_kbps=float(raw["abr"]) if raw.get("abr") is not None else None,
                tbr_kbps=float(raw["tbr"]) if raw.get("tbr") is not None else None,
                filesize=int(filesize) if filesize is not None else None,
                language=str(raw["language"]) if raw.get("language") else None,
                note=raw_note,
                player_client=player_client,
                http_headers=headers,
                vcodec_family=normalize_vcodec_family(raw_vcodec),
                acodec_family=normalize_acodec_family(raw_acodec),
                dynamic_range=dynamic_range,
                bit_depth=bit_depth,
                sample_rate_hz=int(raw["asr"]) if raw.get("asr") is not None else None,
                channels=(
                    int(raw["audio_channels"]) if raw.get("audio_channels") is not None else None
                ),
                is_original_audio=is_original_audio,
                is_drc=is_drc,
                has_drm=bool(raw.get("has_drm", False)),
            )
        )

    return VideoInfo(
        video_id=str(payload.get("id") or ""),
        title=str(payload.get("title") or "Untitled"),
        url=str(payload.get("webpage_url") or source_url),
        formats=tuple(formats),
        backend_name=backend_name,
        duration_seconds=(
            int(payload["duration"]) if payload.get("duration") is not None else None
        ),
        uploader=str(payload["uploader"]) if payload.get("uploader") else None,
        upload_year=_parse_year(payload.get("upload_date")),
        thumbnail_url=str(payload["thumbnail"]) if payload.get("thumbnail") else None,
        subtitles=_normalize_subtitle_map(payload.get("subtitles"), is_auto=False),
        automatic_captions=_normalize_subtitle_map(
            payload.get("automatic_captions"), is_auto=True
        ),
        chapters=_normalize_chapters(payload.get("chapters")),
        platform=platform,
        images=images,
    )


class YtDlpBackend:
    """Extraction backend powered by the local ``yt-dlp`` CLI."""

    def __init__(
        self,
        *,
        player_client: str = "default",
        executable: str | None = None,
        timeout: float = DEFAULT_TIMEOUT_SECONDS,
        cookies_from_browser: str | None = None,
        cookies_file: Path | str | None = None,
        proxy_url: str | None = None,
        runner: RunnerFn | None = None,
    ) -> None:
        if player_client not in VALID_PLAYER_CLIENTS:
            raise ValueError(
                f"Unsupported player client {player_client!r}; "
                f"expected one of {', '.join(VALID_PLAYER_CLIENTS)}."
            )
        from ytdl.updater import resolve_ytdlp_executable

        self.player_client = player_client
        self.executable = executable or resolve_ytdlp_executable()
        self.timeout = timeout
        self.cookies_from_browser = (
            cookies_from_browser.strip() if cookies_from_browser else None
        )
        self.cookies_file = str(Path(cookies_file).expanduser()) if cookies_file else None
        self.proxy_url = proxy_url.strip() if proxy_url else None
        self._runner = runner
        self.name = (
            "yt-dlp" if player_client == "default" else f"yt-dlp:{player_client}"
        )

    def build_command(self, url: str) -> list[str]:
        cmd = [
            self.executable,
            "--dump-single-json",
            "--no-warnings",
        ]
        # Keep carousel entries for Instagram /p/ posts instead of forcing --no-playlist.
        if not is_instagram_carousel_candidate(url):
            cmd.append("--no-playlist")
        if self.player_client != "default" and detect_platform(url) == "youtube":
            cmd.extend(["--extractor-args", f"youtube:player_client={self.player_client}"])
        if self.cookies_from_browser:
            cmd.extend(["--cookies-from-browser", self.cookies_from_browser])
        elif self.cookies_file:
            cmd.extend(["--cookies", self.cookies_file])
        if self.proxy_url:
            cmd.extend(["--proxy", self.proxy_url])
        cmd.append(url)
        return cmd

    def _run_json(self, url: str) -> dict[str, Any]:
        cmd = self.build_command(url)
        try:
            if self._runner is not None:
                completed = self._runner(cmd)
            else:
                completed = _default_runner(cmd, timeout=self.timeout)
        except subprocess.TimeoutExpired as exc:
            raise NetworkTimeoutError(
                f"{self.name} timed out after {self.timeout}s", backend=self.name
            ) from exc
        except OSError as exc:
            raise BackendError(
                f"Failed to execute {self.executable}: {exc}", backend=self.name
            ) from exc

        if completed.returncode != 0:
            raise classify_ytdlp_error(completed.stderr or completed.stdout, backend=self.name)

        try:
            return json.loads(completed.stdout)
        except json.JSONDecodeError as exc:
            raise BackendError(
                f"{self.name} returned invalid JSON: {exc}", backend=self.name
            ) from exc

    def resolve(self, url: str) -> VideoInfo:
        platform = detect_platform(url)
        try:
            payload = self._run_json(url)
        except BackendError as exc:
            if platform == "instagram":
                # Try optional gallery-dl for image-only or carousel Instagram posts.
                if is_instagram_carousel_candidate(url):
                    g_title, g_uploader, images = resolve_images_with_gallery_dl(
                        url,
                        cookies_from_browser=self.cookies_from_browser,
                        cookies_file=self.cookies_file,
                        proxy_url=self.proxy_url,
                    )
                    if images:
                        return VideoInfo(
                            video_id=url.rstrip("/").split("/")[-1],
                            title=g_title or "Instagram Post",
                            url=url,
                            formats=(),
                            backend_name="gallery-dl",
                            uploader=g_uploader,
                            thumbnail_url=images[0].url,
                            platform="instagram",
                            images=images,
                        )
                if is_instagram_story_url(url) and not self.cookies_from_browser and not self.cookies_file:
                    raise AuthRequiredError(
                        "Instagram Stories usually require browser sign-in cookies. "
                        "Open Cookies in Fetchly, pick your signed-in browser, and try again.",
                        backend=self.name,
                    ) from exc
            raise

        extra_images: tuple[ImageAsset, ...] = ()
        if platform == "instagram" and is_instagram_carousel_candidate(url):
            _, _, extra_images = resolve_images_with_gallery_dl(
                url,
                cookies_from_browser=self.cookies_from_browser,
                cookies_file=self.cookies_file,
                proxy_url=self.proxy_url,
            )
        return normalize_ytdlp_info(
            payload,
            source_url=url,
            backend_name=self.name,
            player_client=None if self.player_client == "default" else self.player_client,
            images=extra_images,
        )

    def get_stream_url(self, url: str, format_id: str) -> ResolvedStream:
        info = self.resolve(url)
        for fmt in info.formats:
            if fmt.format_id == format_id:
                return ResolvedStream(
                    url=fmt.url,
                    backend_name=self.name,
                    format_id=fmt.format_id,
                    ext=fmt.ext,
                    filesize=fmt.filesize,
                    headers=dict(fmt.http_headers),
                )
        raise FormatNotFoundError(
            f"Format {format_id!r} not found by {self.name} for {url}",
            backend=self.name,
        )

    def probe(self, url: str, stream_ref: StreamRef | None = None) -> ProbeResult:
        started = time.monotonic()
        try:
            info = self.resolve(url)
            elapsed_ms = (time.monotonic() - started) * 1000.0
            resolved: ResolvedStream | None = None
            if stream_ref is not None:
                match = match_fallback_format(info.formats, stream_ref)
                if match is None:
                    return ProbeResult(
                        backend_name=self.name,
                        available=False,
                        ttfb_ms=elapsed_ms,
                        error=f"Requested format {stream_ref.format_id} unavailable",
                    )
                resolved = ResolvedStream(
                    url=match.url,
                    backend_name=self.name,
                    format_id=match.format_id,
                    ext=match.ext,
                    filesize=match.filesize,
                    headers=dict(match.http_headers),
                )
            return ProbeResult(
                backend_name=self.name,
                available=bool(info.formats),
                supports_range=True,
                ttfb_ms=elapsed_ms,
                resolved_stream=resolved,
            )
        except BackendError as exc:
            return ProbeResult(
                backend_name=self.name,
                available=False,
                error=str(exc),
            )
