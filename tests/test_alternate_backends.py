"""Unit tests for Cobalt, Piped, Invidious adapters and registry config."""

import httpx
import pytest

from ytdl.backends import (
    BackendProvider,
    BackendRegistryConfig,
    CobaltBackend,
    InvidiousBackend,
    PipedBackend,
    build_backends,
    extract_youtube_video_id,
)
from ytdl.errors import NetworkTimeoutError, RateLimitedError, UnsupportedUrlError

TEST_URL = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        ("https://www.youtube.com/watch?v=dQw4w9WgXcQ", "dQw4w9WgXcQ"),
        ("https://youtu.be/dQw4w9WgXcQ", "dQw4w9WgXcQ"),
        ("https://youtube.com/shorts/dQw4w9WgXcQ", "dQw4w9WgXcQ"),
        ("https://www.youtube.com/embed/dQw4w9WgXcQ", "dQw4w9WgXcQ"),
    ],
)
def test_extract_youtube_video_id(url: str, expected: str) -> None:
    assert extract_youtube_video_id(url) == expected


def test_extract_youtube_video_id_rejects_invalid() -> None:
    with pytest.raises(UnsupportedUrlError):
        extract_youtube_video_id("https://vimeo.com/123456")


def test_cobalt_resolve_and_protocol() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={"status": "tunnel", "url": "https://cobalt.example/dl/1", "filename": "song.mp4"},
        )

    backend = CobaltBackend(
        "https://cobalt.example",
        client=httpx.Client(transport=httpx.MockTransport(handler)),
    )
    assert isinstance(backend, BackendProvider)
    info = backend.resolve(TEST_URL)
    assert len(info.progressive_formats) == 1
    assert info.progressive_formats[0].url == "https://cobalt.example/dl/1"


def test_piped_resolve_normalizes_adaptive_and_audio() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "title": "Piped Video",
                "duration": 120,
                "uploader": "Test",
                "videoStreams": [
                    {
                        "url": "https://piped.example/v1080",
                        "videoOnly": True,
                        "format": "MPEG_4",
                        "height": 1080,
                        "fps": 60,
                        "codec": "avc1",
                        "itag": 137,
                        "contentLength": 5000000,
                    },
                    {
                        "url": "https://piped.example/v360",
                        "videoOnly": False,
                        "format": "MPEG_4",
                        "height": 360,
                        "itag": 18,
                    },
                ],
                "audioStreams": [
                    {
                        "url": "https://piped.example/a160",
                        "format": "M4A",
                        "codec": "mp4a",
                        "bitrate": 160000,
                        "itag": 140,
                    }
                ],
            },
        )

    backend = PipedBackend(
        "https://piped.example",
        client=httpx.Client(transport=httpx.MockTransport(handler)),
    )
    assert isinstance(backend, BackendProvider)
    info = backend.resolve(TEST_URL)
    assert info.title == "Piped Video"
    assert len(info.video_formats) == 1
    assert info.video_formats[0].height == 1080
    assert len(info.progressive_formats) == 1
    assert len(info.audio_formats) == 1
    assert info.audio_formats[0].abr_kbps == 160.0


def test_invidious_resolve_normalizes_streams() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "title": "Invidious Video",
                "lengthSeconds": 95,
                "author": "Uploader",
                "adaptiveFormats": [
                    {
                        "url": "https://inv.example/v",
                        "type": 'video/mp4; codecs="avc1"',
                        "resolution": "1080p",
                        "fps": 30,
                        "encoding": "h264",
                        "clen": "4000000",
                        "itag": "137",
                    },
                    {
                        "url": "https://inv.example/a",
                        "type": 'audio/mp4; codecs="mp4a.40.2"',
                        "bitrate": "128000",
                        "encoding": "aac",
                        "itag": "140",
                    },
                ],
                "formatStreams": [
                    {
                        "url": "https://inv.example/p",
                        "type": "video/mp4",
                        "resolution": "720p",
                        "itag": "22",
                    }
                ],
            },
        )

    backend = InvidiousBackend(
        "https://inv.example",
        client=httpx.Client(transport=httpx.MockTransport(handler)),
    )
    assert isinstance(backend, BackendProvider)
    info = backend.resolve(TEST_URL)
    assert info.video_formats[0].height == 1080
    assert info.audio_formats[0].ext == "m4a"
    assert info.progressive_formats[0].height == 720


def test_rate_limit_and_timeout_normalized() -> None:
    rl_client = httpx.Client(transport=httpx.MockTransport(lambda _: httpx.Response(429)))
    with pytest.raises(RateLimitedError):
        PipedBackend("https://piped.example", client=rl_client).resolve(TEST_URL)

    def timeout_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timed out")

    to_client = httpx.Client(transport=httpx.MockTransport(timeout_handler))
    with pytest.raises(NetworkTimeoutError):
        InvidiousBackend("https://inv.example", client=to_client).resolve(TEST_URL)

    probe = InvidiousBackend("https://inv.example", client=to_client).probe(TEST_URL)
    assert probe.available is False
    assert probe.error is not None


def test_build_backends_respects_config() -> None:
    cfg = BackendRegistryConfig(
        enable_ytdlp=True,
        ytdlp_clients=("default", "ios"),
        cobalt_instances=("https://cobalt.example",),
        piped_instances=("https://piped.example",),
        invidious_instances=("https://inv.example",),
    )
    backends = build_backends(cfg)
    assert [b.name for b in backends] == [
        "yt-dlp",
        "yt-dlp:ios",
        "cobalt:https://cobalt.example",
        "piped:https://piped.example",
        "invidious:https://inv.example",
    ]
