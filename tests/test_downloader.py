"""Integration tests for ResumableDownloader using a local Range HTTP server."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import threading

import httpx
import pytest

from ytdl.downloader import (
    DownloadState,
    ResumableDownloader,
    list_incomplete_states,
    part_path_for,
    resume_from_state,
    state_path_for,
)
from ytdl.errors import NetworkTimeoutError
from ytdl.models import ResolvedStream, StreamRef
from ytdl.segmented import BandwidthLimiter


@contextmanager
def _range_server(routes: dict[str, dict[str, object]]) -> Iterator[tuple[str, list[str | None]]]:
    seen_ranges: list[str | None] = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802
            route = routes.get(self.path)
            if route is None:
                self.send_response(404)
                self.end_headers()
                return
            status_override = route.get("status")
            if status_override == 403:
                self.send_response(403)
                self.end_headers()
                return

            payload: bytes = route["body"]  # type: ignore[assignment]
            etag: str = str(route.get("etag", '"v1"'))
            ignore_range = bool(route.get("ignore_range", False))
            range_header = self.headers.get("Range")
            seen_ranges.append(range_header)

            if range_header and not ignore_range and range_header.startswith("bytes="):
                bounds = range_header[6:].split("-", 1)
                start = int(bounds[0])
                end = (
                    min(int(bounds[1]), len(payload) - 1)
                    if len(bounds) > 1 and bounds[1].strip().isdigit()
                    else len(payload) - 1
                )
                if start >= len(payload):
                    self.send_response(416)
                    self.send_header("Content-Range", f"bytes */{len(payload)}")
                    self.end_headers()
                    return
                chunk = payload[start : end + 1]
                self.send_response(206)
                self.send_header("Accept-Ranges", "bytes")
                self.send_header("Content-Range", f"bytes {start}-{end}/{len(payload)}")
                self.send_header("Content-Length", str(len(chunk)))
                self.send_header("ETag", etag)
                self.end_headers()
                self.wfile.write(chunk)
                return

            self.send_response(200)
            self.send_header("Content-Length", str(len(payload)))
            self.send_header("ETag", etag)
            self.end_headers()
            self.wfile.write(payload)

        def log_message(self, format: str, *args: object) -> None:  # noqa: A002
            return

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    host, port = server.server_address
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://{host}:{port}", seen_ranges
    finally:
        server.shutdown()
        server.server_close()


def _make_ref(size: int) -> StreamRef:
    return StreamRef(
        source_url="https://youtube.com/watch?v=test",
        format_id="137",
        backend_name="yt-dlp",
        ext="bin",
        kind="video",
        filesize=size,
    )


def test_fresh_download_atomic_completion(tmp_path: Path) -> None:
    payload = b"0123456789abcdef" * 2048
    with _range_server({"/file": {"body": payload}}) as (base, _):
        target = tmp_path / "video.bin"
        result = ResumableDownloader(chunk_size=4096).download(
            url=f"{base}/file",
            target_path=target,
            stream_ref=_make_ref(len(payload)),
        )

    assert result.status == "completed"
    assert result.resumed_from == 0
    assert target.read_bytes() == payload
    assert not part_path_for(target).exists()
    assert not state_path_for(target).exists()


def test_pause_and_resume_from_exact_offset(tmp_path: Path) -> None:
    payload = b"ABCDEFGHIJ" * 5000
    with _range_server({"/file": {"body": payload}}) as (base, seen_ranges):
        target = tmp_path / "video.bin"
        downloader = ResumableDownloader(chunk_size=8192)
        calls = 0

        def stop_after_two_chunks() -> bool:
            nonlocal calls
            calls += 1
            return calls >= 2

        paused = downloader.download(
            url=f"{base}/file",
            target_path=target,
            stream_ref=_make_ref(len(payload)),
            should_stop=stop_after_two_chunks,
        )
        assert paused.status == "paused"
        assert paused.bytes_downloaded == 16384
        assert state_path_for(target).exists()

        incomplete = list_incomplete_states(tmp_path)
        assert len(incomplete) == 1

        resumed = resume_from_state(incomplete[0][0], downloader=downloader)
        assert resumed.status == "completed"
        assert resumed.resumed_from == 16384
        assert seen_ranges[-1] is not None and seen_ranges[-1].startswith("bytes=16384-")
        assert target.read_bytes() == payload


def test_list_incomplete_states_discovers_per_video_subfolders(tmp_path: Path) -> None:
    sub = tmp_path / "My Video [abc123]"
    sub.mkdir()
    target = sub / "My Video [abc123].video.mp4"
    from ytdl.downloader import DownloadState

    state = DownloadState(
        stream_ref=_make_ref(1024),
        target_path=target,
        part_path=part_path_for(target),
        current_url="https://example.com/video.mp4",
        total_size=1024,
        downloaded_bytes=256,
        status="paused",
    )
    state.save(state_path_for(target))

    found = list_incomplete_states(tmp_path)
    assert len(found) == 1
    assert found[0][0] == state_path_for(target)


def test_expired_url_403_refreshes_and_resumes(tmp_path: Path) -> None:
    payload = b"Z" * 30000
    routes = {
        "/expired": {"status": 403},
        "/fresh": {"body": payload, "etag": '"v1"'},
    }
    with _range_server(routes) as (base, seen_ranges):
        target = tmp_path / "video.bin"
        ref = _make_ref(len(payload))
        part_path_for(target).write_bytes(payload[:10000])
        from ytdl.downloader import DownloadState

        DownloadState(
            target_path=target,
            part_path=part_path_for(target),
            stream_ref=ref,
            current_url=f"{base}/expired",
            total_size=len(payload),
            downloaded_bytes=10000,
            etag='"v1"',
            status="paused",
        ).save()

        def refresh(_: StreamRef) -> ResolvedStream:
            return ResolvedStream(
                url=f"{base}/fresh",
                backend_name="yt-dlp",
                format_id="137",
                ext="bin",
                filesize=len(payload),
            )

        result = ResumableDownloader(chunk_size=4096).download(
            url=f"{base}/expired",
            target_path=target,
            stream_ref=ref,
            refresh_fn=refresh,
        )

    assert result.status == "completed"
    assert result.refreshed_url is True
    assert result.restarted_from_zero is False
    assert seen_ranges[-1] is not None and seen_ranges[-1].startswith("bytes=10000-")
    assert target.read_bytes() == payload


def test_remote_etag_mismatch_restarts_safely(tmp_path: Path) -> None:
    payload = b"NEW-DATA" * 3000
    with _range_server({"/file": {"body": payload, "etag": '"v2"'}}) as (base, _):
        target = tmp_path / "video.bin"
        ref = _make_ref(len(payload))
        part_path_for(target).write_bytes(b"OLD-STALE" * 500)
        from ytdl.downloader import DownloadState

        DownloadState(
            target_path=target,
            part_path=part_path_for(target),
            stream_ref=ref,
            current_url=f"{base}/file",
            total_size=len(payload),
            downloaded_bytes=4500,
            etag='"v1"',
            status="paused",
        ).save()

        result = ResumableDownloader(chunk_size=4096).download(
            url=f"{base}/file",
            target_path=target,
            stream_ref=ref,
        )

    assert result.status == "completed"
    assert result.restarted_from_zero is True
    assert target.read_bytes() == payload


def test_chunked_range_requests_loop_and_reassemble(tmp_path: Path) -> None:
    payload = bytes(range(256)) * 100  # 25,600 bytes
    with _range_server({"/file": {"body": payload}}) as (base, seen_ranges):
        target = tmp_path / "chunked.bin"
        result = ResumableDownloader(
            chunk_size=4096, range_request_bytes=10000
        ).download(
            url=f"{base}/file",
            target_path=target,
            stream_ref=_make_ref(len(payload)),
        )

    assert result.status == "completed"
    assert target.read_bytes() == payload
    assert seen_ranges == [
        "bytes=0-9999",
        "bytes=10000-19999",
        "bytes=20000-25599",
    ]


def test_server_ignoring_range_header_does_not_corrupt_file(tmp_path: Path) -> None:
    payload = b"12345678" * 3000
    with _range_server({"/file": {"body": payload, "ignore_range": True}}) as (base, _):
        target = tmp_path / "video.bin"
        ref = _make_ref(len(payload))
        part_path_for(target).write_bytes(payload[:8000])
        from ytdl.downloader import DownloadState

        DownloadState(
            target_path=target,
            part_path=part_path_for(target),
            stream_ref=ref,
            current_url=f"{base}/file",
            total_size=len(payload),
            downloaded_bytes=8000,
            etag='"v1"',
            status="paused",
        ).save()

        result = ResumableDownloader(chunk_size=4096).download(
            url=f"{base}/file",
            target_path=target,
            stream_ref=ref,
        )

    assert result.status == "completed"
    assert result.restarted_from_zero is True
    assert target.read_bytes() == payload


def test_retries_transient_429_and_503_with_retry_after_and_resumes(tmp_path: Path) -> None:
    payload = b"RESILIENT-PAYLOAD" * 200
    calls = 0
    seen_ranges: list[str | None] = []
    sleeps: list[float] = []

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        rng = request.headers.get("Range")
        seen_ranges.append(rng)
        if calls == 1:
            return httpx.Response(429, headers={"Retry-After": "3"})
        if calls == 2:
            return httpx.Response(503)
        return httpx.Response(
            206,
            headers={
                "Content-Range": f"bytes 0-{len(payload) - 1}/{len(payload)}",
                "Content-Length": str(len(payload)),
            },
            content=payload,
        )

    target = tmp_path / "retry.bin"
    downloader = ResumableDownloader(
        chunk_size=1024,
        max_retries=3,
        sleep_fn=sleeps.append,
        client=httpx.Client(transport=httpx.MockTransport(handler)),
    )
    result = downloader.download(
        url="https://cdn.example/retry.bin",
        target_path=target,
        stream_ref=_make_ref(len(payload)),
    )

    assert result.status == "completed"
    assert target.read_bytes() == payload
    assert calls == 3
    assert sleeps == [3.0, 2.0]


def test_retries_mid_stream_transport_error_from_part_offset(tmp_path: Path) -> None:
    payload = b"0123456789" * 400  # 4000 bytes
    split_at = 2048
    attempt = 0
    seen_ranges: list[str | None] = []
    sleeps: list[float] = []

    class _DroppingStream(httpx.SyncByteStream):
        def __iter__(self):
            yield payload[:split_at]
            raise httpx.RemoteProtocolError("connection reset mid-stream")

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal attempt
        attempt += 1
        rng = request.headers.get("Range")
        seen_ranges.append(rng)
        if attempt == 1:
            return httpx.Response(
                206,
                headers={"Content-Range": f"bytes 0-{len(payload) - 1}/{len(payload)}"},
                stream=_DroppingStream(),
            )
        assert rng is not None and rng.startswith(f"bytes={split_at}-")
        rest = payload[split_at:]
        return httpx.Response(
            206,
            headers={
                "Content-Range": f"bytes {split_at}-{len(payload) - 1}/{len(payload)}",
                "Content-Length": str(len(rest)),
            },
            content=rest,
        )

    target = tmp_path / "drop.bin"
    downloader = ResumableDownloader(
        chunk_size=1024,
        max_retries=2,
        sleep_fn=sleeps.append,
        client=httpx.Client(transport=httpx.MockTransport(handler)),
    )
    result = downloader.download(
        url="https://cdn.example/drop.bin",
        target_path=target,
        stream_ref=_make_ref(len(payload)),
    )

    assert result.status == "completed"
    assert target.read_bytes() == payload
    assert attempt == 2
    assert sleeps == [1.0]


def test_empty_206_slice_does_not_infinite_loop(tmp_path: Path) -> None:
    sleeps: list[float] = []

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            206,
            headers={"Content-Range": "bytes 0-999/1000"},
            content=b"",
        )

    target = tmp_path / "empty206.bin"
    downloader = ResumableDownloader(
        max_retries=1,
        sleep_fn=sleeps.append,
        client=httpx.Client(transport=httpx.MockTransport(handler)),
    )
    with pytest.raises(httpx.RemoteProtocolError, match="empty 206 slice"):
        downloader.download(
            url="https://cdn.example/empty206.bin",
            target_path=target,
            stream_ref=_make_ref(1000),
        )
    assert len(sleeps) == 1
    assert DownloadState.load(state_path_for(target)).status == "paused"


def test_downloader_bandwidth_limiter_and_stop_before_request(tmp_path: Path) -> None:
    payload = b"A" * 4096
    limit_sleeps: list[float] = []
    limiter = BandwidthLimiter(
        bytes_per_sec=2048.0,
        sleep_fn=limit_sleeps.append,
        clock_fn=lambda: 0.0,
    )
    target = tmp_path / "throttled.bin"
    res = ResumableDownloader(
        chunk_size=2048,
        limiter=limiter,
        client=httpx.Client(
            transport=httpx.MockTransport(
                lambda _: httpx.Response(
                    200, content=payload, headers={"Content-Length": str(len(payload))}
                )
            )
        ),
    ).download(
        url="https://cdn.example/throttled.bin",
        target_path=target,
        stream_ref=_make_ref(len(payload)),
    )
    assert res.status == "completed"
    assert limit_sleeps == [1.0]

    # Pausing during a 429 retry must stop immediately without sleeping or retrying.
    retry_sleeps: list[float] = []
    attempts = 0

    def rate_limited(_: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        return httpx.Response(429, headers={"Retry-After": "10"})

    stopped_target = tmp_path / "paused-on-retry.bin"
    paused = ResumableDownloader(
        max_retries=3,
        sleep_fn=retry_sleeps.append,
        client=httpx.Client(transport=httpx.MockTransport(rate_limited)),
    ).download(
        url="https://cdn.example/paused-on-retry.bin",
        target_path=stopped_target,
        stream_ref=_make_ref(len(payload)),
        should_stop=lambda: True,
    )
    assert paused.status == "paused"
    assert attempts == 1
    assert retry_sleeps == []


def test_socks5_proxy_client_supported_without_import_error() -> None:
    downloader = ResumableDownloader(proxy_url="socks5h://127.0.0.1:10808")
    client, owns = downloader._make_client()
    try:
        assert owns is True
    finally:
        client.close()


def test_timeout_after_exhausted_retries_raises_network_timeout(tmp_path: Path) -> None:
    sleeps: list[float] = []

    def timeout_handler(_: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("read timed out")

    target = tmp_path / "timeout.bin"
    downloader = ResumableDownloader(
        max_retries=1,
        sleep_fn=sleeps.append,
        client=httpx.Client(transport=httpx.MockTransport(timeout_handler)),
    )
    with pytest.raises(NetworkTimeoutError):
        downloader.download(
            url="https://cdn.example/timeout.bin",
            target_path=target,
            stream_ref=_make_ref(512),
        )
    assert len(sleeps) == 1
    assert DownloadState.load(state_path_for(target)).status == "paused"
