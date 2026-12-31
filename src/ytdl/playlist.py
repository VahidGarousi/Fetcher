"""Playlist expansion and failure-isolated batch execution."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
import json
import subprocess
from urllib.parse import parse_qs, urlparse

from ytdl.errors import BackendError, NetworkTimeoutError

RunnerFn = Callable[[list[str]], subprocess.CompletedProcess[str]]


@dataclass(frozen=True)
class BatchItemResult:
    """Result of processing a single URL in a batch or playlist."""

    url: str
    ok: bool
    outputs: tuple[str, ...] = ()
    backend: str | None = None
    error: str | None = None

    def to_dict(self) -> dict[str, object]:
        return {
            "url": self.url,
            "ok": self.ok,
            "outputs": list(self.outputs),
            "backend": self.backend,
            "error": self.error,
        }


def is_playlist_url(url: str) -> bool:
    """Return True if ``url`` points to a YouTube playlist."""
    parsed = urlparse(url.strip())
    query = parse_qs(parsed.query)
    return "/playlist" in parsed.path or ("list" in query and "v" not in query)


def expand_playlist_url(
    url: str,
    *,
    start: int | None = None,
    end: int | None = None,
    executable: str | None = None,
    cookies_from_browser: str | None = None,
    cookies_file: str | None = None,
    proxy_url: str | None = None,
    timeout: float = 30.0,
    runner: RunnerFn | None = None,
) -> list[str]:
    """Expand a playlist URL into individual video URLs via ``yt-dlp --flat-playlist``."""
    from ytdl.updater import resolve_ytdlp_executable

    exe = executable or resolve_ytdlp_executable()
    cmd = [exe, "--flat-playlist", "--dump-single-json", "--no-warnings"]
    if cookies_from_browser:
        cmd.extend(["--cookies-from-browser", cookies_from_browser])
    elif cookies_file:
        cmd.extend(["--cookies", cookies_file])
    if proxy_url and proxy_url.strip():
        cmd.extend(["--proxy", proxy_url.strip()])
    cmd.append(url)
    try:
        completed = (
            runner(cmd)
            if runner is not None
            else subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, check=False)
        )
    except subprocess.TimeoutExpired as exc:
        raise NetworkTimeoutError(f"Playlist expansion timed out for {url}") from exc
    except OSError as exc:
        raise BackendError(f"Failed to execute {exe}: {exc}") from exc

    if completed.returncode != 0:
        raise BackendError(f"Playlist expansion failed: {completed.stderr.strip()}")

    try:
        payload = json.loads(completed.stdout)
    except json.JSONDecodeError as exc:
        raise BackendError(f"Invalid playlist JSON: {exc}") from exc

    entries = payload.get("entries") or []
    urls: list[str] = []
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        raw_title = str(entry.get("title") or "").strip()
        if raw_title in {"[Deleted video]", "[Private video]"}:
            continue
        item_url = entry.get("url") or entry.get("webpage_url")
        if item_url:
            text = str(item_url)
            if text.startswith("http"):
                urls.append(text)
            else:
                urls.append(f"https://www.youtube.com/watch?v={text}")

    slice_start = (start - 1) if start and start > 0 else None
    slice_end = end if end and end > 0 else None
    return urls[slice_start:slice_end]


def _pick_thumbnail(entry: dict[str, object], video_id: str | None) -> str | None:
    thumb = entry.get("thumbnail")
    if isinstance(thumb, str) and thumb.startswith("http"):
        return thumb
    thumbs = entry.get("thumbnails")
    if isinstance(thumbs, list) and thumbs:
        for candidate in reversed(thumbs):
            if isinstance(candidate, dict):
                turl = candidate.get("url")
                if isinstance(turl, str) and turl.startswith("http"):
                    return turl
    if video_id:
        return f"https://i.ytimg.com/vi/{video_id}/mqdefault.jpg"
    return None


def expand_playlist_details(
    url: str,
    *,
    executable: str | None = None,
    cookies_from_browser: str | None = None,
    cookies_file: str | None = None,
    proxy_url: str | None = None,
    timeout: float = 30.0,
    runner: RunnerFn | None = None,
) -> dict[str, object]:
    """Expand a playlist URL returning title, cover thumbnail, and per-item metadata."""
    from ytdl.updater import resolve_ytdlp_executable

    exe = executable or resolve_ytdlp_executable()
    cmd = [exe, "--flat-playlist", "--dump-single-json", "--no-warnings"]
    if cookies_from_browser:
        cmd.extend(["--cookies-from-browser", cookies_from_browser])
    elif cookies_file:
        cmd.extend(["--cookies", cookies_file])
    if proxy_url and proxy_url.strip():
        cmd.extend(["--proxy", proxy_url.strip()])
    cmd.append(url)
    try:
        completed = (
            runner(cmd)
            if runner is not None
            else subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, check=False)
        )
    except subprocess.TimeoutExpired as exc:
        raise NetworkTimeoutError(f"Playlist expansion timed out for {url}") from exc
    except OSError as exc:
        raise BackendError(f"Failed to execute {exe}: {exc}") from exc

    if completed.returncode != 0:
        raise BackendError(f"Playlist expansion failed: {completed.stderr.strip()}")

    try:
        payload = json.loads(completed.stdout)
    except json.JSONDecodeError as exc:
        raise BackendError(f"Invalid playlist JSON: {exc}") from exc

    entries = payload.get("entries") or []
    items: list[dict[str, object]] = []
    urls: list[str] = []
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        raw_title = str(entry.get("title") or "").strip()
        if raw_title in {"[Deleted video]", "[Private video]"}:
            continue
        raw_id = str(entry.get("id") or "").strip() or None
        raw_url = entry.get("url") or entry.get("webpage_url")
        if not raw_url:
            continue
        text = str(raw_url)
        item_url = text if text.startswith("http") else f"https://www.youtube.com/watch?v={text}"
        video_id = raw_id or (text if not text.startswith("http") else None)
        thumb = _pick_thumbnail(entry, video_id)
        dur_raw = entry.get("duration")
        duration = int(dur_raw) if isinstance(dur_raw, (int, float)) else None
        urls.append(item_url)
        items.append({
            "url": item_url,
            "video_id": video_id or "",
            "title": raw_title or item_url,
            "duration_seconds": duration,
            "thumbnail_url": thumb,
        })

    pl_thumb = _pick_thumbnail(payload, None) or (items[0]["thumbnail_url"] if items else None)
    return {
        "title": str(payload.get("title") or ""),
        "thumbnail_url": pl_thumb,
        "urls": urls,
        "items": items,
        "count": len(items),
    }


def expand_urls(
    urls: Sequence[str],
    *,
    start: int | None = None,
    end: int | None = None,
    executable: str | None = None,
    cookies_from_browser: str | None = None,
    cookies_file: str | None = None,
    proxy_url: str | None = None,
    runner: RunnerFn | None = None,
) -> list[str]:
    """Expand a mixed list of single-video and playlist URLs."""
    expanded: list[str] = []
    for url in urls:
        if is_playlist_url(url):
            expanded.extend(
                expand_playlist_url(
                    url,
                    start=start,
                    end=end,
                    executable=executable,
                    cookies_from_browser=cookies_from_browser,
                    cookies_file=cookies_file,
                    proxy_url=proxy_url,
                    runner=runner,
                )
            )
        else:
            expanded.append(url)
    return expanded


def run_batch(
    urls: Sequence[str],
    handler: Callable[[str], BatchItemResult],
) -> list[BatchItemResult]:
    """Execute ``handler`` for each URL, isolating failures per item."""
    results: list[BatchItemResult] = []
    for url in urls:
        try:
            results.append(handler(url))
        except Exception as exc:
            results.append(BatchItemResult(url=url, ok=False, error=str(exc)))
    return results
