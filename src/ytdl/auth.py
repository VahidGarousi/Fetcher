"""YouTube authentication / cookie helpers using yt-dlp's documented options."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
import shutil
import webbrowser

YOUTUBE_LOGIN_URL = "https://www.youtube.com/"
COOKIES_GUIDE_URL = (
    "https://github.com/yt-dlp/yt-dlp/wiki/FAQ#how-do-i-pass-cookies-to-yt-dlp"
)

# Mapping from yt-dlp browser identifier to executable name(s) on PATH.
_BROWSER_BINARIES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("firefox", ("firefox",)),
    ("chrome", ("google-chrome", "google-chrome-stable")),
    ("chromium", ("chromium", "chromium-browser")),
    ("brave", ("brave", "brave-browser")),
    ("edge", ("microsoft-edge", "microsoft-edge-stable")),
    ("vivaldi", ("vivaldi", "vivaldi-stable")),
    ("opera", ("opera",)),
)


def detect_installed_browsers(
    which: Callable[[str], str | None] = shutil.which,
) -> list[str]:
    """Return yt-dlp browser identifiers whose executables exist on PATH."""
    found: list[str] = []
    for browser_id, binaries in _BROWSER_BINARIES:
        if any(which(binary) is not None for binary in binaries):
            found.append(browser_id)
    return found


def open_url(url: str) -> bool:
    """Open a URL in the user's default browser without raising on headless setups."""
    try:
        return bool(webbrowser.open(url))
    except Exception:
        return False


def validate_cookies_file(path_text: str) -> Path:
    """Validate that a user-supplied ``cookies.txt`` path exists and is readable."""
    cleaned = path_text.strip()
    if not cleaned:
        raise ValueError("Please provide a path to a cookies.txt file.")
    resolved = Path(cleaned).expanduser()
    if not resolved.exists() or not resolved.is_file():
        raise ValueError(f"Cookies file not found: {resolved}")
    return resolved
