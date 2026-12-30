"""Unit and synthetic-media ffmpeg/ffprobe end-to-end tests for ytdl.media."""

from pathlib import Path
import shutil
import subprocess

import pytest

from ytdl.media import (
    MediaMetadata,
    PostProcessError,
    SubtitleInput,
    build_audio_copy_command,
    build_mp3_command,
    build_mux_command,
    choose_audio_container,
    choose_mux_container,
    convert_to_mp3,
    copy_audio_stream,
    mux_streams,
    probe_media,
    process_outputs,
)
from ytdl.models import Chapter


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


def test_choose_audio_container_and_copy_command() -> None:
    assert choose_audio_container(".webm", "opus") == "opus"
    assert choose_audio_container(".m4a", "aac") == "m4a"
    assert choose_audio_container(".ogg", "vorbis") == "ogg"
    meta = MediaMetadata(title="Song", artist="Band", year=2026)
    cmd = build_audio_copy_command(Path("in.m4a"), Path("out.m4a"), metadata=meta)
    assert "-c:a" in cmd and "copy" in cmd
    assert "-movflags" in cmd
    assert "title=Song" in cmd


@pytest.mark.skipif(not _has_ffmpeg(), reason="ffmpeg/ffprobe not installed")
def test_real_audio_copy_m4a_and_failure_preservation(tmp_path: Path) -> None:
    audio = _generate_synthetic_audio(tmp_path / "src_audio.m4a")
    meta = MediaMetadata(title="Lossless Copy", artist="Tester", year=2026)

    outputs = process_outputs(
        output_mode="audio_copy",
        output_stem=tmp_path / "copied_track",
        audio_path=audio,
        metadata=meta,
        cleanup_inputs=True,
    )

    assert len(outputs) == 1
    out = outputs[0]
    assert out.suffix == ".m4a" and out.exists()
    assert not audio.exists()
    info = probe_media(out)
    assert any(s["codec_name"] == "aac" for s in info["streams"])
    assert info["format"]["tags"]["title"] == "Lossless Copy"

    bad = tmp_path / "corrupt_copy.m4a"
    bad.write_bytes(b"garbage")
    bad_out = tmp_path / "out.m4a"
    with pytest.raises(PostProcessError):
        copy_audio_stream(bad, bad_out)
    assert bad.exists()
    assert not bad_out.exists()


@pytest.mark.skipif(not _has_ffmpeg(), reason="ffmpeg/ffprobe not installed")
def test_real_audio_copy_opus_from_webm(tmp_path: Path) -> None:
    src = tmp_path / "src_opus.webm"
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
            "libopus",
            str(src),
        ],
        check=True,
    )
    outputs = process_outputs(
        output_mode="audio_copy",
        output_stem=tmp_path / "copied_opus",
        audio_path=src,
        metadata=MediaMetadata(title="Opus Track", artist="Artist"),
        cleanup_inputs=True,
    )
    assert len(outputs) == 1
    out = outputs[0]
    assert out.suffix == ".opus" and out.exists()
    info = probe_media(out)
    assert any(s["codec_name"] == "opus" for s in info["streams"])


def test_choose_mux_container_promotes_webm_to_mkv_with_subtitles() -> None:
    assert choose_mux_container("webm", "opus", has_subtitles=False) == "webm"
    assert choose_mux_container("webm", "opus", has_subtitles=True) == "mkv"


@pytest.mark.skipif(not _has_ffmpeg(), reason="ffmpeg/ffprobe not installed")
def test_real_mux_with_subtitles_and_chapters_and_failure_cleanup(tmp_path: Path) -> None:
    video = _generate_synthetic_video(tmp_path / "v_sub.mp4")
    audio = _generate_synthetic_audio(tmp_path / "a_sub.m4a")
    srt = tmp_path / "fa.srt"
    srt.write_text("1\n00:00:00,000 --> 00:00:01,000\nسلام\n", encoding="utf-8")
    chapters = (
        Chapter(start_seconds=0.0, end_seconds=0.5, title="Part 1"),
        Chapter(start_seconds=0.5, end_seconds=1.0, title="Part 2"),
    )
    out = tmp_path / "with_subs.mkv"
    mux_streams(
        video,
        audio,
        out,
        subtitles=(SubtitleInput(path=srt, lang="fa", title="Persian", is_default=True),),
        chapters=chapters,
    )
    assert out.exists()
    info = probe_media(out)
    codec_types = {s["codec_type"] for s in info["streams"]}
    assert {"video", "audio", "subtitle"}.issubset(codec_types)
    sub_stream = next(s for s in info["streams"] if s["codec_type"] == "subtitle")
    assert sub_stream.get("tags", {}).get("language") == "fa"
    assert len(info.get("chapters") or []) == 2

    bad_srt = tmp_path / "bad.srt"
    bad_srt.write_bytes(b"not valid srt")
    fail_out = tmp_path / "fail.mkv"
    with pytest.raises(PostProcessError):
        mux_streams(video, audio, fail_out, subtitles=(SubtitleInput(path=bad_srt, lang="fa"),))
    assert video.exists() and audio.exists() and bad_srt.exists()
    assert not fail_out.exists()
