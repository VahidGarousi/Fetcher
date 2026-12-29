# Proposal

## Why

With multiple backends available (`yt-dlp` direct player clients plus Cobalt, Piped, and Invidious adapters), the CLI should automatically pick the fastest reliable source without downloading full streams multiple times, and recover seamlessly if the winning backend stalls or fails mid-transfer.

## What Changes

- Add `src/ytdl/racer.py` implementing bounded HTTP `Range` byte-slice speed probing, concurrent backend racing (`race_backends`), transparent ranking (`rank_probe_results`), automatic mid-download failover (`download_with_fallback`), and Rich table rendering (`render_race_table`).
- Add comprehensive tests in `tests/test_racer.py` covering parallel racing, bounded probe headers, ranking, and mid-download failover.

## Capabilities

### New Capabilities

- `backend-racing`: Concurrent backend availability and bounded HTTP `Range` throughput racing, deterministic winner ranking, race report rendering, and automatic mid-download failover preserving partial progress.

### Modified Capabilities

<!-- None. -->

## Impact

- Adds `src/ytdl/racer.py` and `tests/test_racer.py`.
- Reuses `httpx`, `rich`, `ResumableDownloader`, and `BackendProvider` (no new dependencies).
- Corresponds 1-to-1 with GitHub Issue #7 (`[7/9] backend-race-and-fallback`).
