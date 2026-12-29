# Proposal

## Why

Relying solely on a single extraction path makes downloads fragile when YouTube rate-limits or blocks a specific client or IP. Adding configurable API-based backend adapters (Cobalt, Piped, and Invidious) gives the racing layer genuinely diverse, clean JSON backends without resorting to fragile ad-heavy website scrapers.

## What Changes

- Add `src/ytdl/backends/registry.py` with `extract_youtube_video_id()`, `BackendInstanceConfig`, and `build_backends()`.
- Add `CobaltBackend` (`src/ytdl/backends/cobalt.py`), `PipedBackend` (`src/ytdl/backends/piped.py`), and `InvidiousBackend` (`src/ytdl/backends/invidious.py`), each conforming to `BackendProvider` with short timeouts and normalized error handling.
- Export new adapters from `src/ytdl/backends/__init__.py`.
- Add mocked HTTP unit tests in `tests/test_alternate_backends.py`.

## Capabilities

### New Capabilities

- `alternate-backends`: Configurable Cobalt, Piped, and Invidious API adapters with capability metadata, fast-failing timeouts, and normalized error handling conforming to `BackendProvider`.

### Modified Capabilities

<!-- None. -->

## Impact

- Adds `src/ytdl/backends/{registry,cobalt,piped,invidious}.py`, updates `src/ytdl/backends/__init__.py`, and adds `tests/test_alternate_backends.py`.
- Reuses `httpx` (no new dependencies).
- Corresponds 1-to-1 with GitHub Issue #6 (`[6/9] alternate-api-backends`).
