# Design

## Context

See `proposal.md`. This backend serves both the upcoming KMP/Compose Multiplatform desktop app (`:desktopApp` on Linux/Omarchy & macOS, `:androidApp` remote companion) and the thin Omarchy QML bar plugin over one stable NDJSON protocol.

## Goals / Non-Goals

**Goals:**
- Single-source-of-truth SQLite queue (`WAL` mode) so jobs, segment progress, archive IDs, and settings survive crashes and restarts.
- Parallel HTTP `Range` segments with clean single-stream fallback and shared token-bucket speed limiting.
- Safe post-queue actions (no silent immediate shutdown).
- Zero new third-party dependencies.

**Non-Goals:**
- Exposing an unauthenticated public network service (default transport is a `0600` Unix socket; TCP is opt-in and warns if non-loopback).
- Replacing existing `ytdl` CLI/TUI/Web Studio code paths.

## Decisions

1. **NDJSON over Unix domain socket (`$XDG_RUNTIME_DIR/ytdl.sock`) + optional TCP**
   - One JSON object per line request/response (`{"id": 1, "method": "list_jobs", "params": {}}` → `{"id": 1, "ok": true, "result": ...}`).
   - Trivial to consume from Kotlin (`java.net.UnixDomainSocketAddress` on JDK 16+/21 or TCP `Socket`), QML/Quickshell (`Socket`/`Process`), and Python tests.
2. **Thread-safe SQLite store (`queue_store.py`)**
   - Guard writes with a `threading.Lock`, `check_same_thread=False`, `PRAGMA journal_mode=WAL;`, `PRAGMA foreign_keys=ON;`.
   - Recovery runs on `QueueStore.__init__(recover_inflight=True)`.
3. **Segmented downloader (`segmented.py`)**
   - Probes file length & `Accept-Ranges: bytes` via `HEAD` (or `GET` `Range: bytes=0-0` fallback).
   - Splits into `N` byte ranges, writes per-segment `.seg<idx>` temp files (avoiding sparse-file platform quirks), stitches sequentially into `.part` then atomically `os.replace` to target, and deletes `.seg*` on success.
   - Shared `BandwidthLimiter` (thread-safe token bucket) throttles `iter_bytes()` across concurrent workers.
   - Adaptive `429`/`503` handling backs off cleanly via injectable `sleep_fn` for fast deterministic tests.
4. **Post-queue actions (`post_actions.py`)**
   - Pure command builders + injectable `runner` and `cancel_check` so unit tests verify shutdown skipping, cancellation, and command arguments without ever touching real system power!

## Risks / Trade-offs

- [Stale Unix socket file after crash] → Unlink existing socket file only when creating the daemon listener (or check connectability first).
- [YouTube rate-limiting on too many parallel connections] → Default `max_connections=4` for YouTube streams and `8` for generic HTTP files; back off on HTTP `429`/`503`.
