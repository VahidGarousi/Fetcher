# Proposal

## Why

For everyday non-developer users, a full-screen terminal UI is harder to discover and navigate than a clean local web app opened straight in Firefox or Chrome. Adding a zero-build, localhost-only browser studio gives users an intuitive Light & Dark experience with thumbnail previews, shimmer loading, sound-filter pills, dual live progress bars, one-click folder opening, and guided sign-in—while reusing every backend, racing, resume, and `ffmpeg` module already built.

## What Changes

- Add `src/ytdl/web_ui.py` serving a modern, self-contained HTML/CSS/JS studio with Light & Dark theme toggle, shimmer skeletons, video preview card, side-by-side Video & Audio/MP3 pickers, `All` / `With sound` / `Video only` filter pills, auto-skip of redundant audio downloads for combined videos, live dual progress bars, Settings/Auth modal, and History/Resume view.
- Add `src/ytdl/web_server.py` implementing a `127.0.0.1`-only `ThreadingHTTPServer` backend with JSON endpoints (`/`, `/api/state`, `/api/fetch`, `/api/download`, `/api/jobs`, `/api/resume`, `/api/auth`, `/api/open-folder`).
- Update `src/ytdl/cli.py` to add `ytdl web` (with `--browser`, `--port`, `--no-open`), launch the browser studio on bare `ytdl` / `ytdl "https://..."`, and keep `ytdl tui` and all scriptable CLI commands intact.
- Rewrite the top of `README.md` with a plain-English Quick Guide for regular (non-developer) users.
- Add end-to-end local HTTP tests in `tests/test_web_ui.py`.

## Capabilities

### New Capabilities

- `local-web-studio`: Localhost-only browser UI with Light & Dark themes, shimmer loading, sound filtering, single-step video/audio/MP3 selection, concurrent dual progress bars, guided cookie/API auth modal, history/resume, and plain-English user guide.

### Modified Capabilities

<!-- None. -->

## Impact

- Adds `src/ytdl/web_ui.py`, `src/ytdl/web_server.py`, and `tests/test_web_ui.py`.
- Updates `src/ytdl/cli.py` and `README.md`.
- Zero new Python or npm dependencies (uses stdlib `http.server` + `threading`).
