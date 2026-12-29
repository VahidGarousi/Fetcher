# Spec Delta

## ADDED Requirements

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
