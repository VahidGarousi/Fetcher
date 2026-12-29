# Tasks

## 1. Responsiveness & Auth UX Fixes

- [x] 1.1 Update `src/ytdl/tui.py` with responsive `VerticalScroll` + `compact` breakpoint, fluid `AuthModal` (including alternate API instance URL input), and 10Hz throttled progress updates.
- [x] 1.2 Add `run()` URL routing in `src/ytdl/cli.py` and update `pyproject.toml` script entrypoint.
- [x] 1.3 Add regression tests in `tests/test_tui_and_auth.py` and verify `uv sync && uv run pytest && openspec validate fix-tui-responsiveness`.
