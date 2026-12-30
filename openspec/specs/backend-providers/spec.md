# backend-providers Specification

## Purpose

Defines the pluggable backend provider contract, normalized video/audio format models, and `yt-dlp` direct extraction behavior shared by format selection, downloading, and multi-backend racing.

## Requirements

### Requirement: Normalized media metadata and stream classification
The system SHALL normalize resolved media responses into structured video metadata containing separate classifications for video-only (adaptive), audio-only (adaptive), and progressive (combined) streams, preserving extended media attributes (codec family, dynamic range, bit depth, sample rate, channels, original-audio flag, dynamic range compression flag, and DRM flag) whenever provided by the backend.

#### Scenario: Adaptive and progressive formats are separated accurately
- **WHEN** a `yt-dlp` JSON payload contains video-only, audio-only, and combined audio+video entries
- **THEN** each entry is classified as `video`, `audio`, or `progressive` with resolution, fps, codec, bitrate, filesize, language, and HTTP headers preserved when available

#### Scenario: Extended video and audio attributes are normalized
- **WHEN** a `yt-dlp` payload includes codecs (`av01.*`, `vp9`/`vp09.*`, `avc1.*`, `hev1`/`hvc1.*`, `opus`, `mp4a.*`), `dynamic_range` (`HDR10`/`HLG`/`SDR`), `asr`, `audio_channels`, `language_preference`/`format_note` indicating original vs dubbed audio, `drc`, or `has_drm`
- **THEN** normalization populates the corresponding structured fields with safe defaults (`None`/`False`) when omitted by a backend

#### Scenario: Storyboard and non-media entries are excluded
- **WHEN** a payload contains storyboard or missing-URL format entries
- **THEN** those entries are excluded from the normalized format list

### Requirement: Multi-client yt-dlp extraction strategy
The system SHALL allow configuring the `yt-dlp` backend with a player client strategy (`default`, `web`, `ios`, `android`, `tv`) passed cleanly to `yt-dlp`, and SHALL use attribute-aware fallback matching when a requested `format_id` is absent during stream URL refresh or probing.

#### Scenario: Explicit player client is forwarded
- **WHEN** `YtDlpBackend` is initialized with `player_client="ios"`
- **THEN** the invoked `yt-dlp` command includes `--extractor-args youtube:player_client=ios`

#### Scenario: Stream URL lookup resolves current signed URL
- **WHEN** `get_stream_url(url, format_id)` is called on a backend
- **THEN** the backend returns a `ResolvedStream` carrying the fresh URL, headers, filesize, container extension, and backend identity

#### Scenario: Fallback matching preserves video codec, fps, and dynamic range
- **WHEN** `probe` is given a video `StreamRef` whose exact `format_id` is unavailable and multiple streams share the same height
- **THEN** fallback selects the closest stream matching height, fps, codec family, and dynamic range rather than picking an arbitrary format at that height

#### Scenario: Fallback matching preserves original audio language over dubbed tracks
- **WHEN** `probe` is given an audio `StreamRef` whose exact `format_id` is unavailable and both an original track and a higher-bitrate auto-dubbed track exist
- **THEN** fallback prioritizes matching language and original-audio status (non-DRC) before falling back to bitrate

### Requirement: Typed backend error taxonomy
The system SHALL map raw extractor failures into typed exceptions distinguishing unavailable videos, geo-blocks, rate limits, expired URLs, timeouts, and unsupported URLs.

#### Scenario: Common yt-dlp failures map to specific error classes
- **WHEN** `yt-dlp` exits non-zero with error text matching unavailable, geo-restricted, HTTP 429, HTTP 403/410, timeout, or unsupported URL messages
- **THEN** the backend raises the corresponding typed `BackendError` subclass

### Requirement: Normalized subtitle tracks and chapter metadata
The system SHALL normalize manual subtitles (`subtitles`), automatic captions (`automatic_captions`), and video chapters (`chapters`) from `yt-dlp` payloads onto `VideoInfo`, defaulting to empty tuples when a backend does not provide them.

#### Scenario: Subtitles, auto-captions, and chapters are normalized from yt-dlp JSON
- **WHEN** a `yt-dlp` JSON payload includes `subtitles`, `automatic_captions`, and `chapters`
- **THEN** `VideoInfo` exposes structured subtitle tracks marked `is_auto=False` (manual) vs `is_auto=True` (auto-caption) and ordered chapter entries with `start_seconds`, `end_seconds`, and `title`

#### Scenario: Missing subtitle or chapter keys default cleanly
- **WHEN** a payload omits `subtitles`, `automatic_captions`, or `chapters`
- **THEN** `VideoInfo` sets the corresponding fields to empty tuples without raising
