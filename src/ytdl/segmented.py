"""Parallel segmented HTTP Range downloader with bandwidth limiting and category routing."""

from __future__ import annotations

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
import os
from pathlib import Path
import threading
import time
from urllib.parse import urlparse

import httpx

CATEGORY_EXTENSIONS: dict[str, set[str]] = {
    "video": {".mp4", ".mkv", ".webm", ".avi", ".mov", ".flv", ".m4v"},
    "audio": {".mp3", ".m4a", ".opus", ".ogg", ".flac", ".wav", ".aac"},
    "subtitles": {".srt", ".vtt", ".ass", ".ssa", ".txt"},
    "archives": {".zip", ".tar", ".gz", ".xz", ".bz2", ".7z", ".rar", ".zst"},
    "documents": {".pdf", ".epub", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx", ".md"},
    "programs": {".appimage", ".deb", ".rpm", ".pkg", ".dmg", ".exe", ".msi", ".iso", ".apk"},
}

ALL_CATEGORIES = ("video", "audio", "subtitles", "archives", "documents", "programs", "other")


def classify_category(filename_or_url: str) -> str:
    """Assign a normalized download category based on filename or URL extension."""
    parsed = urlparse(filename_or_url)
    path_text = parsed.path or filename_or_url
    suffix = Path(path_text).suffix.lower()
    for category, extensions in CATEGORY_EXTENSIONS.items():
        if suffix in extensions:
            return category
    return "other"


class BandwidthLimiter:
    """Thread-safe token-bucket rate limiter shared across concurrent segments."""

    def __init__(
        self,
        bytes_per_sec: float = 0.0,
        *,
        sleep_fn: Callable[[float], None] = time.sleep,
        clock_fn: Callable[[], float] = time.monotonic,
    ) -> None:
        self._rate = max(0.0, float(bytes_per_sec))
        self._sleep = sleep_fn
        self._clock = clock_fn
        self._lock = threading.Lock()
        self._next_free = self._clock()

    @property
    def bytes_per_sec(self) -> float:
        return self._rate

    def set_rate(self, bytes_per_sec: float) -> None:
        with self._lock:
            self._rate = max(0.0, float(bytes_per_sec))
            self._next_free = self._clock()

    def consume(self, num_bytes: int) -> None:
        if num_bytes <= 0:
            return
        wait = 0.0
        with self._lock:
            if self._rate <= 0.0:
                return
            now = self._clock()
            duration = num_bytes / self._rate
            if self._next_free <= now:
                self._next_free = now + duration
            else:
                wait = self._next_free - now
                self._next_free += duration
        if wait > 0:
            self._sleep(wait)


def plan_segments(total_bytes: int, max_connections: int, *, min_segment_bytes: int = 256 * 1024) -> list[tuple[int, int]]:
    """Split ``total_bytes`` into contiguous inclusive ``(start, end)`` byte ranges."""
    if total_bytes <= 0:
        return []
    count = max(1, min(max_connections, max(1, total_bytes // min_segment_bytes)))
    base, rem = divmod(total_bytes, count)
    ranges: list[tuple[int, int]] = []
    offset = 0
    for idx in range(count):
        size = base + (1 if idx < rem else 0)
        ranges.append((offset, offset + size - 1))
        offset += size
    return ranges


@dataclass(frozen=True)
class SegmentedResult:
    """Outcome summary returned by ``SegmentedDownloader.download``."""

    target_path: Path
    total_bytes: int
    segments_used: int
    used_range: bool


class SegmentedDownloader:
    """Downloads an HTTP URL using parallel Range segments with single-stream fallback."""

    def __init__(
        self,
        *,
        max_connections: int = 4,
        chunk_size: int = 64 * 1024,
        min_segment_bytes: int = 256 * 1024,
        timeout: float = 30.0,
        max_retries: int = 3,
        proxy_url: str | None = None,
        limiter: BandwidthLimiter | None = None,
        client: httpx.Client | None = None,
        sleep_fn: Callable[[float], None] = time.sleep,
    ) -> None:
        self.max_connections = max(1, max_connections)
        self.chunk_size = chunk_size
        self.min_segment_bytes = min_segment_bytes
        self.timeout = timeout
        self.max_retries = max_retries
        self.proxy_url = proxy_url.strip() if proxy_url else None
        self.limiter = limiter
        self._external_client = client
        self._sleep = sleep_fn

    def _make_client(self) -> tuple[httpx.Client, bool]:
        if self._external_client is not None:
            return self._external_client, False
        kwargs: dict[str, object] = {"follow_redirects": True, "timeout": self.timeout}
        if self.proxy_url:
            kwargs["proxy"] = self.proxy_url
        return httpx.Client(**kwargs), True  # type: ignore[arg-type]

    def _probe(self, client: httpx.Client, url: str, headers: dict[str, str]) -> tuple[bool, int | None]:
        try:
            head = client.head(url, headers=headers)
            if head.status_code < 400:
                accept = (head.headers.get("Accept-Ranges") or "").lower()
                length = head.headers.get("Content-Length")
                total = int(length) if length and length.isdigit() else None
                return ("bytes" in accept and total is not None and total > 0), total
        except httpx.HTTPError:
            pass
        return False, None

    def _download_segment(
        self,
        client: httpx.Client,
        url: str,
        headers: dict[str, str],
        seg_path: Path,
        start: int,
        end: int,
        on_bytes: Callable[[int], None],
        should_stop: Callable[[], bool] | None,
    ) -> int:
        expected = end - start + 1
        attempt = 0
        while True:
            if should_stop is not None and should_stop():
                raise InterruptedError("Download paused")
            offset = seg_path.stat().st_size if seg_path.exists() else 0
            if offset >= expected:
                return offset
            req_headers = dict(headers)
            req_headers["Range"] = f"bytes={start + offset}-{end}"
            try:
                with client.stream("GET", url, headers=req_headers) as response:
                    if response.status_code in (429, 503):
                        if attempt >= self.max_retries:
                            response.raise_for_status()
                        attempt += 1
                        self._sleep(min(2.0 ** attempt, 30.0))
                        continue
                    response.raise_for_status()
                    mode = "ab" if offset > 0 and response.status_code == 206 else "wb"
                    if mode == "wb":
                        offset = 0
                    with seg_path.open(mode) as fh:
                        for chunk in response.iter_bytes(chunk_size=self.chunk_size):
                            if should_stop is not None and should_stop():
                                raise InterruptedError("Download paused")
                            if not chunk:
                                continue
                            remaining = expected - offset
                            piece = chunk[:remaining]
                            if self.limiter is not None:
                                self.limiter.consume(len(piece))
                            fh.write(piece)
                            offset += len(piece)
                            on_bytes(len(piece))
                            if offset >= expected:
                                return offset
                return offset
            except (httpx.TransportError, httpx.TimeoutException):
                if attempt >= self.max_retries:
                    raise
                attempt += 1
                self._sleep(min(2.0 ** attempt, 30.0))

    def download(
        self,
        *,
        url: str,
        target_path: Path,
        headers: dict[str, str] | None = None,
        progress_cb: Callable[[int, int | None], None] | None = None,
        should_stop: Callable[[], bool] | None = None,
    ) -> SegmentedResult:
        target_path = Path(target_path)
        target_path.parent.mkdir(parents=True, exist_ok=True)
        req_headers = dict(headers or {})
        client, owns = self._make_client()
        progress_lock = threading.Lock()
        total_read = 0

        try:
            supports_range, total_bytes = self._probe(client, url, req_headers)
            if not supports_range or total_bytes is None or self.max_connections == 1:
                tmp_path = Path(f"{target_path}.part")
                with client.stream("GET", url, headers=req_headers) as response:
                    response.raise_for_status()
                    cl = response.headers.get("Content-Length")
                    total = int(cl) if cl and cl.isdigit() else total_bytes
                    with tmp_path.open("wb") as fh:
                        for chunk in response.iter_bytes(chunk_size=self.chunk_size):
                            if should_stop is not None and should_stop():
                                raise InterruptedError("Download paused")
                            if not chunk:
                                continue
                            if self.limiter is not None:
                                self.limiter.consume(len(chunk))
                            fh.write(chunk)
                            total_read += len(chunk)
                            if progress_cb is not None:
                                progress_cb(total_read, total)
                os.replace(tmp_path, target_path)
                return SegmentedResult(
                    target_path=target_path,
                    total_bytes=total_read,
                    segments_used=1,
                    used_range=False,
                )

            ranges = plan_segments(
                total_bytes, self.max_connections, min_segment_bytes=self.min_segment_bytes
            )
            seg_paths = [Path(f"{target_path}.seg{idx}") for idx in range(len(ranges))]

            def _add_progress(delta: int) -> None:
                nonlocal total_read
                with progress_lock:
                    total_read += delta
                    if progress_cb is not None:
                        progress_cb(total_read, total_bytes)

            with ThreadPoolExecutor(max_workers=len(ranges)) as pool:
                futures = [
                    pool.submit(
                        self._download_segment,
                        client,
                        url,
                        req_headers,
                        seg_paths[idx],
                        start,
                        end,
                        _add_progress,
                        should_stop,
                    )
                    for idx, (start, end) in enumerate(ranges)
                ]
                for future in as_completed(futures):
                    future.result()

            part_path = Path(f"{target_path}.part")
            with part_path.open("wb") as out_fh:
                for seg_path in seg_paths:
                    with seg_path.open("rb") as in_fh:
                        while True:
                            buf = in_fh.read(256 * 1024)
                            if not buf:
                                break
                            out_fh.write(buf)
            os.replace(part_path, target_path)
            for seg_path in seg_paths:
                seg_path.unlink(missing_ok=True)
            return SegmentedResult(
                target_path=target_path,
                total_bytes=total_bytes,
                segments_used=len(ranges),
                used_range=True,
            )
        finally:
            if owns:
                client.close()
