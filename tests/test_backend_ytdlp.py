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
    )
    assert StreamRef.from_dict(ref.to_dict()) == ref
