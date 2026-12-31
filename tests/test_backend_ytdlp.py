"""Offline unit tests for backend contract, models, errors, and YtDlpBackend."""

import json
import subprocess

import pytest

from ytdl.backends import BackendProvider, YtDlpBackend
from ytdl.errors import (
    BackendError,
    ExpiredUrlError,
    FormatNotFoundError,
    GeoBlockedError,
    NetworkTimeoutError,
    RateLimitedError,
    UnsupportedUrlError,
    VideoUnavailableError,
    classify_ytdlp_error,
)
from ytdl.models import StreamRef


def _sample_payload() -> dict[str, object]:
    return {
        "id": "abc123",
        "title": "Sample Video",
        "webpage_url": "https://youtube.com/watch?v=abc123",
        "duration": 185,
        "uploader": "Channel Name",
        "upload_date": "20260512",
        "thumbnail": "https://img.youtube.com/vi/abc123/maxresdefault.jpg",
        "formats": [
            {
                "format_id": "sb0",
                "ext": "mhtml",
                "vcodec": "none",
                "acodec": "none",
                "url": "https://example.com/sb",
            },
            {
                "format_id": "137",
                "ext": "mp4",
                "vcodec": "avc1.640028",
                "acodec": "none",
                "width": 1920,
                "height": 1080,
                "fps": 30,
                "tbr": 4200,
                "filesize": 50_000_000,
                "url": "https://cdn.example/video-1080.mp4",
                "http_headers": {"User-Agent": "test-agent"},
            },
            {
                "format_id": "251",
                "ext": "webm",
                "vcodec": "none",
                "acodec": "opus",
                "abr": 160,
                "filesize_approx": 3_500_000,
                "language": "en",
                "url": "https://cdn.example/audio-opus.webm",
            },
            {
                "format_id": "18",
                "ext": "mp4",
                "vcodec": "avc1.42001E",
                "acodec": "mp4a.40.2",
                "width": 640,
                "height": 360,
                "fps": 30,
                "tbr": 600,
                "filesize": 12_000_000,
                "url": "https://cdn.example/prog-360.mp4",
            },
            {
                "format_id": "nourl",
                "ext": "mp4",
                "vcodec": "avc1",
                "acodec": "none",
            },
        ],
    }


def _json_runner(payload: dict[str, object]):
    def runner(cmd: list[str]) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(
            args=cmd, returncode=0, stdout=json.dumps(payload), stderr=""
        )

    return runner


def test_ytdlp_backend_conforms_to_protocol() -> None:
    backend = YtDlpBackend(runner=_json_runner(_sample_payload()))
    assert isinstance(backend, BackendProvider)


def test_resolve_separates_adaptive_and_progressive_and_skips_storyboards() -> None:
    backend = YtDlpBackend(runner=_json_runner(_sample_payload()))
    info = backend.resolve("https://youtube.com/watch?v=abc123")

    assert info.video_id == "abc123"
    assert info.upload_year == 2026
    assert [f.format_id for f in info.video_formats] == ["137"]
    assert [f.format_id for f in info.audio_formats] == ["251"]
    assert [f.format_id for f in info.progressive_formats] == ["18"]
    assert info.video_formats[0].resolution_label == "1080p"
    assert info.audio_formats[0].language == "en"
    assert info.audio_formats[0].filesize == 3_500_000


def test_player_client_argument_forwarded() -> None:
    seen_cmds: list[list[str]] = []

    def runner(cmd: list[str]) -> subprocess.CompletedProcess[str]:
        seen_cmds.append(cmd)
        return subprocess.CompletedProcess(
            args=cmd, returncode=0, stdout=json.dumps(_sample_payload()), stderr=""
        )

    backend = YtDlpBackend(player_client="ios", runner=runner)
    assert backend.name == "yt-dlp:ios"
    backend.resolve("https://youtube.com/watch?v=abc123")

    assert "--extractor-args" in seen_cmds[0]
    assert "youtube:player_client=ios" in seen_cmds[0]


def test_invalid_player_client_rejected() -> None:
    with pytest.raises(ValueError, match="Unsupported player client"):
        YtDlpBackend(player_client="blackberry")


def test_get_stream_url_and_missing_format() -> None:
    backend = YtDlpBackend(runner=_json_runner(_sample_payload()))
    stream = backend.get_stream_url("https://youtube.com/watch?v=abc123", "137")
    assert stream.url == "https://cdn.example/video-1080.mp4"
    assert stream.headers == {"User-Agent": "test-agent"}

    with pytest.raises(FormatNotFoundError):
        backend.get_stream_url("https://youtube.com/watch?v=abc123", "999")


def test_probe_matches_stream_ref() -> None:
    backend = YtDlpBackend(runner=_json_runner(_sample_payload()))
    ref = StreamRef(
        source_url="https://youtube.com/watch?v=abc123",
        format_id="137",
        backend_name="yt-dlp",
        ext="mp4",
        kind="video",
        height=1080,
    )
    result = backend.probe(ref.source_url, stream_ref=ref)
    assert result.available is True
    assert result.resolved_stream is not None
    assert result.resolved_stream.format_id == "137"


@pytest.mark.parametrize(
    ("stderr", "expected_cls"),
    [
        ("ERROR: Video unavailable", VideoUnavailableError),
        ("ERROR: The uploader has not made this video available in your country", GeoBlockedError),
        ("ERROR: HTTP Error 429: Too Many Requests", RateLimitedError),
        ("ERROR: HTTP Error 403: Forbidden", ExpiredUrlError),
        ("ERROR: Read timed out.", NetworkTimeoutError),
        ("ERROR: Unsupported URL: https://foo.bar", UnsupportedUrlError),
        ("ERROR: Something completely weird", BackendError),
    ],
)
def test_classify_ytdlp_error(stderr: str, expected_cls: type[BackendError]) -> None:
    err = classify_ytdlp_error(stderr)
    assert isinstance(err, expected_cls)


def test_timeout_during_subprocess_raises_network_timeout() -> None:
    def runner(cmd: list[str]) -> subprocess.CompletedProcess[str]:
        raise subprocess.TimeoutExpired(cmd=cmd, timeout=5.0)

    backend = YtDlpBackend(timeout=5.0, runner=runner)
    with pytest.raises(NetworkTimeoutError):
        backend.resolve("https://youtube.com/watch?v=abc123")


def test_stream_ref_round_trip() -> None:
    ref = StreamRef(
        source_url="https://youtube.com/watch?v=abc123",
        format_id="251",
        backend_name="yt-dlp",
        ext="webm",
        kind="audio",
        abr_kbps=160.0,
        filesize=3_500_000,
        acodec="opus",
        language="en",
        is_original_audio=True,
        is_drc=False,
        has_drm=False,
    )
    assert StreamRef.from_dict(ref.to_dict()) == ref


def test_stream_ref_legacy_dict_defaults_safely() -> None:
    legacy = {
        "source_url": "https://youtube.com/watch?v=abc123",
        "format_id": "137",
        "backend_name": "yt-dlp",
        "ext": "mp4",
        "kind": "video",
        "height": 1080,
    }
    ref = StreamRef.from_dict(legacy)
    assert ref.vcodec_family is None
    assert ref.acodec_family is None
    assert ref.dynamic_range is None
    assert ref.language is None
    assert ref.is_original_audio is False
    assert ref.is_drc is False
    assert ref.has_drm is False


def test_resolve_normalizes_extended_media_attributes() -> None:
    payload = _sample_payload()
    payload["formats"] = [
        {
            "format_id": "701",
            "ext": "mp4",
            "vcodec": "av01.0.12M.10",
            "acodec": "none",
            "width": 3840,
            "height": 2160,
            "fps": 60,
            "tbr": 12000,
            "dynamic_range": "HDR10",
            "url": "https://cdn.example/av1-hdr.mp4",
        },
        {
            "format_id": "251-1",
            "ext": "webm",
            "vcodec": "none",
            "acodec": "opus",
            "abr": 160,
            "asr": 48000,
            "audio_channels": 2,
            "language": "en",
            "language_preference": 10,
            "format_note": "English original (default), medium",
            "url": "https://cdn.example/audio-orig.webm",
        },
        {
            "format_id": "251-drc",
            "ext": "webm",
            "vcodec": "none",
            "acodec": "opus",
            "abr": 160,
            "asr": 48000,
            "audio_channels": 2,
            "language": "en",
            "format_note": "medium, DRC",
            "url": "https://cdn.example/audio-drc.webm",
        },
        {
            "format_id": "999-drm",
            "ext": "mp4",
            "vcodec": "avc1.640028",
            "acodec": "none",
            "height": 1080,
            "has_drm": True,
            "url": "https://cdn.example/drm.mp4",
        },
    ]
    backend = YtDlpBackend(runner=_json_runner(payload))
    info = backend.resolve("https://youtube.com/watch?v=abc123")

    hdr = next(f for f in info.formats if f.format_id == "701")
    assert hdr.vcodec_family == "av1"
    assert hdr.dynamic_range == "HDR10"
    assert hdr.bit_depth == 10
    assert hdr.is_hdr is True

    orig = next(f for f in info.formats if f.format_id == "251-1")
    assert orig.acodec_family == "opus"
    assert orig.sample_rate_hz == 48000
    assert orig.channels == 2
    assert orig.is_original_audio is True
    assert orig.is_drc is False

    drc = next(f for f in info.formats if f.format_id == "251-drc")
    assert drc.is_drc is True

    drm = next(f for f in info.formats if f.format_id == "999-drm")
    assert drm.has_drm is True


def test_probe_fallback_preserves_video_codec_and_original_audio() -> None:
    payload = _sample_payload()
    payload["formats"] = [
        {
            "format_id": "137-new",
            "ext": "mp4",
            "vcodec": "avc1.640028",
            "acodec": "none",
            "height": 1080,
            "fps": 30,
            "tbr": 4200,
            "dynamic_range": "SDR",
            "url": "https://cdn.example/h264-1080.mp4",
        },
        {
            "format_id": "399-new",
            "ext": "mp4",
            "vcodec": "av01.0.08M.08",
            "acodec": "none",
            "height": 1080,
            "fps": 60,
            "tbr": 2500,
            "dynamic_range": "SDR",
            "url": "https://cdn.example/av1-1080.mp4",
        },
        {
            "format_id": "dub-hi",
            "ext": "webm",
            "vcodec": "none",
            "acodec": "opus",
            "abr": 256,
            "language": "es",
            "format_note": "Spanish (auto-dubbed)",
            "url": "https://cdn.example/audio-dub.webm",
        },
        {
            "format_id": "orig-en",
            "ext": "webm",
            "vcodec": "none",
            "acodec": "opus",
            "abr": 128,
            "language": "en",
            "language_preference": 10,
            "format_note": "English original",
            "url": "https://cdn.example/audio-en.webm",
        },
    ]
    backend = YtDlpBackend(runner=_json_runner(payload))

    video_ref = StreamRef(
        source_url="https://youtube.com/watch?v=abc123",
        format_id="137-expired",
        backend_name="yt-dlp",
        ext="mp4",
        kind="video",
        height=1080,
        fps=30,
        vcodec="avc1.640028",
        dynamic_range="SDR",
    )
    video_res = backend.probe(video_ref.source_url, stream_ref=video_ref)
    assert video_res.available is True
    assert video_res.resolved_stream is not None
    assert video_res.resolved_stream.format_id == "137-new"

    audio_ref = StreamRef(
        source_url="https://youtube.com/watch?v=abc123",
        format_id="251-expired",
        backend_name="yt-dlp",
        ext="webm",
        kind="audio",
        acodec="opus",
        language="en",
        is_original_audio=True,
        abr_kbps=160,
    )
    audio_res = backend.probe(audio_ref.source_url, stream_ref=audio_ref)
    assert audio_res.available is True
    assert audio_res.resolved_stream is not None
    assert audio_res.resolved_stream.format_id == "orig-en"


def test_resolve_normalizes_subtitles_auto_captions_and_chapters() -> None:
    payload = _sample_payload()
    payload["subtitles"] = {
        "fa": [{"ext": "vtt", "url": "https://cdn.example/fa.vtt", "name": "Persian"}]
    }
    payload["automatic_captions"] = {
        "en": [{"ext": "json3", "url": "https://cdn.example/en.json3"}]
    }
    payload["chapters"] = [
        {"start_time": 10.0, "end_time": 25.0, "title": "Second"},
        {"start_time": 0.0, "end_time": 10.0, "title": "First"},
    ]
    info = YtDlpBackend(runner=_json_runner(payload)).resolve("https://youtube.com/watch?v=abc123")

    assert len(info.subtitles) == 1
    assert info.subtitles[0].lang == "fa"
    assert info.subtitles[0].is_auto is False
    assert info.subtitles[0].variants[0].ext == "vtt"
    assert len(info.automatic_captions) == 1
    assert info.automatic_captions[0].is_auto is True
    assert [c.title for c in info.chapters] == ["First", "Second"]


def test_resolve_defaults_missing_subtitles_and_chapters_to_empty_tuples() -> None:
    info = YtDlpBackend(runner=_json_runner(_sample_payload())).resolve(
        "https://youtube.com/watch?v=abc123"
    )
    assert info.subtitles == ()
    assert info.automatic_captions == ()
    assert info.chapters == ()


def test_ytdlp_backend_forwards_proxy_argument() -> None:
    backend = YtDlpBackend(
        proxy_url="socks5h://127.0.0.1:10808",
        runner=_json_runner(_sample_payload()),
    )
    cmd = backend.build_command("https://youtube.com/watch?v=abc123")
    assert "--proxy" in cmd
    assert cmd[cmd.index("--proxy") + 1] == "socks5h://127.0.0.1:10808"
