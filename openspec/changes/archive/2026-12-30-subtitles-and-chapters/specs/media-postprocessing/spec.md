# Spec Delta

## ADDED Requirements

### Requirement: Optional subtitle soft-muxing and chapter embedding
The system SHALL allow `mux_streams` and `process_outputs` to optionally soft-mux one or more subtitle files (with language metadata tags) into `mkv` (`srt`) or `mp4` (`mov_text`) and embed chapter metadata via an `ffmetadata` file, preserving all input files and leaving no temp file behind if `ffmpeg` or `ffprobe` fails.

#### Scenario: Subtitle track and chapters embed into merged MKV/MP4
- **WHEN** `mux_streams` runs with a valid video, audio, SRT subtitle track (`lang="fa"`), and chapter list
- **THEN** `ffprobe` verifies the output contains video, audio, subtitle (tagged `fa`), and chapter streams/entries

#### Scenario: Failed subtitle mux preserves all inputs
- **WHEN** `ffmpeg` exits non-zero while embedding subtitles or chapters
- **THEN** `PostProcessError` is raised, temporary output and generated metadata files are cleaned up, and original video, audio, and subtitle files remain intact
