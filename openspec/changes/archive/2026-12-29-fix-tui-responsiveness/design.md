# Design

## Decisions

- Wrap the Download tab in `VerticalScroll` and toggle CSS class `compact` on `Screen` whenever `size.width < 92` or `size.height < 30`.
- Reduce fixed vertical chrome (no extra padding lines around URL bar, metadata strip, or progress card) so even `80x24` shows the core workflow immediately.
- Throttle progress bar updates to `0.1s` (10 Hz) per stream inside `_download_worker` using `time.monotonic()`.
- Keep `AuthModal` compact and scrollable (`width: 92%; max-width: 74; max-height: 92%;`) and add an optional alternate API instance field (`piped`/`invidious`/`cobalt` auto-detected or explicit prefix) so users aren't stuck if browser cookie DBs are locked or unavailable.
- Route bare `http://`/`https://` first args in `ytdl.cli:run()` directly to `_launch_tui(arg)`.
