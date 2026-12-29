"""Tests for format preset generation, sorting, and interactive picking."""

import io

import pytest
from rich.console import Console

from ytdl.models import MediaFormat, VideoInfo
from ytdl.picker import (
    NonInteractiveError,
    SelectionCancelled,
    build_presets,
    format_bytes,
    pick_format,
    select_by_preset,
)


def _sample_video() -> VideoInfo:
    return VideoInfo(
        video_id="vid1",
        title="Demo Video",
        url="https://youtube.com/watch?v=vid1",
        backend_name="yt-dlp",
        formats=(
            MediaFormat(
                format_id="137",
                ext="mp4",
                kind="video",
                url="https://example/1080.mp4",
                backend_name="yt-dlp",
                height=1080,
                fps=30,
                vcodec="avc1.640028",
                filesize=40_000_000,
            ),
            MediaFormat(
                format_id="136",
                ext="mp4",
                kind="video",
                url="https://example/720.mp4",
                backend_name="yt-dlp",
                height=720,
                fps=30,
                vcodec="avc1.4d401f",
                filesize=20_000_000,
            ),
            MediaFormat(
                format_id="251",
                ext="webm",
                kind="audio",
                url="https://example/audio.webm",
                backend_name="yt-dlp",
                acodec="opus",
                abr_kbps=160,
                filesize=4_000_000,
                language="en",
            ),
            MediaFormat(
                format_id="140",
                ext="m4a",
                kind="audio",
                url="https://example/audio.m4a",
                backend_name="yt-dlp",
                acodec="mp4a.40.2",
                abr_kbps=128,
                filesize=3_000_000,
                language="en",
            ),
        ),
    )


def _make_console() -> Console:
    return Console(file=io.StringIO(), force_terminal=False)


def test_format_bytes() -> None:
    assert format_bytes(None) == "?"
    assert format_bytes(512) == "512 B"
    assert format_bytes(1024 * 1024) == "1.0 MiB"


def test_presets_pair_adaptive_video_and_best_audio() -> None:
    info = _sample_video()
    presets = {p.preset_id: p for p in build_presets(info)}

    assert "best" in presets
    assert "1080p" in presets
    assert "720p" in presets
    assert "mp3-320" in presets
    assert presets["best"].selection.video.format_id == "137"  # type: ignore[union-attr]
    assert presets["best"].selection.audio.format_id == "251"  # type: ignore[union-attr]
    assert presets["best"].selection.estimated_size_bytes == 44_000_000


def test_select_by_preset_mp3_and_override_mode() -> None:
    info = _sample_video()
    mp3 = select_by_preset(info, "mp3-320")
    assert mp3.output_mode == "audio_only"
    assert mp3.mp3_bitrate_kbps == 320
    assert mp3.audio is not None and mp3.audio.format_id == "251"

    both = select_by_preset(info, "720p", output_mode="both", mp3_bitrate_kbps=192)
    assert both.output_mode == "both"
    assert both.video is not None and both.video.format_id == "136"


def test_pick_format_non_tty_raises() -> None:
    with pytest.raises(NonInteractiveError):
        pick_format(_sample_video(), console=_make_console(), is_tty=False)


def test_pick_format_cancel() -> None:
    with pytest.raises(SelectionCancelled):
        pick_format(
            _sample_video(),
            console=_make_console(),
            input_fn=lambda _: "q",
            is_tty=True,
        )


def test_pick_format_custom_dual_output() -> None:
    info = _sample_video()
    presets_len = len(build_presets(info))
    answers = iter([str(presets_len + 1), "2", "1", "2", "1"])  # custom, 720p, opus, both, 320k
    selection = pick_format(
        info,
        console=_make_console(),
        input_fn=lambda _: next(answers),
        is_tty=True,
    )

    assert selection.output_mode == "both"
    assert selection.video is not None and selection.video.format_id == "136"
    assert selection.audio is not None and selection.audio.format_id == "251"
    assert selection.mp3_bitrate_kbps == 320
