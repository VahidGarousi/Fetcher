# Design

## Context

See `proposal.md`. Both the Python daemon (`src/ytdl/`) and the shared KMP/Compose client (`app/shared/`) currently expose `ALL_CATEGORIES = ("video", "audio", "subtitles", "archives", "documents", "programs", "other")`. In the desktop and Android UI, those categories fill the left sidebar, giving the wrong impression of a generic browser downloader instead of an IDM-style YouTube/media manager.

## Goals / Non-Goals

**Goals:**
- Make the sidebar and backend category model 100% media-focused (`video`, `audio`, `subtitles`, `playlists`).
- Bring the core IDM sidebar navigation model (`All`, `Active`, `Paused`, `Completed`, `Failed` status views + media categories) into the MVI state and UI.
- Preserve backward compatibility with any existing SQLite rows storing legacy category strings.
- Keep English (LTR) and Persian (RTL) strings and unit tests completely aligned.

**Non-Goals:**
- Changing the NDJSON RPC wire format (existing `list_jobs` / `add_job` / `list_categories` contracts remain compatible).
- Adding a SQLite migration (unknown legacy category strings normalize safely to `video` at read/classify time).
- Implementing browser grabber or cron scheduling in this change.

## Decisions

1. **Media category set (`video`, `audio`, `subtitles`, `playlists`)**
   - In `src/ytdl/segmented.py`:
     - Keep `CATEGORY_EXTENSIONS` focused on media (`video`, `audio`, `subtitles`; drop `archives`, `documents`, `programs`).
     - Update `ALL_CATEGORIES = ("video", "audio", "subtitles", "playlists")`.
     - `classify_category(filename_or_url)` checks playlist URL patterns (via `is_playlist_url` or `list=` query heuristic), then media extensions, and defaults to `"video"` instead of `"other"`.
   - In `app/shared/.../model/Models.kt`:
     - Replace `DownloadCategory` entries with `ALL`, `VIDEO`, `AUDIO`, `SUBTITLES`, `PLAYLISTS`.
     - Keep `UnixSocketEngine` fallback `?: DownloadCategory.VIDEO` so legacy rows display cleanly.

2. **IDM-style Queue Status Views (`QueueView` enum in MVI)**
   - Introduce `QueueView { ALL, ACTIVE, PAUSED, COMPLETED, FAILED }` in `Models.kt`.
   - Track `selectedView: QueueView = QueueView.ALL` in `DownloaderState` alongside `selectedCategory: DownloadCategory = DownloadCategory.ALL` (or treat sidebar items cleanly in two sections: **Queues** for status views, **Media** for categories).
   - `visibleJobs` filters by `selectedView` AND `selectedCategory` AND `searchQuery`.
   - Selecting a status view or category updates immediately via pure reducer intents (`SelectView`, `SelectCategory`).

3. **Sidebar Layout (Desktop & Compact Mobile)**
   - **Desktop sidebar:**
     - Section 1 (`Queues`): `All`, `Active`, `Paused`, `Completed`, `Failed` with live counts.
     - Section 2 (`Categories`): `Video`, `Audio`, `Subtitles`, `Playlists` with live counts (clicking an active category toggles back to `All`, or shows an explicit `All` option in mobile chips).
   - **Compact/mobile chip bar:** shows `All`, status chips (`Active`, `Paused`, `Completed`, `Failed`), and media chips (`Video`, `Audio`, `Subtitles`, `Playlists`).

## Risks / Trade-offs

- [Existing SQLite rows with `archives` / `documents` / `programs` / `other`] → Normalized to `video` on the client side (`UnixSocketEngine`) and `daemon.py` already maps `"other"` to `"video"`.
- [Playlist detection from plain URL strings] → Reuse existing `ytdl.playlist.is_playlist_url` when classifying URLs without a media file extension.
