"""Unit and synthetic-media ffmpeg/ffprobe end-to-end tests for ytdl.media."""

from pathlib import Path
import shutil
import subprocess

import pytest

from ytdl.media import (
    MediaMetadata,
    PostProcessError,
    build_mp3_command,
    build_mux_command,
    choose_mux_container,
    convert_to_mp3,
    mux_streams,
    probe_media,
    process_outputs,
)


def _has_ffmpeg() -> bool:
    return shutil.which("ffmpeg") is not None and shutil.which("ffprobe") is not None


def _generate_synthetic_video(path: Path) -> Path:
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-loglevel",
            "error",
            "-f",
            "lavfi",
            "-i",
            "testsrc=duration=1:size=160x120:rate=10",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            str(path),
        ],
        check=True,
    )
    return path


def _generate_synthetic_audio(path: Path) -> Path:
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-loglevel",
            "error",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=440:duration=1",
            "-c:a",
            "aac",
            str(path),
        ],
        check=True,
    )
    return path


def test_choose_mux_container() -> None:
    assert choose_mux_container("mp4", "m4a") == "mp4"
    assert choose_mux_container("webm", "opus") == "webm"
    assert choose_mux_container("mp4", "webm") == "mkv"


def test_build_commands_include_metadata_and_copy() -> None:
    meta = MediaMetadata(title="Track", artist="Artist", year=2026)
    mux_cmd = build_mux_command(Path("v.mp4"), Path("a.m4a"), Path("out.mp4"), metadata=meta)
    assert "-c" in mux_cmd and "copy" in mux_cmd
    assert "-movflags" in mux_cmd
    assert "title=Track" in mux_cmd

    mp3_cmd = build_mp3_command(Path("a.m4a"), Path("out.mp3"), bitrate_kbps=320, metadata=meta)
    assert "libmp3lame" in mp3_cmd
    assert "320k" in mp3_cmd
    assert "artist=Artist" in mp3_cmd


@pytest.mark.skipif(not _has_ffmpeg(), reason="ffmpeg/ffprobe not installed")
def test_real_mux_and_mp3_dual_output(tmp_path: Path) -> None:
    video = _generate_synthetic_video(tmp_path / "video.mp4")
    audio = _generate_synthetic_audio(tmp_path / "audio.m4a")
    meta = MediaMetadata(title="Demo Song", artist="Demo Artist", year=2026)

    outputs = process_outputs(
        output_mode="both",
        output_stem=tmp_path / "final_track",
        video_path=video,
        audio_path=audio,
        mp3_bitrate_kbps=192,
        metadata=meta,
        cleanup_inputs=True,
    )

    assert len(outputs) == 2
    merged, mp3 = outputs
    assert merged.suffix == ".mp4" and merged.exists()
    assert mp3.suffix == ".mp3" and mp3.exists()
    assert not video.exists()
    assert not audio.exists()

    merged_info = probe_media(merged)
    assert {s["codec_type"] for s in merged_info["streams"]} == {"video", "audio"}

    mp3_info = probe_media(mp3)
    assert any(s["codec_name"] == "mp3" for s in mp3_info["streams"])
    tags = mp3_info["format"]["tags"]
    assert tags["title"] == "Demo Song"
    assert tags["artist"] == "Demo Artist"


@pytest.mark.skipif(not _has_ffmpeg(), reason="ffmpeg/ffprobe not installed")
def test_failed_mux_preserves_intermediate_files(tmp_path: Path) -> None:
    bad_video = tmp_path / "bad.mp4"
    bad_audio = tmp_path / "bad.m4a"
    bad_video.write_bytes(b"not a real video")
    bad_audio.write_bytes(b"not a real audio")
    out = tmp_path / "out.mp4"

    with pytest.raises(PostProcessError):
        mux_streams(bad_video, bad_audio, out)

    assert bad_video.exists()
    assert bad_audio.exists()
    assert not out.exists()


@pytest.mark.skipif(not _has_ffmpeg(), reason="ffmpeg/ffprobe not installed")
def test_convert_to_mp3_invalid_input_preserves_source(tmp_path: Path) -> None:
    bad_audio = tmp_path / "corrupt.m4a"
    bad_audio.write_bytes(b"garbage")
    out = tmp_path / "out.mp3"

    with pytest.raises(PostProcessError):
        convert_to_mp3(bad_audio, out, bitrate_kbps=128)

    assert bad_audio.exists()
    assert not out.exists()
