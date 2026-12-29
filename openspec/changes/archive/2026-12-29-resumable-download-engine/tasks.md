# Tasks

## 1. Resumable Engine & State Persistence

- [x] 1.1 Implement `src/ytdl/downloader.py` with `DownloadState`, `DownloadResult`, `ResumableDownloader`, `list_incomplete_states()`, and `resume_from_state()`.
- [x] 1.2 Add local HTTP Range server tests in `tests/test_downloader.py` covering fresh download, pause/resume, 403 URL refresh, remote mismatch restart, and range-ignoring 200 OK safety; verify `uv run pytest && openspec validate resumable-download-engine` passes.
