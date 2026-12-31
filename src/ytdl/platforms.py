"""Platform detection, Instagram URL classification, and optional gallery-dl image extraction."""

from __future__ import annotations

from collections.abc import Callable
import json
from pathlib import Path
import shutil
import subprocess
from typing import Any, Literal
from urllib.parse import urlparse

from ytdl.models import ImageAsset

PlatformName = Literal[
    "youtube",
    "instagram",
    "tiktok",
    "twitter",
    "reddit",
    "pinterest",
    "twitch",
    "soundcloud",
    "generic",
]

InstagramKind = Literal["reel", "post", "story", "highlight", "profile", "tag", "unknown"]

_YOUTUBE_HOSTS = {
    "youtube.com",
    "www.youtube.com",
    "m.youtube.com",
    "music.youtube.com",
    "youtu.be",
}
_INSTAGRAM_HOSTS = {
    "instagram.com",
    "www.instagram.com",
    "m.instagram.com",
    "instagr.am",
    "www.instagr.am",
}
_TIKTOK_HOSTS = {"tiktok.com", "www.tiktok.com", "m.tiktok.com", "vm.tiktok.com", "vt.tiktok.com"}
_TWITTER_HOSTS = {"x.com", "www.x.com", "twitter.com", "www.twitter.com", "mobile.twitter.com"}
_REDDIT_HOSTS = {"reddit.com", "www.reddit.com", "old.reddit.com", "redd.it", "v.redd.it"}
_PINTEREST_HOSTS = {"pinterest.com", "www.pinterest.com", "pin.it"}
_TWITCH_HOSTS = {"twitch.tv", "www.twitch.tv", "m.twitch.tv", "clips.twitch.tv"}
_SOUNDCLOUD_HOSTS = {"soundcloud.com", "www.soundcloud.com", "m.soundcloud.com", "on.soundcloud.com"}

_PLATFORM_LABELS: dict[str, str] = {
    "youtube": "YouTube",
    "instagram": "Instagram",
    "tiktok": "TikTok",
    "twitter": "X",
    "reddit": "Reddit",
    "pinterest": "Pinterest",
    "twitch": "Twitch",
    "soundcloud": "SoundCloud",
    "generic": "Link",
}

_IMAGE_EXTS = {"jpg", "jpeg", "png", "webp", "heic", "gif"}


def detect_platform(url: str) -> PlatformName:
    """Identify the source platform from a URL (falls back to ``generic``)."""
    host = (urlparse(url.strip()).hostname or "").lower()
    if host in _YOUTUBE_HOSTS or host.endswith(".youtube.com"):
        return "youtube"
    if host in _INSTAGRAM_HOSTS:
        return "instagram"
    if host in _TIKTOK_HOSTS:
        return "tiktok"
    if host in _TWITTER_HOSTS:
        return "twitter"
    if host in _REDDIT_HOSTS:
        return "reddit"
    if host in _PINTEREST_HOSTS:
        return "pinterest"
    if host in _TWITCH_HOSTS:
        return "twitch"
    if host in _SOUNDCLOUD_HOSTS:
        return "soundcloud"
    return "generic"


def platform_label(platform: str) -> str:
    """Return a friendly display label for a platform key."""
    return _PLATFORM_LABELS.get(platform.lower(), "Link")


def classify_instagram_url(url: str) -> InstagramKind:
    """Classify an Instagram URL path into reel/post/story/highlight/profile/tag."""
    if detect_platform(url) != "instagram":
        return "unknown"
    parts = [p for p in urlparse(url.strip()).path.split("/") if p]
    if not parts:
        return "unknown"
    head = parts[0].lower()
    if head in {"reel", "reels"}:
        return "reel"
    if head in {"p", "tv"}:
        return "post"
    if head == "stories":
        if len(parts) >= 2 and parts[1].lower() == "highlights":
            return "highlight"
        return "story"
    if head == "explore" and len(parts) >= 2 and parts[1].lower() == "tags":
        return "tag"
    if head not in {"accounts", "direct", "about", "legal", "developer"}:
        return "profile"
    return "unknown"


def is_instagram_carousel_candidate(url: str) -> bool:
    """Return True for Instagram ``/p/`` or ``/tv/`` links that may contain multiple slides."""
    return classify_instagram_url(url) == "post"


def is_instagram_story_url(url: str) -> bool:
    """Return True for Instagram story or highlight links (usually login-gated)."""
    return classify_instagram_url(url) in {"story", "highlight"}


def has_gallery_dl() -> bool:
    """Return True when the optional ``gallery-dl`` binary is available on PATH."""
    return shutil.which("gallery-dl") is not None


RunnerFn = Callable[[list[str]], subprocess.CompletedProcess[str]]


def resolve_images_with_gallery_dl(
    url: str,
    *,
    cookies_from_browser: str | None = None,
    cookies_file: Path | str | None = None,
    proxy_url: str | None = None,
    timeout: float = 25.0,
    runner: RunnerFn | None = None,
) -> tuple[str | None, str | None, tuple[ImageAsset, ...]]:
    """Extract image assets for a public post/carousel via optional ``gallery-dl``.

    Returns ``(title, uploader, images)``. Never raises if ``gallery-dl`` is absent.
    """
    if runner is None and not has_gallery_dl():
        return None, None, ()

    cmd = ["gallery-dl", "--dump-json", "--no-download"]
    if cookies_from_browser:
        cmd.extend(["--cookies-from-browser", cookies_from_browser])
    elif cookies_file:
        cmd.extend(["--cookies", str(Path(cookies_file).expanduser())])
    if proxy_url and proxy_url.strip():
        cmd.extend(["--proxy", proxy_url.strip()])
    cmd.append(url)

    try:
        completed = (
            runner(cmd)
            if runner is not None
            else subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, check=False)
        )
    except (OSError, subprocess.TimeoutExpired):
        return None, None, ()

    if completed.returncode != 0 or not completed.stdout.strip():
        return None, None, ()

    try:
        raw_items = json.loads(completed.stdout)
    except json.JSONDecodeError:
        return None, None, ()

    if not isinstance(raw_items, list):
        return None, None, ()

    title: str | None = None
    uploader: str | None = None
    images: list[ImageAsset] = []
    for entry in raw_items:
        # gallery-dl emits [code, url_or_dict, metadata] tuples
        if not isinstance(entry, list) or len(entry) < 2:
            continue
        code = entry[0]
        if code == 2 and isinstance(entry[1], dict):
            meta = entry[1]
            title = title or (str(meta.get("description") or "").strip()[:80] or None)
            uploader = uploader or (str(meta.get("username") or "").strip() or None)
        elif code == 3 and isinstance(entry[1], str):
            media_url = entry[1]
            meta = entry[2] if len(entry) >= 3 and isinstance(entry[2], dict) else {}
            ext = str(meta.get("extension") or Path(urlparse(media_url).path).suffix.lstrip(".") or "jpg").lower()
            if ext not in _IMAGE_EXTS:
                continue
            title = title or (str(meta.get("description") or "").strip()[:80] or None)
            uploader = uploader or (str(meta.get("username") or "").strip() or None)
            headers = meta.get("http_headers") if isinstance(meta.get("http_headers"), dict) else {}
            images.append(
                ImageAsset(
                    url=media_url,
                    ext=ext,
                    width=int(meta["width"]) if meta.get("width") is not None else None,
                    height=int(meta["height"]) if meta.get("height") is not None else None,
                    index=len(images) + 1,
                    http_headers={str(k): str(v) for k, v in headers.items()},
                )
            )
    return title, uploader, tuple(images)
