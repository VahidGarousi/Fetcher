## MODIFIED Requirements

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

## ADDED Requirements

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
