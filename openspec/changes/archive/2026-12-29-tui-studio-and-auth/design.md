# Design

## Context

User requested a GUI-like terminal experience comparable to `opencode` / `claude` / `agy`, with single-step video + audio/MP3 selection and guided YouTube sign-in.

## Decisions

- Use `textual` (pure Python, already built on `rich`) for crisp dark layout, CSS styling, mouse + keyboard navigation, modals, tabs, and async pilot testing.
- Run blocking `resolve()` / `race_backends()` / `download_with_fallback()` / `process_outputs()` inside Textual background threads (`@work(thread=True)`), using `ThreadPoolExecutor(max_workers=2)` to download video and audio concurrently while posting UI updates safely via `call_from_thread`.
- Support YouTube's documented `yt-dlp` auth mechanisms (`--cookies-from-browser` and `--cookies`) without attempting to bypass anti-bot challenges; detect installed browser binaries only (never inspect browser profile/cookie databases).
- Bare `ytdl` launches the TUI when stdout/stdin are TTYs and prints help otherwise, preserving clean script/CI behavior.
