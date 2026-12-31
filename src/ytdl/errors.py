"""Typed error taxonomy shared across all backend providers and downloaders."""

from __future__ import annotations


class BackendError(RuntimeError):
    """Base exception for backend extraction or resolution failures."""

    def __init__(self, message: str, *, backend: str | None = None) -> None:
        super().__init__(message)
        self.backend = backend


class AuthRequiredError(BackendError):
    """YouTube requested sign-in cookies / authentication for this request."""


class VideoUnavailableError(BackendError):
    """The requested video is deleted, private, or otherwise unavailable."""


class GeoBlockedError(BackendError):
    """The video is restricted in the caller's region."""


class RateLimitedError(BackendError):
    """The backend or upstream source rate-limited the request (HTTP 429)."""


class ExpiredUrlError(BackendError):
    """A previously signed media stream URL has expired (HTTP 403/410)."""


class NetworkTimeoutError(BackendError):
    """The request timed out before completing."""


class UnsupportedUrlError(BackendError):
    """The provided URL is not supported by the backend."""


class FormatNotFoundError(BackendError):
    """The requested format ID or quality could not be resolved."""


def classify_ytdlp_error(stderr: str, *, backend: str = "yt-dlp") -> BackendError:
    """Map raw ``yt-dlp`` error output into a typed ``BackendError`` subclass."""
    text = (stderr or "").strip() or "yt-dlp extraction failed."
    lowered = text.lower()

    if any(
        token in lowered
        for token in (
            "sign in to confirm",
            "not a bot",
            "cookies-from-browser",
            "login required",
            "please sign in",
            "members-only",
            "instagram sent an empty media response",
            "empty media response",
            "requested content is not available",
            "inappropriate",
        )
    ):
        return AuthRequiredError(text, backend=backend)
    if any(
        token in lowered
        for token in (
            "geo-restricted",
            "not made this video available in your country",
            "blocked it in your country",
        )
    ):
        return GeoBlockedError(text, backend=backend)
    if any(
        token in lowered
        for token in (
            "video unavailable",
            "private video",
            "has been removed",
            "this video is unavailable",
        )
    ):
        return VideoUnavailableError(text, backend=backend)
    if any(token in lowered for token in ("http error 429", "too many requests", "rate limit", "rate-limit reached")):
        return RateLimitedError(text, backend=backend)
    if any(
        token in lowered
        for token in ("http error 403", "http error 410", "403 forbidden", "410 gone")
    ):
        return ExpiredUrlError(text, backend=backend)
    if any(token in lowered for token in ("timed out", "timeout")):
        return NetworkTimeoutError(text, backend=backend)
    if any(token in lowered for token in ("unsupported url", "not a valid url")):
        return UnsupportedUrlError(text, backend=backend)
    return BackendError(text, backend=backend)
