# Proposal

## Why

Large video downloads frequently get interrupted by network drops, laptop sleeps, or `Ctrl+C`, and YouTube signed stream URLs expire after a few hours. Users need reliable resumable HTTP `Range` downloads backed by `.part` files and sidecar metadata that can safely refresh expired URLs without losing progress or corrupting partial files.

## What Changes

- Add `httpx` dependency for streaming HTTP Range downloads.
- Add `src/ytdl/downloader.py` implementing `DownloadState`, `DownloadResult`, `ResumableDownloader`, `list_incomplete_states()`, and `resume_from_state()`.
- Implement `.part` + `.ytdl.json` sidecar persistence, graceful pause handling, expired URL (`403`/`410`) re-resolution with size/ETag integrity checks, range-ignoring server (`200 OK`) safety restart, `416` handling, and atomic rename on completion.
- Add real local range-capable HTTP server integration tests in `tests/test_downloader.py`.

## Capabilities

### New Capabilities

- `resumable-downloads`: Byte-offset HTTP `Range` downloads with sidecar state persistence, clean pause/resume, expired URL refresh with integrity verification, non-range server corruption guard, and atomic finalization.

### Modified Capabilities

<!-- None. -->

## Impact

- Adds `httpx` to `pyproject.toml` / `uv.lock`.
- Adds `src/ytdl/downloader.py` and `tests/test_downloader.py`.
- Corresponds 1-to-1 with GitHub Issue #4 (`[4/9] resumable-download-engine`).
