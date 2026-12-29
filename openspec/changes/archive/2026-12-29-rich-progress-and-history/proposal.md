# Proposal

## Why

Downloading separate high-quality video and audio streams with backend racing and automatic failover is much clearer when the terminal displays per-stream progress, the winning backend badge, fallback events, and post-processing status. Persisting a download history ledger also makes resuming incomplete jobs effortless.

## What Changes

- Add `src/ytdl/history.py` with `HistoryEntry`, `HistoryStore` (atomic JSON persistence under `<state_dir>/history.json`), `render_history_table()`, and `pick_incomplete_state()`.
- Add `src/ytdl/progress.py` with `DownloadReporter` supporting Rich multi-stream progress bars on TTYs and clean plain-text fallback when stdout is not a TTY.
- Add tests in `tests/test_history_progress.py`.

## Capabilities

### New Capabilities

- `progress-and-history`: Dual-stream progress reporting with winning-backend and fallback visibility, non-TTY plain-text fallback, persistent download history ledger, and interactive resume job selection.

### Modified Capabilities

<!-- None. -->

## Impact

- Adds `src/ytdl/history.py`, `src/ytdl/progress.py`, and `tests/test_history_progress.py`.
- Reuses `rich` and `downloader.DownloadState` (no new dependencies).
- Corresponds 1-to-1 with GitHub Issue #8 (`[8/9] rich-progress-and-history`).
