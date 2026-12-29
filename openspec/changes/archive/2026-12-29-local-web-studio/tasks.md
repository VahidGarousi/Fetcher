# Tasks

## 1. Local Web Server & Browser UI

- [x] 1.1 Implement `src/ytdl/web_server.py` (`WebStudioState`, `create_server()`, `serve_web_ui()`, and `open_in_browser()`).
- [x] 1.2 Implement `src/ytdl/web_ui.py` with polished Light & Dark themes, shimmer skeletons, video preview, side-by-side pickers, sound filter pills, auto-skip audio hint, dual live progress bars, Auth/Settings modal, and History/Resume tab.

## 2. CLI Wiring, User Guide & Verification

- [x] 2.1 Update `src/ytdl/cli.py` to add `ytdl web`, route bare `ytdl` and `ytdl "https://..."` to the browser studio (keeping `ytdl tui` and scriptable subcommands).
- [x] 2.2 Rewrite the top of `README.md` as a plain-English Quick Guide for regular (non-developer) users.
- [x] 2.3 Add `tests/test_web_ui.py`, run `uv run pytest`, test live `/api/fetch` on the real YouTube URL, validate, archive, and merge PR.
