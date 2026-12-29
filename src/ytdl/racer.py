"""Concurrent backend speed racing and automatic mid-download failover."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from pathlib import Path
import time

import httpx
from rich.console import Console
from rich.table import Table

from ytdl.backends.base import BackendProvider
from ytdl.downloader import DownloadResult, ProgressCallback, ResumableDownloader
from ytdl.errors import BackendError
from ytdl.models import ProbeResult, ResolvedStream, StreamRef

DEFAULT_PROBE_BYTES = 256 * 1024
FallbackCallback = Callable[[str, str, Exception], None]


@dataclass(frozen=True)
class RaceReport:
    """Ranked outcome of racing one or more extraction backends."""

    results: tuple[ProbeResult, ...]
    winner: ProbeResult | None

    @property
    def available_results(self) -> list[ProbeResult]:
        return [r for r in self.results if r.available]


def rank_probe_results(results: Sequence[ProbeResult]) -> list[ProbeResult]:
    """Rank probes: available > resumable (Range) > highest speed > lowest TTFB."""

    def sort_key(item: ProbeResult) -> tuple[bool, bool, float, float]:
        return (
            not item.available,
            not item.supports_range,
            -(item.bytes_per_sec or 0.0),
            item.ttfb_ms if item.ttfb_ms is not None else float("inf"),
        )

    return sorted(results, key=sort_key)


def probe_range_speed(
    url: str,
    *,
    headers: dict[str, str] | None = None,
    probe_bytes: int = DEFAULT_PROBE_BYTES,
    timeout: float = 5.0,
    client: httpx.Client | None = None,
) -> tuple[bool, float, float]:
    """Measure TTFB (ms), throughput (bytes/s), and Range support using a bounded slice."""
    end_byte = max(0, probe_bytes - 1)
    req_headers = dict(headers or {})
    req_headers["Range"] = f"bytes=0-{end_byte}"

    owns_client = client is None
    http_client = (
        httpx.Client(follow_redirects=True, timeout=timeout) if owns_client else client
    )
    assert http_client is not None
    started = time.monotonic()
    first_byte_at: float | None = None
    total_read = 0
    supports_range = False
    try:
        with http_client.stream("GET", url, headers=req_headers) as response:
            response.raise_for_status()
            supports_range = response.status_code == 206 or (
                "bytes" in (response.headers.get("Accept-Ranges") or "").lower()
            )
            for chunk in response.iter_bytes(chunk_size=16 * 1024):
                if not chunk:
                    continue
                if first_byte_at is None:
                    first_byte_at = time.monotonic()
                remaining = probe_bytes - total_read
                if remaining <= 0:
                    break
                total_read += min(len(chunk), remaining)
                if total_read >= probe_bytes:
                    break
    finally:
        if owns_client:
            http_client.close()

    finished = time.monotonic()
    ttfb_ms = ((first_byte_at or finished) - started) * 1000.0
    transfer_elapsed = max(finished - started, 1e-6)
    bytes_per_sec = total_read / transfer_elapsed
    return supports_range, ttfb_ms, bytes_per_sec


def _probe_single_backend(
    backend: BackendProvider,
    url: str,
    *,
    stream_ref: StreamRef | None,
    measure_throughput: bool,
    probe_bytes: int,
    timeout: float,
) -> ProbeResult:
    base_result = backend.probe(url, stream_ref=stream_ref)
    if not base_result.available or not measure_throughput or base_result.resolved_stream is None:
        return base_result
    try:
        supports_range, ttfb_ms, speed = probe_range_speed(
            base_result.resolved_stream.url,
            headers=base_result.resolved_stream.headers,
            probe_bytes=probe_bytes,
            timeout=timeout,
        )
        return ProbeResult(
            backend_name=base_result.backend_name,
            available=True,
            supports_range=supports_range,
            ttfb_ms=ttfb_ms,
            bytes_per_sec=speed,
            resolved_stream=base_result.resolved_stream,
        )
    except (httpx.HTTPError, OSError) as exc:
        return ProbeResult(
            backend_name=base_result.backend_name,
            available=False,
            ttfb_ms=base_result.ttfb_ms,
            error=f"Range speed probe failed: {exc}",
        )


def race_backends(
    backends: Sequence[BackendProvider],
    url: str,
    *,
    stream_ref: StreamRef | None = None,
    timeout: float = 6.0,
    probe_bytes: int = DEFAULT_PROBE_BYTES,
    measure_throughput: bool = True,
) -> RaceReport:
    """Concurrently probe ``backends`` and return a ranked ``RaceReport``."""
    if not backends:
        return RaceReport(results=(), winner=None)

    collected: list[ProbeResult] = []
    max_workers = min(len(backends), 8)
    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        future_map = {
            pool.submit(
                _probe_single_backend,
                backend,
                url,
                stream_ref=stream_ref,
                measure_throughput=measure_throughput,
                probe_bytes=probe_bytes,
                timeout=timeout,
            ): backend
            for backend in backends
        }
        try:
            for future in as_completed(future_map, timeout=timeout + 2.0):
                backend = future_map[future]
                try:
                    collected.append(future.result())
                except Exception as exc:  # pragma: no cover - defensive guard
                    collected.append(
                        ProbeResult(
                            backend_name=backend.name,
                            available=False,
                            error=str(exc),
                        )
                    )
        except TimeoutError:
            for future, backend in future_map.items():
                if not future.done():
                    future.cancel()
                    collected.append(
                        ProbeResult(
                            backend_name=backend.name,
                            available=False,
                            error=f"Timed out after {timeout:.1f}s",
                        )
                    )

    ranked = rank_probe_results(collected)
    winner = next((r for r in ranked if r.available), None)
    return RaceReport(results=tuple(ranked), winner=winner)


def download_with_fallback(
    backends: Sequence[BackendProvider],
    url: str,
    target_path: Path,
    stream_ref: StreamRef,
    *,
    downloader: ResumableDownloader | None = None,
    race_report: RaceReport | None = None,
    prefetched_stream: ResolvedStream | None = None,
    on_fallback: FallbackCallback | None = None,
    progress_cb: ProgressCallback | None = None,
    should_stop: Callable[[], bool] | None = None,
    measure_throughput: bool = True,
    timeout: float = 6.0,
) -> tuple[DownloadResult, str]:
    """Download using the top-ranked backend and fail over on mid-transfer errors.

    When ``prefetched_stream`` is provided and only a single backend is configured
    (or ``race_report`` is skipped), downloads start immediately without re-running
    ``yt-dlp`` extraction.

    Returns ``(DownloadResult, winning_backend_name)``.
    """
    if race_report is not None:
        report = race_report
    elif prefetched_stream is not None and len(backends) <= 1:
        prefetched_probe = ProbeResult(
            backend_name=prefetched_stream.backend_name,
            available=True,
            supports_range=True,
            resolved_stream=prefetched_stream,
        )
        report = RaceReport(results=(prefetched_probe,), winner=prefetched_probe)
    else:
        report = race_backends(
            backends,
            url,
            stream_ref=stream_ref,
            timeout=timeout,
            measure_throughput=measure_throughput,
        )
    candidates = report.available_results
    if not candidates:
        reasons = "; ".join(f"{r.backend_name}: {r.error or 'unavailable'}" for r in report.results)
        raise BackendError(f"All backends failed for {url}: {reasons}")

    backend_by_name = {b.name: b for b in backends}
    engine = ResumableDownloader() if downloader is None else downloader
    last_error: Exception | None = None

    for idx, candidate in enumerate(candidates):
        backend = backend_by_name.get(candidate.backend_name)
        resolved: ResolvedStream | None = candidate.resolved_stream
        if resolved is None and backend is not None:
            resolved = backend.get_stream_url(url, stream_ref.format_id)
        if resolved is None:
            continue

        def _refresh(ref: StreamRef, *, _backend: BackendProvider | None = backend) -> ResolvedStream:
            if _backend is None:
                raise BackendError("No backend available to refresh expired URL.")
            return _backend.get_stream_url(ref.source_url, ref.format_id)

        try:
            result = engine.download(
                url=resolved.url,
                target_path=target_path,
                stream_ref=stream_ref,
                headers=resolved.headers,
                refresh_fn=_refresh if backend is not None else None,
                progress_cb=progress_cb,
                should_stop=should_stop,
            )
            return result, candidate.backend_name
        except (BackendError, httpx.HTTPError, OSError) as exc:
            last_error = exc
            if idx + 1 < len(candidates) and on_fallback is not None:
                on_fallback(candidate.backend_name, candidates[idx + 1].backend_name, exc)

    raise BackendError(f"All ranked backends failed during download: {last_error}")


def render_race_table(report: RaceReport, console: Console | None = None) -> None:
    """Display a transparent table of backend race timings and ranking."""
    out = Console() if console is None else console
    table = Table(title="Backend Race Results")
    table.add_column("Rank", style="bold")
    table.add_column("Backend")
    table.add_column("Available")
    table.add_column("Range")
    table.add_column("TTFB (ms)")
    table.add_column("Speed (MiB/s)")
    table.add_column("Note")

    for rank, result in enumerate(report.results, start=1):
        is_winner = report.winner is not None and result.backend_name == report.winner.backend_name
        speed = f"{result.bytes_per_sec / (1024 * 1024):.2f}" if result.bytes_per_sec else "-"
        ttfb = f"{result.ttfb_ms:.0f}" if result.ttfb_ms is not None else "-"
        note = "WINNER" if is_winner else (result.error or "")
        table.add_row(
            str(rank),
            result.backend_name,
            "yes" if result.available else "no",
            "yes" if result.supports_range else "no",
            ttfb,
            speed,
            note,
        )
    out.print(table)
