"""Tests for format preset generation, sorting, and interactive picking."""

import io

import pytest
from rich.console import Console

from ytdl.models import MediaFormat, VideoInfo
from ytdl.picker import (
    NonInteractiveError,
    SelectionCancelled,
    build_presets,
    describe_selection,
    format_bytes,
    pick_format,
    rank_audio_formats,
    rank_video_formats,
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


def _rich_video() -> VideoInfo:
    return VideoInfo(
        video_id="rich1",
        title="Codec Compare",
        url="https://youtube.com/watch?v=rich1",
        backend_name="yt-dlp",
        formats=(
            MediaFormat(
                format_id="h264-1080",
                ext="mp4",
                kind="video",
                url="https://example/h264.mp4",
                backend_name="yt-dlp",
                height=1080,
                fps=30,
                vcodec="avc1.640028",
                tbr_kbps=5000,
                dynamic_range="SDR",
                filesize=50_000_000,
            ),
            MediaFormat(
                format_id="av1-1080-hdr",
                ext="mp4",
                kind="video",
                url="https://example/av1.mp4",
                backend_name="yt-dlp",
                height=1080,
                fps=30,
                vcodec="av01.0.08M.10",
                tbr_kbps=2500,
                dynamic_range="HDR10",
                filesize=25_000_000,
            ),
            MediaFormat(
                format_id="vp9-1080",
                ext="webm",
                kind="video",
                url="https://example/vp9.webm",
                backend_name="yt-dlp",
                height=1080,
                fps=30,
                vcodec="vp9",
                tbr_kbps=3200,
                dynamic_range="SDR",
                filesize=32_000_000,
            ),
            MediaFormat(
                format_id="drm-4k",
                ext="mp4",
                kind="video",
                url="https://example/drm.mp4",
                backend_name="yt-dlp",
                height=2160,
                fps=60,
                vcodec="av01.0.12M.10",
                has_drm=True,
            ),
            MediaFormat(
                format_id="dub-hi",
                ext="webm",
                kind="audio",
                url="https://example/dub.webm",
                backend_name="yt-dlp",
                acodec="opus",
                abr_kbps=256,
                language="es",
                is_original_audio=False,
            ),
            MediaFormat(
                format_id="orig-drc",
                ext="webm",
                kind="audio",
                url="https://example/drc.webm",
                backend_name="yt-dlp",
                acodec="opus",
                abr_kbps=160,
                language="en",
                is_original_audio=True,
                is_drc=True,
            ),
            MediaFormat(
                format_id="orig-opus",
                ext="webm",
                kind="audio",
                url="https://example/opus.webm",
                backend_name="yt-dlp",
                acodec="opus",
                abr_kbps=128,
                language="en",
                is_original_audio=True,
                is_drc=False,
                filesize=2_000_000,
            ),
            MediaFormat(
                format_id="orig-aac",
                ext="m4a",
                kind="audio",
                url="https://example/aac.m4a",
                backend_name="yt-dlp",
                acodec="mp4a.40.2",
                abr_kbps=128,
                language="en",
                is_original_audio=True,
                is_drc=False,
                filesize=2_100_000,
            ),
        ),
    )


def test_quality_vs_compatibility_profiles_and_drm_demotion() -> None:
    info = _rich_video()
    videos = [f for f in info.formats if f.kind == "video"]
    audios = [f for f in info.formats if f.kind == "audio"]

    q_videos = [f.format_id for f in rank_video_formats(videos, profile="quality")]
    c_videos = [f.format_id for f in rank_video_formats(videos, profile="compatibility")]
    assert q_videos == ["av1-1080-hdr", "vp9-1080", "h264-1080", "drm-4k"]
    assert c_videos == ["h264-1080", "vp9-1080", "av1-1080-hdr", "drm-4k"]

    q_audios = [f.format_id for f in rank_audio_formats(audios, profile="quality")]
    c_audios = [f.format_id for f in rank_audio_formats(audios, profile="compatibility")]
    assert q_audios[:2] == ["orig-opus", "orig-aac"]
    assert c_audios[:2] == ["orig-aac", "orig-opus"]
    assert q_audios[-1] == "dub-hi"

    best_compat = select_by_preset(info, "1080p", profile="compatibility")
    assert best_compat.video is not None and best_compat.video.format_id == "h264-1080"
    assert best_compat.audio is not None and best_compat.audio.format_id == "orig-aac"


def test_audio_copy_preset_and_describe_selection() -> None:
    info = _rich_video()
    copy_sel = select_by_preset(info, "audio-copy", profile="quality")
    assert copy_sel.output_mode == "audio_copy"
    assert copy_sel.audio is not None and copy_sel.audio.format_id == "orig-opus"

    copy_summary = describe_selection(copy_sel)
    assert copy_summary.is_lossless_copy is True
    assert copy_summary.processing_label == "stream copy"
    assert copy_summary.is_original_audio is True
    assert copy_summary.audio_language == "en"

    mp3_summary = describe_selection(select_by_preset(info, "mp3-320"))
    assert mp3_summary.is_lossless_copy is False
    assert mp3_summary.container == "mp3"
    assert "320k transcode" in mp3_summary.processing_label

    compat_merge = describe_selection(select_by_preset(info, "1080p", profile="compatibility"))
    assert compat_merge.is_lossless_copy is True
    assert compat_merge.container == "mp4"
    assert compat_merge.compatibility_stars == 3
