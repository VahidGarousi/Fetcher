"""Tests for parallel segmented Range downloader, BandwidthLimiter, and category routing."""

from pathlib import Path

import httpx

from ytdl.segmented import (
    BandwidthLimiter,
    SegmentedDownloader,
    classify_category,
    plan_segments,
)


def test_classify_category() -> None:
    assert classify_category("https://example.com/movie.mp4?token=1") == "video"
    assert classify_category("song.opus") == "audio"
    assert classify_category("captions.fa.srt") == "subtitles"
    assert classify_category("https://www.youtube.com/playlist?list=PL123") == "playlists"
    assert classify_category("https://www.youtube.com/watch?v=abc&list=PL123") == "playlists"
    # Legacy/non-media inputs normalize safely to video instead of generic file categories.
    assert classify_category("bundle.tar.gz") == "video"
    assert classify_category("manual.pdf") == "video"
    assert classify_category("app.AppImage") == "video"
    assert classify_category("https://example.com/file") == "video"


def test_plan_segments_covers_exact_range() -> None:
    ranges = plan_segments(1000, max_connections=4, min_segment_bytes=100)
    assert len(ranges) == 4
    assert ranges[0][0] == 0
    assert ranges[-1][1] == 999
    for prev, cur in zip(ranges, ranges[1:]):
        assert prev[1] + 1 == cur[0]


def test_bandwidth_limiter_throttles_token_bucket() -> None:
    sleeps: list[float] = []
    now = 0.0

    def clock() -> float:
        return now

    limiter = BandwidthLimiter(bytes_per_sec=1000.0, sleep_fn=sleeps.append, clock_fn=clock)
    limiter.consume(500)
    limiter.consume(500)
    assert len(sleeps) == 1
    assert sleeps[0] == 0.5


def test_segmented_downloader_parallel_range_and_single_stream_fallback(tmp_path: Path) -> None:
    payload = bytes(range(256)) * 4096  # 1 MiB exact pattern

    def range_handler(request: httpx.Request) -> httpx.Response:
        if request.method == "HEAD":
            return httpx.Response(
                200,
                headers={"Accept-Ranges": "bytes", "Content-Length": str(len(payload))},
            )
        rng = request.headers["Range"]
        _, bounds = rng.split("=", 1)
        start_s, end_s = bounds.split("-", 1)
        start, end = int(start_s), int(end_s)
        return httpx.Response(
            206,
            headers={"Content-Range": f"bytes {start}-{end}/{len(payload)}"},
            content=payload[start : end + 1],
        )

    out_range = tmp_path / "parallel.bin"
    res = SegmentedDownloader(
        max_connections=4,
        min_segment_bytes=128 * 1024,
        client=httpx.Client(transport=httpx.MockTransport(range_handler)),
    ).download(url="https://cdn.example/parallel.bin", target_path=out_range)
    assert res.used_range is True
    assert res.segments_used == 4
    assert out_range.read_bytes() == payload

    def no_range_handler(request: httpx.Request) -> httpx.Response:
        if request.method == "HEAD":
            return httpx.Response(200, headers={"Content-Length": str(len(payload))})
        return httpx.Response(200, content=payload)

    out_single = tmp_path / "single.bin"
    res_single = SegmentedDownloader(
        max_connections=4,
        client=httpx.Client(transport=httpx.MockTransport(no_range_handler)),
    ).download(url="https://cdn.example/single.bin", target_path=out_single)
    assert res_single.used_range is False
    assert res_single.segments_used == 1
    assert out_single.read_bytes() == payload


def test_segmented_downloader_falls_back_cleanly_when_server_ignores_range_on_get(tmp_path: Path) -> None:
    payload = bytes(range(256)) * 2048  # 512 KiB distinct pattern

    def buggy_server(request: httpx.Request) -> httpx.Response:
        if request.method == "HEAD":
            return httpx.Response(
                200,
                headers={"Accept-Ranges": "bytes", "Content-Length": str(len(payload))},
            )
        # Ignores Range header on GET and returns 200 with full body from byte 0.
        return httpx.Response(
            200,
            headers={"Content-Length": str(len(payload))},
            content=payload,
        )

    target = tmp_path / "no-corrupt.bin"
    res = SegmentedDownloader(
        max_connections=4,
        min_segment_bytes=64 * 1024,
        client=httpx.Client(transport=httpx.MockTransport(buggy_server)),
    ).download(url="https://cdn.example/no-corrupt.bin", target_path=target)

    assert res.used_range is False
    assert res.segments_used == 1
    assert target.read_bytes() == payload
    assert not list(tmp_path.glob("*.seg*"))


def test_segmented_probe_falls_back_to_range_get_when_head_returns_405(tmp_path: Path) -> None:
    payload = bytes(range(256)) * 2048  # 512 KiB

    def no_head_server(request: httpx.Request) -> httpx.Response:
        if request.method == "HEAD":
            return httpx.Response(405)
        rng = request.headers["Range"]
        _, bounds = rng.split("=", 1)
        start_s, end_s = bounds.split("-", 1)
        start, end = int(start_s), int(end_s)
        return httpx.Response(
            206,
            headers={"Content-Range": f"bytes {start}-{end}/{len(payload)}"},
            content=payload[start : end + 1],
        )

    target = tmp_path / "no-head.bin"
    res = SegmentedDownloader(
        max_connections=4,
        min_segment_bytes=64 * 1024,
        client=httpx.Client(transport=httpx.MockTransport(no_head_server)),
    ).download(url="https://cdn.example/no-head.bin", target_path=target)

    assert res.used_range is True
    assert res.segments_used == 4
    assert target.read_bytes() == payload
