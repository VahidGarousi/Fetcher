# daemon-queue Specification

## Purpose

Provides a persistent SQLite-backed download queue, parallel segmented HTTP Range downloader with bandwidth limiting and offline recovery, safe post-queue actions, and a local NDJSON RPC daemon consumed by native desktop clients, mobile remote companions, and bar plugins.

## Requirements

### Requirement: Persistent SQLite job queue with crash recovery
The system SHALL persist jobs, download segments, archived media IDs, and daemon settings in a WAL-mode SQLite database, and SHALL recover any in-flight job (`resolving`, `downloading`, `merging`, `verifying`) left by an unclean shutdown to `paused` on startup.

#### Scenario: Jobs and segments survive restart and unclean shutdown
- **WHEN** a job is stored with state `downloading` and segment offsets, and the store is reopened with crash recovery enabled
- **THEN** the job transitions to `paused` while preserving its saved segment offsets and metadata

#### Scenario: Archived media IDs prevent duplicate playlist downloads
- **WHEN** a video ID is recorded in the archive table
- **THEN** duplicate checks return `True` across restarts

### Requirement: Parallel segmented HTTP Range engine with bandwidth limiting
The system SHALL support downloading HTTP resources across multiple concurrent `Range` byte segments when `Accept-Ranges: bytes` is advertised, checkpoint progress per segment, fall back cleanly to single-stream download when `Range` is unsupported, and enforce an optional shared bytes-per-second bandwidth limit.

#### Scenario: Multi-segment Range download assembles exact bytes
- **WHEN** a server supports HTTP `Range` and a file is downloaded with `max_connections=4`
- **THEN** the assembled output matches the source bytes identically and reports completion

#### Scenario: Server without Range falls back to single stream
- **WHEN** a server returns `200 OK` without `Accept-Ranges: bytes`
- **THEN** the downloader completes via a single stream without failing

#### Scenario: Category classification routes generic HTTP files
- **WHEN** a URL or filename is categorized (e.g. `.mp4`, `.opus`, `.srt`, a playlist URL, or an unrecognized file such as `.zip` or `.pdf`)
- **THEN** the system assigns a media-focused normalized category (`video`, `audio`, `subtitles`, or `playlists`), normalizing unrecognized or non-media files to `video` rather than exposing generic desktop categories (`archives`, `documents`, `programs`, `other`)

### Requirement: Safe post-queue actions and cancellation
The system SHALL support post-queue actions (`none`, `notify`, `suspend`, `hibernate`, `shutdown`) with a cancellable countdown callback and SHALL skip power actions when any job in the batch failed unless explicitly configured otherwise.

#### Scenario: Power action is skipped when a job failed
- **WHEN** `post_action="shutdown"` is evaluated with `has_failures=True` and `only_if_all_succeeded=True`
- **THEN** no shutdown command is executed

#### Scenario: Cancelled countdown aborts power action
- **WHEN** the countdown cancel callback returns `True`
- **THEN** no power command is executed

### Requirement: Local NDJSON RPC daemon
The system SHALL expose a line-delimited JSON RPC daemon over a private Unix domain socket (`0600` permissions) or explicit loopback TCP address supporting `ping`, `list_jobs`, `add_job`, `pause_job`, `resume_job`, `cancel_job`, `retry_job`, `remove_job`, `is_archived`, `get_settings`, `update_settings`, `list_categories`, `resolve_url`, and `expand_playlist`.

#### Scenario: Daemon handles queue lifecycle over Unix socket
- **WHEN** a client sends `ping`, `add_job`, `list_jobs`, `pause_job`, `resume_job`, `cancel_job`, and `remove_job` NDJSON requests
- **THEN** each response is a single JSON line with `ok: true` and updated persisted job state

#### Scenario: Unknown method returns structured error without crashing
- **WHEN** a client sends an unknown RPC method
- **THEN** the daemon responds with `ok: false` and an error message and keeps serving subsequent requests

### Requirement: IDM-style queue status views for media clients
The shared client state and UI SHALL organize downloads using IDM-style queue status views (`all`, `active`, `paused`, `completed`, `failed`) alongside media categories (`video`, `audio`, `subtitles`, `playlists`), showing live counts and allowing combined filtering with search queries.

#### Scenario: Status view filters jobs by lifecycle state
- **WHEN** a user selects the `Active` queue view
- **THEN** only jobs in `queued`, `resolving`, `downloading`, `waiting_network`, `merging`, or `verifying` states are shown

#### Scenario: Queue view and media category combine cleanly
- **WHEN** a user selects `Completed` and `Audio` together with a search query
- **THEN** only completed audio jobs matching the search query are displayed

#### Scenario: Legacy category values normalize safely
- **WHEN** the daemon returns a job with a legacy category such as `archives`, `documents`, `programs`, or `other`
- **THEN** the client normalizes it to `video` without failing
