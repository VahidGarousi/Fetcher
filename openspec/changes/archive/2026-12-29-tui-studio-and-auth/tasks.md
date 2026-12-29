# Tasks

## 1. Auth, Cookies & Error Handling

- [x] 1.1 Add `AuthRequiredError` in `src/ytdl/errors.py`, create `src/ytdl/auth.py` (browser detection, login URL helper, cookie file validator), and wire `cookies_from_browser`/`cookies_file` through `ytdlp.py`, `registry.py`, and `config.py`.

## 2. Full-Screen Textual TUI

- [x] 2.1 Build `src/ytdl/tui.py` (`YtdlApp` + `AuthModal`) with single-step side-by-side Video & Audio/MP3 selection, concurrent dual-stream downloads with live progress bars, `ffmpeg` merge status, Sign-In modal, and History/Resume tab.

## 3. CLI Wiring, Docs & Tests

- [x] 3.1 Update `src/ytdl/cli.py` (bare `ytdl` launches TUI on TTY, `tui` and `auth` commands, cookie flags, `markup=False` error printing) and `README.md`.
- [x] 3.2 Add tests in `tests/test_tui_and_auth.py` and verify `uv run pytest && openspec validate tui-studio-and-auth` passes.
