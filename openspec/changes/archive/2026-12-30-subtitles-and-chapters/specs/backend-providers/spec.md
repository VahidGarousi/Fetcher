# Spec Delta

## ADDED Requirements

### Requirement: Normalized subtitle tracks and chapter metadata
The system SHALL normalize manual subtitles (`subtitles`), automatic captions (`automatic_captions`), and video chapters (`chapters`) from `yt-dlp` payloads onto `VideoInfo`, defaulting to empty tuples when a backend does not provide them.

#### Scenario: Subtitles, auto-captions, and chapters are normalized from yt-dlp JSON
- **WHEN** a `yt-dlp` JSON payload includes `subtitles`, `automatic_captions`, and `chapters`
- **THEN** `VideoInfo` exposes structured subtitle tracks marked `is_auto=False` (manual) vs `is_auto=True` (auto-caption) and ordered chapter entries with `start_seconds`, `end_seconds`, and `title`

#### Scenario: Missing subtitle or chapter keys default cleanly
- **WHEN** a payload omits `subtitles`, `automatic_captions`, or `chapters`
- **THEN** `VideoInfo` sets the corresponding fields to empty tuples without raising
