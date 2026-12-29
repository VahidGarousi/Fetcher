# Tasks

## 1. History & Progress UI

- [x] 1.1 Implement `src/ytdl/history.py` with `HistoryEntry`, `HistoryStore`, `render_history_table()`, and `pick_incomplete_state()`.
- [x] 1.2 Implement `src/ytdl/progress.py` with `DownloadReporter` supporting TTY dual progress bars and non-TTY plain-text fallback.
- [x] 1.3 Add unit tests in `tests/test_history_progress.py` and verify `uv run pytest && openspec validate rich-progress-and-history` passes.
