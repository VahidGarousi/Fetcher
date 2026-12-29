# backend-providers Specification

## Purpose

Defines the pluggable backend provider contract, normalized video/audio format models, and `yt-dlp` direct extraction behavior shared by format selection, downloading, and multi-backend racing.

## Requirements

### Requirement: Normalized media metadata and stream classification
The system SHALL normalize resolved media responses into structured video metadata containing separate classifications for video-only (adaptive), audio-only (adaptive), and progressive (combined) streams.

#### Scenario: Adaptive and progressive formats are separated accurately
- **WHEN** a `yt-dlp` JSON payload contains video-only, audio-only, and combined audio+video entries
- **THEN** each entry is classified as `video`, `audio`, or `progressive` with resolution, fps, codec, bitrate, filesize, language, and HTTP headers preserved when available

#### Scenario: Storyboard and non-media entries are excluded
- **WHEN** a payload contains storyboard or missing-URL format entries
- **THEN** those entries are excluded from the normalized format list

### Requirement: Multi-client yt-dlp extraction strategy
The system SHALL allow configuring the `yt-dlp` backend with a player client strategy (`default`, `web`, `ios`, `android`, `tv`) passed cleanly to `yt-dlp`.

#### Scenario: Explicit player client is forwarded
- **WHEN** `YtDlpBackend` is initialized with `player_client="ios"`
- **THEN** the invoked `yt-dlp` command includes `--extractor-args youtube:player_client=ios`

#### Scenario: Stream URL lookup resolves current signed URL
- **WHEN** `get_stream_url(url, format_id)` is called on a backend
- **THEN** the backend returns a `ResolvedStream` carrying the fresh URL, headers, filesize, container extension, and backend identity

### Requirement: Typed backend error taxonomy
The system SHALL map raw extractor failures into typed exceptions distinguishing unavailable videos, geo-blocks, rate limits, expired URLs, timeouts, and unsupported URLs.

#### Scenario: Common yt-dlp failures map to specific error classes
- **WHEN** `yt-dlp` exits non-zero with error text matching unavailable, geo-restricted, HTTP 429, HTTP 403/410, timeout, or unsupported URL messages
- **THEN** the backend raises the corresponding typed `BackendError` subclass
