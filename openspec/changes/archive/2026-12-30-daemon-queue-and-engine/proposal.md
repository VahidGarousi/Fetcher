# Proposal

## Why

The upcoming Compose Multiplatform (KMP/CMP) desktop app (Linux/Omarchy and macOS), Android remote companion, and Omarchy QML bar plugin need a single persistent, crash-safe download backend with IDM/ADM-grade capabilities: a SQLite-backed job queue, parallel segmented HTTP Range transfers, bandwidth limiting, proxy support, network-drop recovery, playlist deduplication, and safe post-queue actions (notifications, suspend, shutdown).

## What Changes

- **Persistent SQLite queue (`src/ytdl/queue_store.py`)**: WAL-mode SQLite database tracking `jobs`, `segments`, `archive` (playlist/video deduplication), and `settings`, with explicit lifecycle transitions (`queued`, `resolving`, `downloading`, `waiting_network`, `merging`, `verifying`, `completed`, `paused`, `failed`, `cancelled`) and automatic crash recovery on startup.
- **Parallel segmented downloader & recovery (`src/ytdl/segmented.py`)**: Multi-connection HTTP `Range` downloading with dynamic work-stealing, per-segment offset checkpointing, shared token-bucket bandwidth limiter, proxy URL support, adaptive `429` throttling, exponential backoff for `waiting_network`, and MIME/extension category routing for generic HTTP files.
- **Post-queue actions (`src/ytdl/post_actions.py`)**: Desktop notification helper (`notify-send` / macOS `osascript` fallback), folder opener (`xdg-open` / `open`), and safe cancellable post-queue action runner (`none`, `notify`, `suspend`, `hibernate`, `shutdown`) that skips power actions if any job failed unless overridden.
- **Local NDJSON RPC daemon (`src/ytdl/daemon.py`)**: Serves line-delimited JSON RPC requests over a `0600` Unix domain socket (`$XDG_RUNTIME_DIR/ytdl.sock`) or optional loopback TCP port (`--tcp host:port`) so the KMP/CMP desktop app, Android remote companion, and thin Omarchy QML bar widget all share one live backend.
- **CLI subcommand (`ytdl daemon`)**: Starts the headless daemon cleanly.

## Capabilities

### New Capabilities

- `daemon-queue`: Persistent SQLite download queue with crash recovery, parallel segmented Range engine, bandwidth limiting, proxy & offline recovery, post-queue power/notification actions, and local NDJSON RPC daemon contract.

### Modified Capabilities

_(None — existing CLI, TUI, and Web Studio behaviors remain intact.)_

## Impact

- **New modules**: `src/ytdl/queue_store.py`, `src/ytdl/segmented.py`, `src/ytdl/post_actions.py`, `src/ytdl/daemon.py`.
- **Modified modules**: `src/ytdl/cli.py` (adds `ytdl daemon` subcommand).
- **New tests**: `tests/test_queue_store.py`, `tests/test_segmented.py`, `tests/test_post_actions.py`, `tests/test_daemon.py`.
- **Dependencies**: Zero new third-party Python dependencies (uses stdlib `sqlite3`, `socketserver`, `threading`, `json`, and existing `httpx`).
