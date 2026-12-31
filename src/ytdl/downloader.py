"""Resumable HTTP Range downloader with sidecar state and expired URL refresh."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import threading
import time
from typing import TYPE_CHECKING, Literal

import httpx

from ytdl.errors import ExpiredUrlError, NetworkTimeoutError
from ytdl.models import ResolvedStream, StreamRef

if TYPE_CHECKING:
    from ytdl.segmented import BandwidthLimiter

DownloadStatus = Literal["in_progress", "paused", "completed", "failed"]
ProgressCallback = Callable[[int, int | None], None]
UrlRefreshFn = Callable[[StreamRef], ResolvedStream]

DEFAULT_CHUNK_SIZE = 64 * 1024
DEFAULT_RANGE_REQUEST_BYTES = 4 * 1024 * 1024  # 4 MiB bounded Range slices avoid YouTube single-GET throttling
_RETRYABLE_STATUS_CODES = {429, 502, 503, 504}
_MAX_RETRY_DELAY_SECONDS = 30.0
_CONTENT_RANGE_RE = re.compile(r"^bytes\s+(\d+)-(\d+|\*)/(\d+|\*)$", re.IGNORECASE)


def part_path_for(target_path: Path) -> Path:
    return Path(f"{target_path}.part")


def state_path_for(target_path: Path) -> Path:
    return Path(f"{target_path}.ytdl.json")


def _parse_content_range_total(header_value: str | None) -> int | None:
    if not header_value:
        return None
    match = _CONTENT_RANGE_RE.match(header_value.strip())
    if not match:
        return None
    total = match.group(3)
    return int(total) if total.isdigit() else None


def _parse_content_length(header_value: str | None) -> int | None:
    if header_value and header_value.strip().isdigit():
        return int(header_value.strip())
    return None


def _retry_delay(attempt: int, retry_after: str | None = None, *, base: float = 1.0) -> float:
    if retry_after:
        try:
            parsed = float(retry_after.strip())
            if parsed >= 0:
                return min(parsed, _MAX_RETRY_DELAY_SECONDS)
        except ValueError:
            pass
    return min(base * (2.0 ** max(0, attempt - 1)), _MAX_RETRY_DELAY_SECONDS)


@dataclass
class DownloadState:
    """Persistent sidecar state tracking an in-progress or paused download."""

    target_path: Path
    part_path: Path
    stream_ref: StreamRef
    current_url: str
    total_size: int | None = None
    downloaded_bytes: int = 0
    etag: str | None = None
    status: DownloadStatus = "in_progress"
    headers: dict[str, str] | None = None

    def to_dict(self) -> dict[str, object]:
        return {
            "target_path": str(self.target_path),
            "part_path": str(self.part_path),
            "stream_ref": self.stream_ref.to_dict(),
            "current_url": self.current_url,
            "total_size": self.total_size,
            "downloaded_bytes": self.downloaded_bytes,
            "etag": self.etag,
            "status": self.status,
            "headers": self.headers or {},
        }

    def save(self, path: Path | None = None) -> Path:
        out_path = state_path_for(self.target_path) if path is None else path
        out_path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = Path(f"{out_path}.{os.getpid()}.{threading.get_ident()}.tmp")
        tmp_path.write_text(json.dumps(self.to_dict(), indent=2), encoding="utf-8")
        os.replace(tmp_path, out_path)
        return out_path

    @classmethod
    def load(cls, path: Path) -> DownloadState:
        raw = json.loads(path.read_text(encoding="utf-8"))
        return cls(
            target_path=Path(raw["target_path"]),
            part_path=Path(raw["part_path"]),
            stream_ref=StreamRef.from_dict(raw["stream_ref"]),
            current_url=str(raw["current_url"]),
            total_size=int(raw["total_size"]) if raw.get("total_size") is not None else None,
            downloaded_bytes=int(raw.get("downloaded_bytes", 0)),
            etag=str(raw["etag"]) if raw.get("etag") is not None else None,
            status=str(raw.get("status", "paused")),  # type: ignore[arg-type]
            headers=dict(raw.get("headers") or {}),
        )


@dataclass(frozen=True)
class DownloadResult:
    """Summary returned after a download finishes or pauses."""

    target_path: Path
    bytes_downloaded: int
    total_size: int | None
    resumed_from: int
    refreshed_url: bool
    restarted_from_zero: bool
    status: DownloadStatus


def list_incomplete_states(directory: Path) -> list[tuple[Path, DownloadState]]:
    """Discover all incomplete ``.ytdl.json`` sidecar files under ``directory``."""
    if not directory.exists():
        return []
    found: list[tuple[Path, DownloadState]] = []
    candidates = sorted(
        {
            *directory.glob("*.ytdl.json"),
            *directory.glob("*/*.ytdl.json"),
        }
    )
    for candidate in candidates:
        try:
            state = DownloadState.load(candidate)
        except (OSError, ValueError, KeyError, json.JSONDecodeError):
            continue
        if state.status != "completed":
            found.append((candidate, state))
    return found


class ResumableDownloader:
    """Downloads a single stream with HTTP Range resume and expired URL refresh."""

    def __init__(
        self,
        *,
        chunk_size: int = DEFAULT_CHUNK_SIZE,
        range_request_bytes: int | None = DEFAULT_RANGE_REQUEST_BYTES,
        timeout: float = 30.0,
        max_url_refreshes: int = 2,
        max_retries: int = 3,
        proxy_url: str | None = None,
        limiter: BandwidthLimiter | None = None,
        client: httpx.Client | None = None,
        sleep_fn: Callable[[float], None] = time.sleep,
    ) -> None:
        self.chunk_size = chunk_size
        self.range_request_bytes = range_request_bytes
        self.timeout = timeout
        self.max_url_refreshes = max_url_refreshes
        self.max_retries = max(0, max_retries)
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

    def download(
        self,
        *,
        url: str,
        target_path: Path,
        stream_ref: StreamRef,
        headers: dict[str, str] | None = None,
        refresh_fn: UrlRefreshFn | None = None,
        progress_cb: ProgressCallback | None = None,
        should_stop: Callable[[], bool] | None = None,
    ) -> DownloadResult:
        """Download ``url`` into ``target_path``, resuming from existing ``.part`` state."""
        target_path = Path(target_path)
        target_path.parent.mkdir(parents=True, exist_ok=True)
        part_path = part_path_for(target_path)
        state_path = state_path_for(target_path)

        state = self._load_or_init_state(
            target_path=target_path,
            part_path=part_path,
            state_path=state_path,
            url=url,
            stream_ref=stream_ref,
            headers=headers or {},
        )
        resumed_from = state.downloaded_bytes
        refreshed_url = False
        restarted_from_zero = False
        refreshes_used = 0
        retries_used = 0

        client, owns_client = self._make_client()

        def _paused_result(written_bytes: int, total_sz: int | None) -> DownloadResult:
            state.downloaded_bytes = written_bytes
            state.status = "paused"
            state.save(state_path)
            return DownloadResult(
                target_path=target_path,
                bytes_downloaded=written_bytes,
                total_size=total_sz,
                resumed_from=resumed_from,
                refreshed_url=refreshed_url,
                restarted_from_zero=restarted_from_zero,
                status="paused",
            )

        try:
            while True:
                offset = part_path.stat().st_size if part_path.exists() else 0
                req_headers = dict(state.headers or {})
                state.downloaded_bytes = offset
                if self.range_request_bytes and self.range_request_bytes > 0:
                    end_byte = offset + self.range_request_bytes - 1
                    if state.total_size is not None and state.total_size > 0:
                        end_byte = min(end_byte, state.total_size - 1)
                    if end_byte >= offset:
                        req_headers["Range"] = f"bytes={offset}-{end_byte}"
                    elif offset > 0:
                        req_headers["Range"] = f"bytes={offset}-"
                elif offset > 0:
                    req_headers["Range"] = f"bytes={offset}-"

                try:
                    with client.stream("GET", state.current_url, headers=req_headers) as response:
                        if response.status_code in (403, 410):
                            if refresh_fn is not None and refreshes_used < self.max_url_refreshes:
                                refreshed = refresh_fn(stream_ref)
                                state.current_url = refreshed.url
                                state.headers = dict(refreshed.headers)
                                refreshes_used += 1
                                refreshed_url = True
                                state.save(state_path)
                                continue
                            state.status = "failed"
                            state.save(state_path)
                            raise ExpiredUrlError(
                                f"Stream URL expired (HTTP {response.status_code}) for {target_path.name}",
                                backend=stream_ref.backend_name,
                            )

                        if response.status_code in _RETRYABLE_STATUS_CODES:
                            if retries_used < self.max_retries:
                                retries_used += 1
                                state.status = "paused"
                                state.save(state_path)
                                if should_stop is not None and should_stop():
                                    return _paused_result(offset, state.total_size)
                                self._sleep(
                                    _retry_delay(retries_used, response.headers.get("Retry-After"))
                                )
                                continue
                            state.status = "failed"
                            state.save(state_path)
                            response.raise_for_status()

                        if response.status_code == 416:
                            total = _parse_content_range_total(response.headers.get("Content-Range"))
                            if total is not None and offset == total:
                                return self._finalize(
                                    state=state,
                                    state_path=state_path,
                                    total_size=total,
                                    resumed_from=resumed_from,
                                    refreshed_url=refreshed_url,
                                    restarted_from_zero=restarted_from_zero,
                                )
                            if offset > 0:
                                part_path.unlink(missing_ok=True)
                                state.downloaded_bytes = 0
                                state.etag = None
                                restarted_from_zero = True
                                state.save(state_path)
                                continue
                            response.raise_for_status()

                        response.raise_for_status()

                        remote_etag = response.headers.get("ETag")
                        if response.status_code == 206:
                            remote_total = _parse_content_range_total(
                                response.headers.get("Content-Range")
                            )
                            if offset > 0:
                                etag_mismatch = (
                                    state.etag is not None
                                    and remote_etag is not None
                                    and state.etag != remote_etag
                                )
                                size_mismatch = (
                                    state.total_size is not None
                                    and remote_total is not None
                                    and state.total_size != remote_total
                                )
                                if etag_mismatch or size_mismatch:
                                    part_path.unlink(missing_ok=True)
                                    state.downloaded_bytes = 0
                                    state.total_size = None
                                    state.etag = None
                                    restarted_from_zero = True
                                    state.save(state_path)
                                    continue
                                mode = "ab"
                            else:
                                mode = "wb"
                            total_size = remote_total or state.total_size
                        else:
                            # Server sent 200 OK (either fresh download or ignored Range header).
                            if offset > 0:
                                restarted_from_zero = True
                            mode = "wb"
                            offset = 0
                            total_size = _parse_content_length(response.headers.get("Content-Length"))

                        state.total_size = total_size
                        state.etag = remote_etag or state.etag
                        state.status = "in_progress"
                        state.downloaded_bytes = offset
                        state.save(state_path)

                        written = offset
                        slice_bytes = 0
                        try:
                            with part_path.open(mode) as handle:
                                for chunk in response.iter_bytes(chunk_size=self.chunk_size):
                                    if not chunk:
                                        continue
                                    if self.limiter is not None:
                                        self.limiter.consume(len(chunk))
                                    handle.write(chunk)
                                    written += len(chunk)
                                    slice_bytes += len(chunk)
                                    retries_used = 0
                                    state.downloaded_bytes = written
                                    if progress_cb is not None:
                                        progress_cb(written, total_size)
                                    if should_stop is not None and should_stop():
                                        handle.flush()
                                        return _paused_result(written, total_size)
                                handle.flush()
                        except KeyboardInterrupt:
                            return _paused_result(written, total_size)

                        # If the server honored a bounded Range slice and bytes remain,
                        # continue with the next bounded slice to avoid single-GET throttling.
                        if (
                            response.status_code == 206
                            and total_size is not None
                            and written < total_size
                        ):
                            if slice_bytes == 0:
                                if retries_used < self.max_retries:
                                    retries_used += 1
                                    state.downloaded_bytes = written
                                    state.status = "paused"
                                    state.save(state_path)
                                    self._sleep(_retry_delay(retries_used))
                                    continue
                                state.downloaded_bytes = written
                                state.status = "paused"
                                state.save(state_path)
                                raise httpx.RemoteProtocolError(
                                    f"Server returned empty 206 slice at byte {written} for {target_path.name}"
                                )
                            state.downloaded_bytes = written
                            state.save(state_path)
                            continue

                        return self._finalize(
                            state=state,
                            state_path=state_path,
                            total_size=total_size or written,
                            resumed_from=resumed_from,
                            refreshed_url=refreshed_url,
                            restarted_from_zero=restarted_from_zero,
                        )
                except httpx.HTTPStatusError:
                    state.status = "failed"
                    state.save(state_path)
                    raise
                except (httpx.TimeoutException, httpx.TransportError) as exc:
                    written_now = part_path.stat().st_size if part_path.exists() else state.downloaded_bytes
                    state.downloaded_bytes = written_now
                    state.status = "paused"
                    state.save(state_path)
                    if should_stop is not None and should_stop():
                        return _paused_result(written_now, state.total_size)
                    if retries_used < self.max_retries:
                        retries_used += 1
                        self._sleep(_retry_delay(retries_used))
                        continue
                    if isinstance(exc, httpx.TimeoutException):
                        raise NetworkTimeoutError(
                            f"Download timed out for {target_path.name}: {exc}",
                            backend=stream_ref.backend_name,
                        ) from exc
                    raise
        finally:
            if owns_client:
                client.close()

    def _load_or_init_state(
        self,
        *,
        target_path: Path,
        part_path: Path,
        state_path: Path,
        url: str,
        stream_ref: StreamRef,
        headers: dict[str, str],
    ) -> DownloadState:
        if state_path.exists() and part_path.exists():
            existing = DownloadState.load(state_path)
            if (
                existing.stream_ref.source_url == stream_ref.source_url
                and existing.stream_ref.format_id == stream_ref.format_id
            ):
                existing.downloaded_bytes = part_path.stat().st_size
                # Prefer the newly provided URL/headers when caller refreshed them.
                if url:
                    existing.current_url = url
                if headers:
                    existing.headers = dict(headers)
                return existing
        return DownloadState(
            target_path=target_path,
            part_path=part_path,
            stream_ref=stream_ref,
            current_url=url,
            total_size=stream_ref.filesize,
            downloaded_bytes=0,
            etag=None,
            status="in_progress",
            headers=dict(headers),
        )

    @staticmethod
    def _finalize(
        *,
        state: DownloadState,
        state_path: Path,
        total_size: int | None,
        resumed_from: int,
        refreshed_url: bool,
        restarted_from_zero: bool,
    ) -> DownloadResult:
        final_bytes = state.part_path.stat().st_size
        os.replace(state.part_path, state.target_path)
        state.status = "completed"
        state.downloaded_bytes = final_bytes
        state.total_size = total_size
        state_path.unlink(missing_ok=True)
        return DownloadResult(
            target_path=state.target_path,
            bytes_downloaded=final_bytes,
            total_size=total_size,
            resumed_from=resumed_from,
            refreshed_url=refreshed_url,
            restarted_from_zero=restarted_from_zero,
            status="completed",
        )


def resume_from_state(
    state_path: Path,
    *,
    downloader: ResumableDownloader | None = None,
    refresh_fn: UrlRefreshFn | None = None,
    progress_cb: ProgressCallback | None = None,
) -> DownloadResult:
    """Resume an incomplete download directly from its ``.ytdl.json`` sidecar file."""
    state = DownloadState.load(state_path)
    engine = ResumableDownloader() if downloader is None else downloader
    return engine.download(
        url=state.current_url,
        target_path=state.target_path,
        stream_ref=state.stream_ref,
        headers=state.headers,
        refresh_fn=refresh_fn,
        progress_cb=progress_cb,
    )
