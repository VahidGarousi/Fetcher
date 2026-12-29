# Proposal

## Why

Testing `ytdl` on a real YouTube URL revealed two immediate gaps:
1. The CLI currently relies on plain numbered `input()` prompts and silent waits instead of a modern, mouse- and keyboard-friendly full-screen terminal UI (like `opencode` / `claude` / `agy`) where a user can pick both video quality and audio/MP3 format in a single step and watch both download concurrently and merge automatically.
2. When YouTube gates requests with `"Sign in to confirm you're not a bot"`, `ytdl` printed a mangled raw error (Rich stripped `[youtube]` as markup) and offered no guided `--cookies-from-browser` or `--cookies` sign-in flow.

## What Changes

- Add `AuthRequiredError` classification in `src/ytdl/errors.py`.
- Add `cookies_from_browser` and `cookies_file` support across `YtDlpBackend`, `BackendRegistryConfig`, `UserConfig`, and `ytdl download`.
- Add `src/ytdl/auth.py` for installed browser detection, opening YouTube/cookie help URLs, and validating `cookies.txt` files.
- Add `src/ytdl/tui.py` implementing the full-screen Textual app (`YtdlApp`) with:
  - URL bar + Fetch button + live loading state
  - Side-by-side single-step **Video Quality** and **Audio / MP3** pickers (mouse + arrow keys)
  - Output mode selector (`Merge into 1 video`, `Merge + keep separate MP3`, `MP3 only`)
  - Concurrent dual-stream downloads with live Video & Audio progress bars + `ffmpeg` merge status
  - Friendly `AuthModal` (auto-opened on `AuthRequiredError` or via `[a] Sign In`) with detected browser buttons and `Open YouTube` + `cookies.txt` input
  - History & Resume tab
- Update `src/ytdl/cli.py` so bare `ytdl` launches the TUI, add `ytdl tui` and `ytdl auth`, add cookie flags on `download`, and fix `markup=False` error printing.
- Add `textual` dependency and comprehensive tests in `tests/test_tui_and_auth.py`.

## Capabilities

### New Capabilities

- `tui-studio`: Full-screen Textual terminal GUI with single-step side-by-side video and audio/MP3 selection, concurrent dual progress bars, automatic `ffmpeg` merge, history tab, and guided browser-cookie / `cookies.txt` sign-in modal.

### Modified Capabilities

<!-- None. -->

## Impact

- Adds `textual` to `pyproject.toml` / `uv.lock`.
- Adds `src/ytdl/auth.py`, `src/ytdl/tui.py`, and `tests/test_tui_and_auth.py`.
- Updates `src/ytdl/errors.py`, `src/ytdl/backends/ytdlp.py`, `src/ytdl/backends/registry.py`, `src/ytdl/config.py`, `src/ytdl/cli.py`, and `README.md`.
