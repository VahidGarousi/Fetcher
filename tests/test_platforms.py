"""Tests for multi-platform detection, Instagram URL classification, carousels, and images."""

from __future__ import annotations

import json
import subprocess

import pytest

from ytdl.backends.ytdlp import YtDlpBackend, normalize_ytdlp_info
from ytdl.errors import AuthRequiredError, RateLimitedError, classify_ytdlp_error
from ytdl.models import ImageAsset
from ytdl.platforms import (
    classify_instagram_url,
    detect_platform,
    is_instagram_carousel_candidate,
    is_instagram_story_url,
    platform_label,
    resolve_images_with_gallery_dl,
)
from ytdl.segmented import ALL_CATEGORIES, classify_category


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        ("https://www.youtube.com/watch?v=abc12345678", "youtube"),
        ("https://youtu.be/abc12345678", "youtube"),
        ("https://www.instagram.com/reel/C12345/", "instagram"),
        ("https://instagr.am/p/C98765/", "instagram"),
        ("https://www.tiktok.com/@user/video/12345", "tiktok"),
        ("https://x.com/user/status/999", "twitter"),
        ("https://twitter.com/user/status/999", "twitter"),
        ("https://www.reddit.com/r/linux/comments/abc/", "reddit"),
        ("https://pin.it/12345", "pinterest"),
        ("https://www.twitch.tv/videos/123", "twitch"),
        ("https://soundcloud.com/artist/track", "soundcloud"),
        ("https://example.com/media/video.mp4", "generic"),
    ],
)
def test_detect_platform(url: str, expected: str) -> None:
    assert detect_platform(url) == expected
    assert platform_label(expected)


def test_instagram_url_classification() -> None:
    assert classify_instagram_url("https://www.instagram.com/reel/ABC/") == "reel"
    assert classify_instagram_url("https://www.instagram.com/reels/ABC/") == "reel"
    assert classify_instagram_url("https://www.instagram.com/p/XYZ/") == "post"
    assert classify_instagram_url("https://www.instagram.com/tv/XYZ/") == "post"
    assert classify_instagram_url("https://www.instagram.com/stories/user/12345/") == "story"
    assert classify_instagram_url("https://www.instagram.com/stories/highlights/987/") == "highlight"
    assert classify_instagram_url("https://www.instagram.com/explore/tags/coding/") == "tag"
    assert classify_instagram_url("https://www.instagram.com/nasa/") == "profile"

    assert is_instagram_carousel_candidate("https://www.instagram.com/p/XYZ/")
    assert not is_instagram_carousel_candidate("https://www.instagram.com/reel/ABC/")
    assert is_instagram_story_url("https://www.instagram.com/stories/user/123/")
    assert is_instagram_story_url("https://www.instagram.com/stories/highlights/987/")


def test_images_category_classification() -> None:
    assert "images" in ALL_CATEGORIES
    assert classify_category("https://cdn.example.com/photo.jpg") == "images"
    assert classify_category("slide_01.webp") == "images"
    assert classify_category("cover.png") == "images"


def test_ytdlp_omits_no_playlist_for_instagram_carousel() -> None:
    backend = YtDlpBackend(player_client="ios")
    ig_cmd = backend.build_command("https://www.instagram.com/p/XYZ/")
    assert "--no-playlist" not in ig_cmd
    assert "--extractor-args" not in ig_cmd  # YouTube-only client flag

    yt_cmd = backend.build_command("https://www.youtube.com/watch?v=abc12345678")
    assert "--no-playlist" in yt_cmd
    assert "--extractor-args" in yt_cmd


def test_normalize_carousel_entries() -> None:
    payload = {
        "id": "CAROUSEL1",
        "title": "IG Carousel",
        "webpage_url": "https://www.instagram.com/p/CAROUSEL1/",
        "entries": [
            {
                "formats": [
                    {
                        "format_id": "v1",
                        "ext": "mp4",
                        "url": "https://cdn.example.com/v1.mp4",
                        "vcodec": "avc1",
                        "acodec": "mp4a",
                        "height": 1080,
                    }
                ]
            }
        ],
    }
    info = normalize_ytdlp_info(
        payload,
        source_url="https://www.instagram.com/p/CAROUSEL1/",
        backend_name="yt-dlp",
        images=(ImageAsset(url="https://cdn.example.com/img1.jpg", ext="jpg", index=1),),
    )
    assert info.platform == "instagram"
    assert len(info.formats) == 1
    assert len(info.images) == 1
    assert info.images[0].ext == "jpg"


def test_instagram_error_classification() -> None:
    assert isinstance(
        classify_ytdlp_error("ERROR: Instagram sent an empty media response"),
        AuthRequiredError,
    )
    assert isinstance(
        classify_ytdlp_error("ERROR: Rate-limit reached"),
        RateLimitedError,
    )


def test_gallery_dl_parser() -> None:
    fake_output = json.dumps(
        [
            [2, {"username": "nasa", "description": "Nebula shot"}],
            [3, "https://cdn.example.com/1.jpg", {"extension": "jpg", "width": 1080, "height": 1350}],
            [3, "https://cdn.example.com/2.mp4", {"extension": "mp4"}],
            [3, "https://cdn.example.com/3.webp", {"extension": "webp", "width": 1080, "height": 1080}],
        ]
    )

    def _runner(_cmd: list[str]) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(_cmd, 0, stdout=fake_output, stderr="")

    title, uploader, images = resolve_images_with_gallery_dl(
        "https://www.instagram.com/p/ABC/", runner=_runner
    )
    assert title == "Nebula shot"
    assert uploader == "nasa"
    assert len(images) == 2
    assert [img.ext for img in images] == ["jpg", "webp"]
    assert [img.index for img in images] == [1, 2]
