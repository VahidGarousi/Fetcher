# Proposal

## Why

During the initial IDM-inspired scaffold, generic desktop file-downloader categories (`Archives`, `Documents`, `Programs`, `Other`) were copied into both the Python daemon and the KMP/Compose app. This project is a **YouTube and media downloader**, not a general browser file manager — users want the **IDM workflow and features** (smart queue views, segmented resumable transfers, pause/resume/retry, speed limits, proxy, post-queue actions, playlist deduplication) tailored specifically to media downloads.

## What Changes

- **Replace generic file categories with media-focused categories**:
  - Remove `archives`, `documents`, `programs`, and generic `other` from the primary category set in both the Python backend (`src/ytdl/segmented.py`) and the shared KMP/Compose UI (`Models.kt`, `Strings.kt`, `DownloaderApp.kt`).
  - Use media-first categories: `video`, `audio`, `subtitles`, and `playlists`.
  - Normalize unknown/legacy category values (such as existing SQLite rows with `archives`, `documents`, `programs`, or `other`) safely to `video` on load so no existing queue entries break.
- **Add IDM-style Queue Status Views alongside Media Categories in the sidebar**:
  - Status views: `All`, `Active` (queued / resolving / downloading / waiting_network / merging / verifying), `Paused`, `Completed`, `Failed` — each with live counts.
  - Media category filters: `Video`, `Audio`, `Subtitles`, `Playlists` — combining cleanly with search and status filters.
- **Update EN (LTR) and FA (RTL) localization** for all status views and media categories.
- **Update specs and unit tests** (`tests/test_segmented.py`, `DownloaderReducerTest.kt`, `openspec/specs/daemon-queue/spec.md`).

## Capabilities

### New Capabilities

_(None — extends existing `daemon-queue` capability.)_

### Modified Capabilities

- `daemon-queue`: Replaces generic HTTP file categories (`archives`, `documents`, `programs`, `other`) with media-focused categories (`video`, `audio`, `subtitles`, `playlists`) and documents IDM-style queue status views for media clients.

## Out of Scope

- Browser extension / automatic link grabber.
- Time-of-day download scheduler / speed-limit schedules.
- Changing the SQLite schema (existing `category TEXT` column remains compatible).

## Impact

- **Python backend**: `src/ytdl/segmented.py`, `src/ytdl/daemon.py` (playlist classification hint if needed).
- **KMP/Compose app**: `app/shared/src/commonMain/kotlin/dev/ytdl/shared/model/Models.kt`, `mvi/Contract.kt`, `i18n/Strings.kt`, `ui/DownloaderApp.kt`, `engine/UnixSocketEngine.kt`.
- **Tests**: `tests/test_segmented.py`, `app/shared/src/commonTest/kotlin/dev/ytdl/shared/DownloaderReducerTest.kt`.
- **Specs**: `openspec/specs/daemon-queue/spec.md` (updated on archive).
