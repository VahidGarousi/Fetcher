# Spec Delta

## ADDED Requirements

### Requirement: Lossless native audio copy output
The system SHALL support `audio_copy` output mode by remuxing the source audio stream with `ffmpeg` stream copy (`-c:a copy`) into its native compatible container (`opus`, `m4a`, or `webm`), embedding available metadata (`title`, `artist`, `date`), writing atomically via a temporary file, and verifying the audio stream with `ffprobe`.

#### Scenario: Audio stream copies losslessly with metadata
- **WHEN** `process_outputs` runs with `output_mode="audio_copy"` and a valid `m4a` or `opus` audio input
- **THEN** the output keeps the original audio codec without re-encoding (verified via `ffprobe`), contains provided metadata tags, and leaves no temporary file behind

#### Scenario: Failed audio copy preserves source file
- **WHEN** `ffmpeg` exits non-zero during `audio_copy`
- **THEN** `PostProcessError` is raised, the temporary output is removed, and the original downloaded input file remains intact
