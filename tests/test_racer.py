"""Tests for concurrent backend racing, bounded Range probing, and failover."""

from __future__ import annotations

import io
from pathlib import Path

import httpx
import pytest
from rich.console import Console

from ytdl.downloader import ResumableDownloader
from ytdl.errors import BackendError
from ytdl.models import ProbeResult, ResolvedStream, StreamRef, VideoInfo
from ytdl.racer import (
    RaceReport,
    download_with_fallback,
    probe_range_speed,
    race_backends,
    rank_probe_results,
    render_race_table,
)


class _FakeBackend:
    def __init__(self, name: str, result: ProbeResult) -> None:
        self.name = name
        self._result = result

    def resolve(self, url: str) -> VideoInfo:
        raise NotImplementedError

    def get_stream_url(self, url: str, format_id: str) -> ResolvedStream:
        assert self._result.resolved_stream is not None
        return self._result.resolved_stream

    def probe(self, url: str, stream_ref: StreamRef | None = None) -> ProbeResult:
        return self._result


def test_rank_probe_results_prefers_available_resumable_and_fastest() -> None:
    results = [
        ProbeResult(backend_name="dead", available=False, error="timeout"),
        ProbeResult(
            backend_name="fast-no-range",
            available=True,
            supports_range=False,
            ttfb_ms=20.0,
            bytes_per_sec=9_000_000.0,
        ),
        ProbeResult(
            backend_name="slow-range",
            available=True,
            supports_range=True,
            ttfb_ms=50.0,
            bytes_per_sec=2_000_000.0,
        ),
        ProbeResult(
            backend_name="fast-range",
            available=True,
            supports_range=True,
            ttfb_ms=40.0,
            bytes_per_sec=8_000_000.0,
        ),
    ]
    ranked = rank_probe_results(results)
    assert [r.backend_name for r in ranked] == [
        "fast-range",
        "slow-range",
        "fast-no-range",
        "dead",
    ]


def test_probe_range_speed_uses_bounded_range_header() -> None:
    seen_ranges: list[str] = []
    body = b"x" * 1024

    def handler(request: httpx.Request) -> httpx.Response:
        seen_ranges.append(request.headers.get("Range", ""))
        return httpx.Response(
            206,
            headers={"Accept-Ranges": "bytes", "Content-Range": "bytes 0-511/1024"},
            content=body[:512],
        )

    supports_range, ttfb_ms, speed = probe_range_speed(
        "https://cdn.example/video",
        probe_bytes=512,
        client=httpx.Client(transport=httpx.MockTransport(handler)),
    )
    assert seen_ranges == ["bytes=0-511"]
    assert supports_range is True
    assert ttfb_ms >= 0.0
    assert speed > 0.0


def test_race_backends_selects_winner_and_renders_table() -> None:
    b_dead = _FakeBackend("dead", ProbeResult(backend_name="dead", available=False, error="502"))
    b_slow = _FakeBackend(
        "slow",
        ProbeResult(backend_name="slow", available=True, supports_range=True, ttfb_ms=180.0),
    )
    b_fast = _FakeBackend(
        "fast",
        ProbeResult(backend_name="fast", available=True, supports_range=True, ttfb_ms=25.0),
    )

    report = race_backends(
        [b_dead, b_slow, b_fast],
        "https://youtube.com/watch?v=test",
        measure_throughput=False,
    )
    assert report.winner is not None
    assert report.winner.backend_name == "fast"

    buf = io.StringIO()
    render_race_table(report, Console(file=buf, force_terminal=False))
    rendered = buf.getvalue()
    assert "fast" in rendered
    assert "WINNER" in rendered


def test_download_with_fallback_recovers_from_failing_winner(tmp_path: Path) -> None:
    payload = b"HELLO-FALLBACK" * 100

    def transport_handler(request: httpx.Request) -> httpx.Response:
        if "bad.example" in str(request.url):
            return httpx.Response(500)
        return httpx.Response(200, content=payload, headers={"Content-Length": str(len(payload))})

    bad_stream = ResolvedStream(
        url="https://bad.example/file",
        backend_name="bad",
        format_id="137",
        ext="bin",
    )
    good_stream = ResolvedStream(
        url="https://good.example/file",
        backend_name="good",
        format_id="137",
        ext="bin",
    )
    b_bad = _FakeBackend(
        "bad",
        ProbeResult(
            backend_name="bad",
            available=True,
            supports_range=True,
            bytes_per_sec=10_000_000.0,
            resolved_stream=bad_stream,
        ),
    )
    b_good = _FakeBackend(
        "good",
        ProbeResult(
            backend_name="good",
            available=True,
            supports_range=True,
            bytes_per_sec=5_000_000.0,
            resolved_stream=good_stream,
        ),
    )
    report = RaceReport(
        results=(b_bad._result, b_good._result),
        winner=b_bad._result,
    )
    fallbacks: list[tuple[str, str]] = []
    target = tmp_path / "out.bin"
    ref = StreamRef(
        source_url="https://youtube.com/watch?v=test",
        format_id="137",
        backend_name="bad",
        ext="bin",
        kind="video",
    )
    downloader = ResumableDownloader(
        client=httpx.Client(transport=httpx.MockTransport(transport_handler))
    )

    result, winner = download_with_fallback(
        [b_bad, b_good],
        ref.source_url,
        target,
        ref,
        downloader=downloader,
        race_report=report,
        on_fallback=lambda failed, nxt, _: fallbacks.append((failed, nxt)),
    )

    assert result.status == "completed"
    assert winner == "good"
    assert fallbacks == [("bad", "good")]
    assert target.read_bytes() == payload


def test_download_with_fallback_raises_when_all_unavailable(tmp_path: Path) -> None:
    b_dead = _FakeBackend("dead", ProbeResult(backend_name="dead", available=False, error="down"))
    ref = StreamRef(
        source_url="https://youtube.com/watch?v=test",
        format_id="137",
        backend_name="dead",
        ext="bin",
        kind="video",
    )
    with pytest.raises(BackendError, match="All backends failed"):
        download_with_fallback(
            [b_dead],
            ref.source_url,
            tmp_path / "x.bin",
            ref,
            measure_throughput=False,
        )


def test_prefetched_stream_skips_reprobing_single_backend(tmp_path: Path) -> None:
    payload = b"DIRECT-PREFETCHED-STREAM"

    class _NoProbeBackend:
        name = "yt-dlp"

        def resolve(self, url: str) -> VideoInfo:
            raise AssertionError("Should not re-resolve")

        def get_stream_url(self, url: str, format_id: str) -> ResolvedStream:
            raise AssertionError("Should not re-fetch URL")

        def probe(self, url: str, stream_ref: StreamRef | None = None) -> ProbeResult:
            raise AssertionError("Should skip probe when prefetched_stream is provided")

    prefetched = ResolvedStream(
        url="https://cdn.example/direct",
        backend_name="yt-dlp",
        format_id="137",
        ext="mp4",
        filesize=len(payload),
    )
    ref = StreamRef(
        source_url="https://youtube.com/watch?v=test",
        format_id="137",
        backend_name="yt-dlp",
        ext="mp4",
        kind="video",
        filesize=len(payload),
    )
    downloader = ResumableDownloader(
        client=httpx.Client(
            transport=httpx.MockTransport(
                lambda _: httpx.Response(
                    200, content=payload, headers={"Content-Length": str(len(payload))}
                )
            )
        )
    )
    target = tmp_path / "direct.mp4"
    res, used = download_with_fallback(
        [_NoProbeBackend()],
        ref.source_url,
        target,
        ref,
        downloader=downloader,
        prefetched_stream=prefetched,
    )
    assert res.status == "completed"
    assert used == "yt-dlp"
    assert target.read_bytes() == payload
