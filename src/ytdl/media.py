"""ffmpeg/ffprobe post-processing for lossless muxing and MP3 encoding."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
import json
import os
from pathlib import Path
import subprocess
import tempfile
from typing import Any

from ytdl.models import Chapter
from ytdl.picker import OutputMode
from ytdl.subtitles import format_chapters_ffmetadata


class PostProcessError(RuntimeError):
    """Raised when ffmpeg muxing, MP3 conversion, or ffprobe verification fails."""


@dataclass(frozen=True)
class MediaMetadata:
    """Optional ID3/container metadata embedded into outputs."""

    title: str | None = None
    artist: str | None = None
    year: int | None = None
    thumbnail_path: Path | None = None


@dataclass(frozen=True)
class SubtitleInput:
    """Subtitle file to soft-mux into a video container."""

    path: Path
    lang: str
    title: str | None = None
    is_default: bool = False


def choose_mux_container(
    video_ext: str, audio_ext: str, *, has_subtitles: bool = False
) -> str:
    """Choose a lossless stream-copy container for a video/audio extension pair."""
    v = video_ext.lower().lstrip(".")
    a = audio_ext.lower().lstrip(".")
    if v == "mp4" and a in {"m4a", "mp4", "aac"}:
        return "mp4"
    if v == "webm" and a in {"webm", "opus"}:
        return "mkv" if has_subtitles else "webm"
    return "mkv"


def choose_audio_container(source_ext: str, audio_codec: str | None = None) -> str:
    """Choose a lossless native container extension for ``audio_copy`` mode."""
    codec = (audio_codec or "").lower()
    ext = source_ext.lower().lstrip(".")
    if codec.startswith("opus") or ext == "opus":
        return "opus"
    if codec.startswith(("mp4a", "aac")) or ext in {"m4a", "mp4", "aac"}:
        return "m4a"
    if codec.startswith("vorbis") or ext in {"ogg", "oga"}:
        return "ogg"
    if ext == "webm":
        return "webm"
    return ext or "mka"


def build_audio_copy_command(
    audio_path: Path,
    output_path: Path,
    *,
    metadata: MediaMetadata | None = None,
    ffmpeg_bin: str = "ffmpeg",
) -> list[str]:
    """Build an ``ffmpeg`` lossless audio stream-copy command with metadata."""
    cmd = [
        ffmpeg_bin,
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-i",
        str(audio_path),
        "-map",
        "0:a:0",
        "-vn",
        "-c:a",
        "copy",
    ]
    cmd.extend(_metadata_args(metadata))
    if output_path.suffix.lower() == ".m4a":
        cmd.extend(["-movflags", "+faststart"])
    cmd.append(str(output_path))
    return cmd


def _metadata_args(metadata: MediaMetadata | None) -> list[str]:
    if metadata is None:
        return []
    args: list[str] = []
    if metadata.title:
        args.extend(["-metadata", f"title={metadata.title}"])
    if metadata.artist:
        args.extend(["-metadata", f"artist={metadata.artist}"])
    if metadata.year:
        args.extend(["-metadata", f"date={metadata.year}"])
    return args


def build_mux_command(
    video_path: Path,
    audio_path: Path,
    output_path: Path,
    *,
    metadata: MediaMetadata | None = None,
    subtitles: Sequence[SubtitleInput] = (),
    chapters_metadata_path: Path | None = None,
    ffmpeg_bin: str = "ffmpeg",
) -> list[str]:
    """Build an ``ffmpeg`` lossless stream-copy mux command."""
    cmd = [
        ffmpeg_bin,
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-i",
        str(video_path),
        "-i",
        str(audio_path),
    ]
    next_idx = 2
    for sub in subtitles:
        cmd.extend(["-i", str(sub.path)])
        next_idx += 1
    chapters_idx: int | None = None
    if chapters_metadata_path is not None:
        chapters_idx = next_idx
        cmd.extend(["-i", str(chapters_metadata_path)])

    cmd.extend(["-map", "0:v:0", "-map", "1:a:0"])
    for s_idx in range(len(subtitles)):
        cmd.extend(["-map", f"{2 + s_idx}:s:0"])
    if chapters_idx is not None:
        cmd.extend(["-map_chapters", str(chapters_idx)])

    if subtitles:
        sub_codec = "mov_text" if output_path.suffix.lower() == ".mp4" else "srt"
        cmd.extend(["-c:v", "copy", "-c:a", "copy", "-c:s", sub_codec])
        for s_idx, sub in enumerate(subtitles):
            cmd.extend([f"-metadata:s:s:{s_idx}", f"language={sub.lang}"])
            if sub.title:
                cmd.extend([f"-metadata:s:s:{s_idx}", f"title={sub.title}"])
            disp = "default" if sub.is_default else "0"
            cmd.extend([f"-disposition:s:{s_idx}", disp])
    else:
        cmd.extend(["-c", "copy"])

    cmd.extend(_metadata_args(metadata))
    if output_path.suffix.lower() == ".mp4":
        cmd.extend(["-movflags", "+faststart"])
    cmd.append(str(output_path))
    return cmd


def build_mp3_command(
    audio_path: Path,
    output_path: Path,
    *,
    bitrate_kbps: int = 192,
    metadata: MediaMetadata | None = None,
    ffmpeg_bin: str = "ffmpeg",
) -> list[str]:
    """Build an ``ffmpeg`` command to transcode audio to tagged MP3."""
    if bitrate_kbps <= 0:
        raise ValueError("MP3 bitrate must be positive.")
    cmd = [
        ffmpeg_bin,
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-i",
        str(audio_path),
    ]
    has_thumb = (
        metadata is not None
        and metadata.thumbnail_path is not None
        and metadata.thumbnail_path.exists()
    )
    if has_thumb and metadata is not None and metadata.thumbnail_path is not None:
        cmd.extend(["-i", str(metadata.thumbnail_path), "-map", "0:a:0", "-map", "1:0"])
        cmd.extend(
            [
                "-c:v",
                "mjpeg",
                "-metadata:s:v",
                "title=Album cover",
                "-metadata:s:v",
                "comment=Cover (front)",
            ]
        )
    else:
        cmd.extend(["-vn"])

    cmd.extend(
        [
            "-c:a",
            "libmp3lame",
            "-b:a",
            f"{bitrate_kbps}k",
            "-id3v2_version",
            "3",
        ]
    )
    cmd.extend(_metadata_args(metadata))
    cmd.append(str(output_path))
    return cmd


def probe_media(path: Path, *, ffprobe_bin: str = "ffprobe") -> dict[str, Any]:
    """Inspect a media file with ``ffprobe`` and return parsed stream/tag JSON."""
    cmd = [
        ffprobe_bin,
        "-v",
        "error",
        "-show_entries",
        "stream=codec_type,codec_name:stream_tags=language:format=format_name:format_tags:chapter=start_time,end_time:chapter_tags=title",
        "-of",
        "json",
        str(path),
    ]
    try:
        completed = subprocess.run(cmd, capture_output=True, text=True, check=False, timeout=30)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise PostProcessError(f"ffprobe failed for {path}: {exc}") from exc
    if completed.returncode != 0:
        raise PostProcessError(
            f"ffprobe returned {completed.returncode} for {path}: {completed.stderr.strip()}"
        )
    try:
        return json.loads(completed.stdout)
    except json.JSONDecodeError as exc:
        raise PostProcessError(f"ffprobe returned invalid JSON for {path}: {exc}") from exc


def _run_ffmpeg(cmd: list[str], temp_output: Path) -> None:
    try:
        completed = subprocess.run(cmd, capture_output=True, text=True, check=False, timeout=600)
    except (OSError, subprocess.TimeoutExpired) as exc:
        temp_output.unlink(missing_ok=True)
        raise PostProcessError(f"ffmpeg execution failed: {exc}") from exc
    if completed.returncode != 0:
        temp_output.unlink(missing_ok=True)
        raise PostProcessError(
            f"ffmpeg exited with {completed.returncode}: {completed.stderr.strip()}"
        )


def mux_streams(
    video_path: Path,
    audio_path: Path,
    output_path: Path,
    *,
    metadata: MediaMetadata | None = None,
    subtitles: Sequence[SubtitleInput] = (),
    chapters: Sequence[Chapter] = (),
    ffmpeg_bin: str = "ffmpeg",
    ffprobe_bin: str = "ffprobe",
) -> Path:
    """Mux separate video and audio (and optional subtitles/chapters) atomically."""
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = output_path.with_name(f"{output_path.stem}.tmp{output_path.suffix}")
    chapters_meta_path: Path | None = None
    try:
        if chapters:
            fd, meta_name = tempfile.mkstemp(prefix="ytdl_chapters_", suffix=".ffmeta")
            os.close(fd)
            chapters_meta_path = Path(meta_name)
            chapters_meta_path.write_text(
                format_chapters_ffmetadata(chapters), encoding="utf-8"
            )
        cmd = build_mux_command(
            video_path,
            audio_path,
            temp_path,
            metadata=metadata,
            subtitles=subtitles,
            chapters_metadata_path=chapters_meta_path,
            ffmpeg_bin=ffmpeg_bin,
        )
        _run_ffmpeg(cmd, temp_path)

        info = probe_media(temp_path, ffprobe_bin=ffprobe_bin)
        codec_types = {s.get("codec_type") for s in info.get("streams") or []}
        if not {"video", "audio"}.issubset(codec_types):
            raise PostProcessError(
                f"Muxed output {output_path.name} missing expected streams (found: {codec_types})"
            )
        os.replace(temp_path, output_path)
    except Exception:
        temp_path.unlink(missing_ok=True)
        raise
    finally:
        if chapters_meta_path is not None:
            chapters_meta_path.unlink(missing_ok=True)
    return output_path


def convert_to_mp3(
    audio_path: Path,
    output_path: Path,
    *,
    bitrate_kbps: int = 192,
    metadata: MediaMetadata | None = None,
    ffmpeg_bin: str = "ffmpeg",
    ffprobe_bin: str = "ffprobe",
) -> Path:
    """Transcode ``audio_path`` into a verified MP3 file at ``output_path``."""
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = output_path.with_name(f"{output_path.stem}.tmp.mp3")
    cmd = build_mp3_command(
        audio_path,
        temp_path,
        bitrate_kbps=bitrate_kbps,
        metadata=metadata,
        ffmpeg_bin=ffmpeg_bin,
    )
    _run_ffmpeg(cmd, temp_path)

    try:
        info = probe_media(temp_path, ffprobe_bin=ffprobe_bin)
        codec_types = {s.get("codec_type") for s in info.get("streams") or []}
        if "audio" not in codec_types:
            raise PostProcessError(f"MP3 output {output_path.name} has no audio stream.")
        os.replace(temp_path, output_path)
    except Exception:
        temp_path.unlink(missing_ok=True)
        raise
    return output_path


def copy_audio_stream(
    audio_path: Path,
    output_path: Path,
    *,
    metadata: MediaMetadata | None = None,
    ffmpeg_bin: str = "ffmpeg",
    ffprobe_bin: str = "ffprobe",
) -> Path:
    """Losslessly copy/remux an audio stream into ``output_path`` with metadata."""
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = output_path.with_name(f"{output_path.stem}.tmp{output_path.suffix}")
    cmd = build_audio_copy_command(
        audio_path,
        temp_path,
        metadata=metadata,
        ffmpeg_bin=ffmpeg_bin,
    )
    _run_ffmpeg(cmd, temp_path)

    try:
        info = probe_media(temp_path, ffprobe_bin=ffprobe_bin)
        codec_types = {s.get("codec_type") for s in info.get("streams") or []}
        if "audio" not in codec_types:
            raise PostProcessError(f"Audio copy output {output_path.name} has no audio stream.")
        os.replace(temp_path, output_path)
    except Exception:
        temp_path.unlink(missing_ok=True)
        raise
    return output_path


def process_outputs(
    *,
    output_mode: OutputMode,
    output_stem: Path,
    video_path: Path | None = None,
    audio_path: Path | None = None,
    progressive_path: Path | None = None,
    mp3_bitrate_kbps: int = 192,
    metadata: MediaMetadata | None = None,
    subtitles: Sequence[SubtitleInput] = (),
    chapters: Sequence[Chapter] = (),
    cleanup_inputs: bool = True,
    ffmpeg_bin: str = "ffmpeg",
    ffprobe_bin: str = "ffprobe",
) -> list[Path]:
    """Produce final outputs for ``merge``, ``audio_only``, ``audio_copy``, or ``both``."""
    produced: list[Path] = []
    intermediates: list[Path] = []

    if output_mode in {"merge", "both"}:
        if video_path is not None and audio_path is not None:
            container = choose_mux_container(
                video_path.suffix, audio_path.suffix, has_subtitles=bool(subtitles)
            )
            merged_out = Path(f"{output_stem}.{container}")
            produced.append(
                mux_streams(
                    video_path,
                    audio_path,
                    merged_out,
                    metadata=metadata,
                    subtitles=subtitles,
                    chapters=chapters,
                    ffmpeg_bin=ffmpeg_bin,
                    ffprobe_bin=ffprobe_bin,
                )
            )
            intermediates.extend([video_path, audio_path])
        elif progressive_path is not None:
            produced.append(progressive_path)
        else:
            raise PostProcessError("No video source provided for merge/both output mode.")

    if output_mode == "audio_copy":
        source_audio = audio_path or progressive_path
        if source_audio is None:
            raise PostProcessError("No audio source provided for audio_copy output mode.")
        src_probe = probe_media(source_audio, ffprobe_bin=ffprobe_bin)
        audio_codec = next(
            (s.get("codec_name") for s in src_probe.get("streams") or [] if s.get("codec_type") == "audio"),
            None,
        )
        container = choose_audio_container(source_audio.suffix, audio_codec)
        copied_out = Path(f"{output_stem}.{container}")
        produced.append(
            copy_audio_stream(
                source_audio,
                copied_out,
                metadata=metadata,
                ffmpeg_bin=ffmpeg_bin,
                ffprobe_bin=ffprobe_bin,
            )
        )
        intermediates.append(source_audio)

    if output_mode in {"audio_only", "both"}:
        source_audio = audio_path or progressive_path
        if source_audio is None:
            raise PostProcessError("No audio source provided for MP3 conversion.")
        mp3_out = Path(f"{output_stem}.mp3")
        produced.append(
            convert_to_mp3(
                source_audio,
                mp3_out,
                bitrate_kbps=mp3_bitrate_kbps,
                metadata=metadata,
                ffmpeg_bin=ffmpeg_bin,
                ffprobe_bin=ffprobe_bin,
            )
        )
        if output_mode == "audio_only":
            intermediates.append(source_audio)

    if cleanup_inputs:
        produced_set = {p.resolve() for p in produced}
        for path in set(intermediates):
            if path.exists() and path.resolve() not in produced_set:
                path.unlink(missing_ok=True)

    return produced
