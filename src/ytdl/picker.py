"""Interactive terminal format picker and preset selection helpers."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
import sys
from typing import Literal

from rich.console import Console
from rich.table import Table

from ytdl.models import (
    MediaFormat,
    RankingProfile,
    VideoInfo,
    rank_audio_formats,
    rank_video_formats,
)

OutputMode = Literal["merge", "audio_only", "both", "audio_copy"]
VideoFilter = Literal["all", "with_sound", "video_only"]
InputFn = Callable[[str], str]


def filter_video_formats(
    info: VideoInfo, video_filter: VideoFilter = "all"
) -> list[MediaFormat]:
    """Filter available video streams by embedded audio presence."""
    if video_filter == "with_sound":
        return list(info.progressive_formats)
    if video_filter == "video_only":
        return list(info.video_formats)
    return [*info.video_formats, *info.progressive_formats]


class SelectionCancelled(Exception):
    """Raised when the user cancels interactive format selection."""


class NonInteractiveError(RuntimeError):
    """Raised when interactive selection is attempted without a TTY."""


@dataclass(frozen=True)
class FormatSelection:
    """User-chosen stream pair (or single stream) and post-processing mode."""

    output_mode: OutputMode
    video: MediaFormat | None = None
    audio: MediaFormat | None = None
    progressive: MediaFormat | None = None
    mp3_bitrate_kbps: int = 192
    label: str = ""

    @property
    def estimated_size_bytes(self) -> int | None:
        parts: list[int] = []
        for fmt in (self.video, self.audio, self.progressive):
            if fmt is not None and fmt.filesize is not None:
                parts.append(fmt.filesize)
        return sum(parts) if parts else None


@dataclass(frozen=True)
class PresetOption:
    """A quick one-step download preset shown before custom stream picking."""

    preset_id: str
    label: str
    selection: FormatSelection


def format_bytes(size: int | None) -> str:
    """Format byte counts into concise human-readable strings."""
    if size is None or size < 0:
        return "?"
    value = float(size)
    for unit in ("B", "KiB", "MiB", "GiB"):
        if value < 1024.0 or unit == "GiB":
            return f"{value:.1f} {unit}" if unit != "B" else f"{int(value)} B"
        value /= 1024.0
    return f"{size} B"


@dataclass(frozen=True)
class SelectionSummary:
    """Comparison metadata describing a format selection and its processing mode."""

    estimated_size_bytes: int | None
    container: str
    video_codec: str | None
    audio_codec: str | None
    dynamic_range: str | None
    audio_language: str | None
    is_original_audio: bool
    compatibility_stars: int
    is_lossless_copy: bool
    processing_label: str


def _compatibility_stars_for_selection(selection: FormatSelection) -> int:
    v_fam = selection.video.vcodec_family if selection.video else (
        selection.progressive.vcodec_family if selection.progressive else None
    )
    a_fmt = selection.audio or selection.progressive
    a_fam = a_fmt.acodec_family if a_fmt else None
    is_hdr = bool(selection.video and selection.video.is_hdr)

    if selection.output_mode == "audio_only":
        return 3
    if selection.output_mode == "audio_copy":
        return 3 if a_fam in {"aac", "mp3"} else 2
    if v_fam == "h264" and not is_hdr and (a_fam in {"aac", None}):
        return 3
    if v_fam in {"h264", "hevc", "vp9"} and not is_hdr:
        return 2
    return 1


def _target_container_for_selection(selection: FormatSelection) -> str:
    if selection.output_mode == "audio_only":
        return "mp3"
    if selection.output_mode == "audio_copy":
        src = selection.audio or selection.progressive
        ext = (src.ext if src else "m4a").lower().lstrip(".")
        if ext in {"m4a", "mp4", "aac"}:
            return "m4a"
        if ext == "opus":
            return "opus"
        if ext == "webm":
            return "webm"
        return ext or "mka"
    if selection.video is not None and selection.audio is not None:
        v = selection.video.ext.lower().lstrip(".")
        a = selection.audio.ext.lower().lstrip(".")
        if v == "mp4" and a in {"m4a", "mp4", "aac"}:
            return "mp4"
        if v == "webm" and a in {"webm", "opus"}:
            return "webm"
        return "mkv"
    if selection.progressive is not None:
        return selection.progressive.ext.lower().lstrip(".")
    return "mkv"


def describe_selection(selection: FormatSelection) -> SelectionSummary:
    """Return comparison and processing summary metadata for ``selection``."""
    video_src = selection.video or selection.progressive
    audio_src = selection.audio or selection.progressive
    container = _target_container_for_selection(selection)
    is_lossless = selection.output_mode in {"merge", "audio_copy"}
    if selection.output_mode == "audio_only":
        processing = f"MP3 {selection.mp3_bitrate_kbps}k transcode"
    elif selection.output_mode == "both":
        processing = f"stream copy + MP3 {selection.mp3_bitrate_kbps}k transcode"
    else:
        processing = "stream copy"
    return SelectionSummary(
        estimated_size_bytes=selection.estimated_size_bytes,
        container=container,
        video_codec=(video_src.vcodec_family if video_src and selection.output_mode != "audio_only" and selection.output_mode != "audio_copy" else None),
        audio_codec=(
            "mp3"
            if selection.output_mode == "audio_only"
            else (audio_src.acodec_family if audio_src else None)
        ),
        dynamic_range=(
            video_src.dynamic_range
            if video_src and selection.output_mode not in {"audio_only", "audio_copy"}
            else None
        ),
        audio_language=audio_src.language if audio_src else None,
        is_original_audio=bool(audio_src and audio_src.is_original_audio),
        compatibility_stars=_compatibility_stars_for_selection(selection),
        is_lossless_copy=is_lossless,
        processing_label=processing,
    )


def select_best_audio(
    info: VideoInfo, *, profile: RankingProfile = "quality"
) -> MediaFormat | None:
    """Return the highest-ranked adaptive audio format for ``profile``."""
    ranked = rank_audio_formats(
        [f for f in info.formats if f.kind == "audio"], profile=profile
    )
    return ranked[0] if ranked else None


def select_best_video(
    info: VideoInfo,
    *,
    max_height: int | None = None,
    profile: RankingProfile = "quality",
) -> MediaFormat | None:
    """Return the highest-ranked adaptive video format for ``profile``."""
    candidates = rank_video_formats(
        [f for f in info.formats if f.kind == "video"], profile=profile
    )
    if max_height is not None:
        candidates = [f for f in candidates if (f.height or 0) <= max_height]
    return candidates[0] if candidates else None


def _pair_for_height(
    info: VideoInfo,
    *,
    preset_id: str,
    label: str,
    max_height: int | None,
    output_mode: OutputMode = "merge",
    profile: RankingProfile = "quality",
) -> PresetOption | None:
    video = select_best_video(info, max_height=max_height, profile=profile)
    audio = select_best_audio(info, profile=profile)
    if video is not None and audio is not None:
        return PresetOption(
            preset_id=preset_id,
            label=f"{label} ({video.resolution_label}, {video.codec_label}+{audio.codec_label})",
            selection=FormatSelection(
                output_mode=output_mode,
                video=video,
                audio=audio,
                label=label,
            ),
        )
    prog_candidates = rank_video_formats(
        [f for f in info.formats if f.kind == "progressive"], profile=profile
    )
    if max_height is not None:
        prog_candidates = [f for f in prog_candidates if (f.height or 0) <= max_height]
    if prog_candidates:
        prog = prog_candidates[0]
        return PresetOption(
            preset_id=preset_id,
            label=f"{label} ({prog.resolution_label}, combined)",
            selection=FormatSelection(
                output_mode=output_mode,
                progressive=prog,
                label=label,
            ),
        )
    return None


def build_presets(
    info: VideoInfo, *, profile: RankingProfile = "quality"
) -> list[PresetOption]:
    """Build quick presets tailored to the streams available for ``info``."""
    presets: list[PresetOption] = []

    best = _pair_for_height(
        info,
        preset_id="best",
        label="Best video + audio",
        max_height=None,
        profile=profile,
    )
    if best is not None:
        presets.append(best)

    playable_videos = [
        f for f in (*info.video_formats, *info.progressive_formats) if f.height and not f.has_drm
    ]
    available_heights = {f.height for f in playable_videos if f.height}
    if not available_heights:
        available_heights = {
            f.height for f in (*info.video_formats, *info.progressive_formats) if f.height
        }
    seen_targets: set[tuple[str | None, str | None]] = set()
    for target in (2160, 1440, 1080, 720, 480):
        if any(h >= target for h in available_heights):
            option = _pair_for_height(
                info,
                preset_id=f"{target}p",
                label=f"{target}p video + audio",
                max_height=target,
                profile=profile,
            )
            if option is not None:
                key = (
                    option.selection.video.format_id if option.selection.video else None,
                    option.selection.progressive.format_id if option.selection.progressive else None,
                )
                if key not in seen_targets:
                    seen_targets.add(key)
                    presets.append(option)

    best_audio = select_best_audio(info, profile=profile)
    if best_audio is None and info.progressive_formats:
        best_audio = info.progressive_formats[0]
    if best_audio is not None:
        presets.append(
            PresetOption(
                preset_id="audio-copy",
                label=f"Original audio ({best_audio.acodec_family or best_audio.ext}, lossless copy)",
                selection=FormatSelection(
                    output_mode="audio_copy",
                    audio=best_audio,
                    label="Audio (copy)",
                ),
            )
        )
        for bitrate in (320, 192, 128):
            presets.append(
                PresetOption(
                    preset_id=f"mp3-{bitrate}",
                    label=f"MP3 {bitrate} kbps (audio only)",
                    selection=FormatSelection(
                        output_mode="audio_only",
                        audio=best_audio,
                        mp3_bitrate_kbps=bitrate,
                        label=f"MP3 {bitrate}k",
                    ),
                )
            )

    return presets


def select_by_preset(
    info: VideoInfo,
    preset_id: str,
    *,
    output_mode: OutputMode | None = None,
    mp3_bitrate_kbps: int | None = None,
    profile: RankingProfile = "quality",
) -> FormatSelection:
    """Resolve a preset identifier into a ``FormatSelection``."""
    normalized = preset_id.strip().lower()
    if normalized == "mp3":
        normalized = f"mp3-{mp3_bitrate_kbps or 192}"
    for preset in build_presets(info, profile=profile):
        if preset.preset_id == normalized:
            sel = preset.selection
            return FormatSelection(
                output_mode=output_mode or sel.output_mode,
                video=sel.video,
                audio=sel.audio,
                progressive=sel.progressive,
                mp3_bitrate_kbps=mp3_bitrate_kbps or sel.mp3_bitrate_kbps,
                label=sel.label,
            )
    raise ValueError(f"Preset {preset_id!r} is not available for {info.title!r}.")


def _prompt_index(
    prompt: str,
    count: int,
    *,
    input_fn: InputFn,
    default: int = 1,
) -> int:
    while True:
        try:
            raw = input_fn(prompt).strip()
        except (KeyboardInterrupt, EOFError) as exc:
            raise SelectionCancelled("Selection cancelled.") from exc

        if raw.lower() in {"q", "quit", "cancel"}:
            raise SelectionCancelled("Selection cancelled.")
        if raw == "":
            return default - 1
        if raw.isdigit():
            idx = int(raw)
            if 1 <= idx <= count:
                return idx - 1
        # Retry on invalid entry.


def _pick_output_mode(console: Console, input_fn: InputFn) -> OutputMode:
    table = Table(title="Output Mode")
    table.add_column("#", style="bold")
    table.add_column("Mode")
    table.add_column("Description")
    table.add_row("1", "merge", "Merge video + audio into a single playable file")
    table.add_row("2", "both", "Merge video + audio AND save a separate MP3 file")
    table.add_row("3", "audio_only", "Download and convert audio to MP3 only")
    table.add_row("4", "audio_copy", "Keep native audio losslessly (no MP3 re-encode)")
    console.print(table)
    idx = _prompt_index("Select output mode [1-4, default 1, q to cancel]: ", 4, input_fn=input_fn)
    return ("merge", "both", "audio_only", "audio_copy")[idx]


def _pick_custom_streams(
    info: VideoInfo, console: Console, input_fn: InputFn
) -> FormatSelection:
    video_choices = [*info.video_formats, *info.progressive_formats]
    audio_choices = list(info.audio_formats)

    selected_video: MediaFormat | None = None
    selected_audio: MediaFormat | None = None
    selected_prog: MediaFormat | None = None

    if video_choices:
        vtable = Table(title="Video Streams")
        vtable.add_column("#", style="bold")
        vtable.add_column("Quality")
        vtable.add_column("Type")
        vtable.add_column("Codec")
        vtable.add_column("Ext")
        vtable.add_column("Size")
        for idx, fmt in enumerate(video_choices, start=1):
            vtable.add_row(
                str(idx),
                fmt.resolution_label,
                "video-only" if fmt.kind == "video" else "combined",
                fmt.codec_label,
                fmt.ext,
                format_bytes(fmt.filesize),
            )
        console.print(vtable)
        vidx = _prompt_index(
            f"Select video stream [1-{len(video_choices)}, default 1, q to cancel]: ",
            len(video_choices),
            input_fn=input_fn,
        )
        chosen = video_choices[vidx]
        if chosen.kind == "progressive":
            selected_prog = chosen
        else:
            selected_video = chosen

    if audio_choices and selected_prog is None:
        atable = Table(title="Audio Streams")
        atable.add_column("#", style="bold")
        atable.add_column("Bitrate")
        atable.add_column("Codec")
        atable.add_column("Language")
        atable.add_column("Ext")
        atable.add_column("Size")
        for idx, fmt in enumerate(audio_choices, start=1):
            bitrate = f"{int(round(fmt.abr_kbps))} kbps" if fmt.abr_kbps else "?"
            atable.add_row(
                str(idx),
                bitrate,
                fmt.codec_label,
                fmt.language or "-",
                fmt.ext,
                format_bytes(fmt.filesize),
            )
        console.print(atable)
        aidx = _prompt_index(
            f"Select audio stream [1-{len(audio_choices)}, default 1, q to cancel]: ",
            len(audio_choices),
            input_fn=input_fn,
        )
        selected_audio = audio_choices[aidx]

    mode = _pick_output_mode(console, input_fn)
    mp3_bitrate = 192
    if mode in {"audio_only", "both"}:
        console.print("MP3 bitrate: [1] 320 kbps  [2] 192 kbps  [3] 128 kbps")
        bidx = _prompt_index("Select MP3 bitrate [1-3, default 2]: ", 3, input_fn=input_fn, default=2)
        mp3_bitrate = (320, 192, 128)[bidx]

    if mode == "audio_copy":
        audio_for_copy = selected_audio or selected_prog or select_best_audio(info)
        return FormatSelection(
            output_mode="audio_copy",
            audio=audio_for_copy,
            label="Audio (copy)",
        )

    if mode == "audio_only":
        audio_for_mp3 = selected_audio or selected_prog or select_best_audio(info)
        return FormatSelection(
            output_mode="audio_only",
            audio=audio_for_mp3,
            mp3_bitrate_kbps=mp3_bitrate,
            label=f"MP3 {mp3_bitrate}k",
        )

    return FormatSelection(
        output_mode=mode,
        video=selected_video,
        audio=selected_audio,
        progressive=selected_prog,
        mp3_bitrate_kbps=mp3_bitrate,
        label="Custom",
    )


def pick_format(
    info: VideoInfo,
    *,
    console: Console | None = None,
    input_fn: InputFn = input,
    is_tty: bool | None = None,
) -> FormatSelection:
    """Interactively pick a quick preset or custom video + audio pair."""
    interactive = sys.stdin.isatty() if is_tty is None else is_tty
    if not interactive:
        raise NonInteractiveError(
            "Cannot prompt interactively without a TTY. Pass --quality or --mp3."
        )

    out = Console() if console is None else console
    presets = build_presets(info)

    table = Table(title=f"Formats for: {info.title}")
    table.add_column("#", style="bold")
    table.add_column("Option")
    table.add_column("Est. Size")
    for idx, preset in enumerate(presets, start=1):
        table.add_row(
            str(idx),
            preset.label,
            format_bytes(preset.selection.estimated_size_bytes),
        )
    custom_num = len(presets) + 1
    table.add_row(str(custom_num), "Custom (pick video + audio separately)", "-")
    out.print(table)

    choice_idx = _prompt_index(
        f"Select option [1-{custom_num}, default 1, q to cancel]: ",
        custom_num,
        input_fn=input_fn,
    )
    if choice_idx == len(presets):
        return _pick_custom_streams(info, out, input_fn)
    return presets[choice_idx].selection
