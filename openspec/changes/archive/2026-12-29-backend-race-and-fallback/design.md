# Design

## Context

Connects `BackendProvider` adapters (`#2`, `#6`) with `ResumableDownloader` (`#4`).

## Decisions

- Use `concurrent.futures.ThreadPoolExecutor` for concurrent backend probing because `yt-dlp` runs via subprocess and `ResumableDownloader` uses sync `httpx.Client` streaming; keeps the code simple, composable, and deadlock-free.
- Transparent sort key: `(not available, not supports_range, -(bytes_per_sec or 0.0), ttfb_ms if ttfb_ms is not None else float("inf"))`.
- Keep `DEFAULT_PROBE_BYTES = 262_144` (256 KiB) so racing stays fast and cheap even on metered connections.
