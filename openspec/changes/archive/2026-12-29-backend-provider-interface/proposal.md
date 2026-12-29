# Proposal

## Why

Downstream features (format picking, resumable downloading, alternate API adapters, and multi-backend racing) all need a single normalized representation of YouTube video metadata, adaptive (DASH) and progressive formats, resolved stream URLs, and typed errors. Defining the provider contract alongside the primary `yt-dlp` direct adapter establishes that foundation without coupling the CLI to a single extraction source.

## What Changes

- Add normalized data models (`VideoInfo`, `MediaFormat`, `StreamRef`, `ResolvedStream`, `ProbeResult`) in `src/ytdl/models.py`.
- Add a typed backend error taxonomy and `yt-dlp` stderr classifier in `src/ytdl/errors.py`.
- Define the pluggable `BackendProvider` protocol in `src/ytdl/backends/base.py`.
- Implement `YtDlpBackend` in `src/ytdl/backends/ytdlp.py` with multi-client strategy support (`default`, `web`, `ios`, `android`, `tv`), JSON format normalization, stream URL re-resolution, and probe support.
- Add offline unit tests in `tests/test_backend_ytdlp.py`.

## Capabilities

### New Capabilities

- `backend-providers`: Pluggable backend contract, normalized media metadata/format models (including separate video-only and audio-only streams), multi-client `yt-dlp` extraction, stream URL resolution, and typed error mapping.

### Modified Capabilities

<!-- None. -->

## Impact

- Adds `src/ytdl/models.py`, `src/ytdl/errors.py`, `src/ytdl/backends/__init__.py`, `src/ytdl/backends/base.py`, `src/ytdl/backends/ytdlp.py`, and `tests/test_backend_ytdlp.py`.
- No new third-party dependencies required (reuses system `yt-dlp` binary).
- Corresponds 1-to-1 with GitHub Issue #2 (`[2/9] backend-provider-interface`).
