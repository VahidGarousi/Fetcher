# Tasks

## 1. SQLite Persistent Queue

- [x] 1.1 Implement `QueueStore` in `src/ytdl/queue_store.py` (WAL mode, `jobs`, `segments`, `archive`, `settings` tables, state machine validation, and crash recovery of in-flight jobs to `paused`), verified by `tests/test_queue_store.py`.

## 2. Segmented Engine, Bandwidth Limiter & Category Routing

- [x] 2.1 Implement `BandwidthLimiter`, `classify_category`, and `SegmentedDownloader` (parallel HTTP Range segments, single-stream fallback, proxy URL support, retry/backoff) in `src/ytdl/segmented.py`, verified by `tests/test_segmented.py` using `httpx.MockTransport` / local HTTP test server.

## 3. Post-Queue Actions

- [x] 3.1 Implement safe post-queue action helpers (`none`, `notify`, `suspend`, `hibernate`, `shutdown`) with failure guard and cancellable countdown in `src/ytdl/post_actions.py`, verified by `tests/test_post_actions.py`.

## 4. NDJSON RPC Daemon & CLI Integration

- [x] 4.1 Implement `DaemonService` and `DaemonServer` (private `0600` Unix socket + optional loopback TCP) in `src/ytdl/daemon.py`, verified by `tests/test_daemon.py`.
- [x] 4.2 Add `ytdl daemon` CLI subcommand in `src/ytdl/cli.py` and run `uv run pytest` + `openspec validate daemon-queue-and-engine`.

## Workflow follow-up

- After verification, archive `daemon-queue-and-engine` and commit on a feature branch.
- Proceed to the KMP + Compose Multiplatform app (`:shared`, `:desktopApp`, `:androidApp` with MVI architecture) and thin Omarchy QML bar plugin.
