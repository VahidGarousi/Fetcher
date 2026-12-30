# format-selection Specification

## Purpose

Lets users select either quick download presets or custom video and audio/MP3 stream pairs (including adaptive video-only + audio-only streams) and choose how outputs are saved.

## Requirements

### Requirement: Quick presets and custom adaptive stream selection
The system SHALL present quick presets for common video resolutions and MP3 bitrates as well as a custom mode allowing independent selection of a video stream and an audio stream when adaptive streams are available, supporting `quality` (codec efficiency) and `compatibility` (broad device playback) ranking profiles.

#### Scenario: Presets pair best video with best audio for high-quality targets
- **WHEN** a video provides adaptive 1080p video-only and audio-only streams
- **THEN** the `1080p` preset pairs the 1080p video stream with the preferred original non-DRC audio stream and reports their combined estimated size

#### Scenario: Quality profile prefers efficient codecs over raw bitrate
- **WHEN** a video offers both 1080p H.264 at a higher bitrate and 1080p AV1 or VP9 at a lower bitrate and the `quality` profile is selected
- **THEN** the ranking places AV1 and VP9 ahead of H.264

#### Scenario: Compatibility profile prefers widely supported SDR streams
- **WHEN** a video offers both 1080p AV1/HDR and 1080p H.264/SDR streams and the `compatibility` profile is selected
- **THEN** the ranking places H.264/SDR ahead of AV1/HDR and pairs it with AAC audio when available

#### Scenario: Original non-DRC audio is preferred by default
- **WHEN** a video provides an original English audio track alongside a dubbed or DRC audio track of equal or higher bitrate
- **THEN** default audio ranking places the original non-DRC audio track first

#### Scenario: MP3 preset selects best audio stream with target bitrate
- **WHEN** a user selects an MP3 preset (e.g., `mp3-320`)
- **THEN** the selection contains the preferred audio stream, `output_mode="audio_only"`, and `mp3_bitrate_kbps=320`

### Requirement: Output mode selection for separate streams
The system SHALL allow users selecting video + audio to choose whether to merge them into a single file (`merge`) or keep a standalone MP3 alongside the merged video (`both`), and SHALL support `audio_only` (MP3 transcode) and `audio_copy` (lossless native audio copy) when only audio is chosen.

#### Scenario: User chooses custom video, audio, and dual output
- **WHEN** a user enters custom mode and chooses a video stream, an audio stream, and output mode `both`
- **THEN** `pick_format` returns a `FormatSelection` referencing both streams with `output_mode="both"`

#### Scenario: User selects lossless native audio copy mode
- **WHEN** a user selects `audio_copy` with an Opus or M4A audio stream
- **THEN** `FormatSelection` records `output_mode="audio_copy"` and preserves the native audio stream without MP3 transcoding

### Requirement: Safe cancellation and non-TTY guard
The system SHALL refuse to prompt on non-interactive stdin unless explicitly overridden and SHALL treat `q`, `EOF`, or `Ctrl+C` as a clean cancellation.

#### Scenario: Non-TTY input raises explicit error
- **WHEN** `pick_format` runs with `is_tty=False`
- **THEN** it raises `NonInteractiveError` instead of hanging for input

#### Scenario: User cancels prompt
- **WHEN** a user enters `q` at the picker prompt
- **THEN** `pick_format` raises `SelectionCancelled`

### Requirement: Filter video streams by embedded audio presence
The system SHALL allow filtering available video streams by `all`, `with_sound` (progressive streams with embedded audio), and `video_only` (adaptive streams without embedded audio).

#### Scenario: Filtering with_sound returns only progressive streams
- **WHEN** `filter_video_formats(info, "with_sound")` is called on a video containing both progressive and video-only streams
- **THEN** only streams with `kind == "progressive"` are returned

#### Scenario: Filtering video_only returns only silent adaptive streams
- **WHEN** `filter_video_formats(info, "video_only")` is called
- **THEN** only streams with `kind == "video"` are returned

### Requirement: Skip separate audio download when video already includes sound
The system SHALL skip downloading a separate audio stream whenever a progressive (`with_sound`) video is selected, and SHALL extract MP3 directly from that video file if the user explicitly requests `both` or `audio_only` output.

#### Scenario: Selecting a progressive video disables separate audio picker in merge mode
- **WHEN** a user highlights a progressive video in `YtdlApp` while output mode is `merge`
- **THEN** the Audio / MP3 picker is disabled with an explanatory message and downloading fetches only the single progressive file

### Requirement: Format comparison summary metadata
The system SHALL expose structured comparison metadata for each format and selected pair, including codec family, dynamic range, language/original flag, playback compatibility rating, estimated combined size, and whether the output uses lossless stream copy or lossy transcoding.

#### Scenario: Stream pair reports lossless copy vs transcode status
- **WHEN** a comparison summary is computed for a `merge` or `audio_copy` selection versus an `audio_only` (MP3) selection
- **THEN** `merge` and `audio_copy` report lossless stream copy with the target container, while `audio_only` reports lossy MP3 transcoding with target bitrate
