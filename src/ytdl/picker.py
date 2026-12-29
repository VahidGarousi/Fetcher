"""Interactive terminal format picker and preset selection helpers."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
import sys
from typing import Literal

from rich.console import Console
from rich.table import Table

from ytdl.models import MediaFormat, VideoInfo

OutputMode = Literal["merge", "audio_only", "both"]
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


def select_best_audio(info: VideoInfo) -> MediaFormat | None:
    """Return the highest-bitrate adaptive audio format if available."""
    return info.audio_formats[0] if info.audio_formats else None


def select_best_video(
    info: VideoInfo, *, max_height: int | None = None
) -> MediaFormat | None:
    """Return the best adaptive video format, optionally capped at ``max_height``."""
    candidates = info.video_formats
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
) -> PresetOption | None:
    video = select_best_video(info, max_height=max_height)
    audio = select_best_audio(info)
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
    prog_candidates = info.progressive_formats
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


def build_presets(info: VideoInfo) -> list[PresetOption]:
    """Build quick presets tailored to the streams available for ``info``."""
    presets: list[PresetOption] = []

    best = _pair_for_height(info, preset_id="best", label="Best video + audio", max_height=None)
    if best is not None:
        presets.append(best)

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
            )
            if option is not None:
                key = (
                    option.selection.video.format_id if option.selection.video else None,
                    option.selection.progressive.format_id if option.selection.progressive else None,
                )
                if key not in seen_targets:
                    seen_targets.add(key)
                    presets.append(option)

    best_audio = select_best_audio(info)
    if best_audio is None and info.progressive_formats:
        best_audio = info.progressive_formats[0]
    if best_audio is not None:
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
) -> FormatSelection:
    """Resolve a preset identifier into a ``FormatSelection``."""
    normalized = preset_id.strip().lower()
    if normalized == "mp3":
        normalized = f"mp3-{mp3_bitrate_kbps or 192}"
    for preset in build_presets(info):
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
    console.print(table)
    idx = _prompt_index("Select output mode [1-3, default 1, q to cancel]: ", 3, input_fn=input_fn)
    return ("merge", "both", "audio_only")[idx]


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
