"""Shared HTTP helpers, YouTube ID extraction, and backend instance registry."""

from __future__ import annotations

from dataclasses import dataclass, field
import re
from urllib.parse import parse_qs, urlparse

import httpx

from ytdl.backends.base import BackendProvider
from ytdl.backends.ytdlp import YtDlpBackend
from ytdl.errors import (
    BackendError,
    NetworkTimeoutError,
    RateLimitedError,
    UnsupportedUrlError,
)

_YT_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")
_YOUTUBE_HOSTS = {
    "youtube.com",
    "www.youtube.com",
    "m.youtube.com",
    "music.youtube.com",
    "youtu.be",
}


def extract_youtube_video_id(url: str) -> str:
    """Extract an 11-character YouTube video ID from common URL formats."""
    parsed = urlparse(url.strip())
    host = (parsed.hostname or "").lower()
    if host not in _YOUTUBE_HOSTS:
        raise UnsupportedUrlError(f"Not a recognized YouTube URL: {url}")

    if host == "youtu.be":
        candidate = parsed.path.strip("/").split("/")[0]
        if _YT_ID_RE.match(candidate):
            return candidate
    else:
        query_v = parse_qs(parsed.query).get("v", [])
        if query_v and _YT_ID_RE.match(query_v[0]):
            return query_v[0]
        parts = [p for p in parsed.path.split("/") if p]
        if len(parts) >= 2 and parts[0] in {"shorts", "embed", "live"}:
            if _YT_ID_RE.match(parts[1]):
                return parts[1]

    raise UnsupportedUrlError(f"Could not extract YouTube video ID from URL: {url}")


def raise_for_api_status(response: httpx.Response, *, backend: str) -> None:
    """Normalize HTTP failure status codes into typed ``BackendError`` exceptions."""
    if response.status_code == 429:
        raise RateLimitedError(f"{backend} returned HTTP 429 (rate limited)", backend=backend)
    if response.status_code >= 400:
        raise BackendError(
            f"{backend} returned HTTP {response.status_code}", backend=backend
        )


def request_json(
    *,
    method: str,
    url: str,
    backend: str,
    timeout: float,
    client: httpx.Client | None = None,
    json_body: dict[str, object] | None = None,
    headers: dict[str, str] | None = None,
    proxy_url: str | None = None,
) -> dict[str, object]:
    """Perform a short-timeout JSON API call with normalized error handling."""
    owns_client = client is None
    if owns_client:
        kwargs: dict[str, object] = {"timeout": timeout, "follow_redirects": True}
        cleaned_proxy = proxy_url.strip() if proxy_url else None
        if cleaned_proxy:
            kwargs["proxy"] = cleaned_proxy
        http_client = httpx.Client(**kwargs)  # type: ignore[arg-type]
    else:
        http_client = client
    assert http_client is not None
    try:
        try:
            response = http_client.request(
                method,
                url,
                json=json_body,
                headers=headers,
            )
        except httpx.TimeoutException as exc:
            raise NetworkTimeoutError(f"{backend} timed out: {exc}", backend=backend) from exc
        except httpx.HTTPError as exc:
            raise BackendError(f"{backend} HTTP error: {exc}", backend=backend) from exc

        raise_for_api_status(response, backend=backend)
        try:
            data = response.json()
        except ValueError as exc:
            raise BackendError(f"{backend} returned invalid JSON: {exc}", backend=backend) from exc
        if not isinstance(data, dict):
            raise BackendError(f"{backend} returned unexpected JSON root", backend=backend)
        return data
    finally:
        if owns_client:
            http_client.close()


@dataclass(frozen=True)
class BackendRegistryConfig:
    """Configuration controlling which backends are active."""

    enable_ytdlp: bool = True
    ytdlp_clients: tuple[str, ...] = ("default",)
    cobalt_instances: tuple[str, ...] = field(default_factory=tuple)
    piped_instances: tuple[str, ...] = field(default_factory=tuple)
    invidious_instances: tuple[str, ...] = field(default_factory=tuple)
    api_timeout: float = 8.0
    cookies_from_browser: str | None = None
    cookies_file: str | None = None
    proxy_url: str | None = None


def build_backends(config: BackendRegistryConfig) -> list[BackendProvider]:
    """Construct enabled ``BackendProvider`` instances from config."""
    from ytdl.backends.cobalt import CobaltBackend
    from ytdl.backends.invidious import InvidiousBackend
    from ytdl.backends.piped import PipedBackend

    backends: list[BackendProvider] = []
    if config.enable_ytdlp:
        for client_name in config.ytdlp_clients:
            backends.append(
                YtDlpBackend(
                    player_client=client_name,
                    cookies_from_browser=config.cookies_from_browser,
                    cookies_file=config.cookies_file,
                    proxy_url=config.proxy_url,
                )
            )
    for base_url in config.cobalt_instances:
        if base_url.strip():
            backends.append(
                CobaltBackend(base_url, timeout=config.api_timeout, proxy_url=config.proxy_url)
            )
    for base_url in config.piped_instances:
        if base_url.strip():
            backends.append(
                PipedBackend(base_url, timeout=config.api_timeout, proxy_url=config.proxy_url)
            )
    for base_url in config.invidious_instances:
        if base_url.strip():
            backends.append(
                InvidiousBackend(base_url, timeout=config.api_timeout, proxy_url=config.proxy_url)
            )
    return backends
