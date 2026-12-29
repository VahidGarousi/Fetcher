# Proposal

## Why

Two issues were hit immediately during live use:
1. The Textual TUI clipped the **Download Now** button and **Progress Card** off-screen on standard `80x24` and `100x30` terminals, lacked a scrollable container and narrow-width breakpoint, and dispatched unthrottled per-chunk progress updates that could freeze the event loop.
2. Users running `ytdl "https://youtu.be/..."` hit `No such command`, and users unable to supply browser cookies had no in-TUI option to configure an alternate API instance (Cobalt / Piped / Invidious) instead.

## What Changes

- Make `src/ytdl/tui.py` genuinely responsive across `80x24`, `100x30`, and wide terminals (`VerticalScroll`, `compact` breakpoint toggled in `on_resize`, compact chrome, fluid `AuthModal` with `VerticalScroll`, and 10Hz throttled progress updates).
- Extend `AuthModal` so users who cannot use browser cookies can also save a trusted Cobalt/Piped/Invidious instance URL (or clear auth / pick a browser / set `cookies.txt`).
- Add `run()` entrypoint in `src/ytdl/cli.py` (referenced by `pyproject.toml`) so `ytdl "https://..."` directly launches the TUI with that URL prefilled.
- Add regression tests in `tests/test_tui_and_auth.py`.

## Capabilities

### Modified Capabilities

- `tui-studio`: Responsive layout across narrow/short terminals with scrollability, throttled UI progress updates, direct `ytdl <URL>` launch, and alternate API instance configuration inside the Sign-In modal.

## Impact

- Updates `src/ytdl/tui.py`, `src/ytdl/cli.py`, `pyproject.toml`, and `tests/test_tui_and_auth.py`.
