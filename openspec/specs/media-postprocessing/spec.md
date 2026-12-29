# media-postprocessing Specification

## Purpose

Transforms downloaded adaptive video and audio streams into playable merged video files and/or metadata-tagged MP3 files using `ffmpeg` and verifies outputs via `ffprobe`.

## Requirements

### Requirement: Lossless video and audio muxing
The system SHALL mux separate video and audio files using `ffmpeg` stream copy (`-c copy`) into an `mp4` container when codecs/containers are compatible or `mkv` otherwise, writing to a temporary file and atomically replacing the destination only after verification.

#### Scenario: Separate synthetic video and audio mux into a valid playable file
- **WHEN** `mux_streams` runs with a valid video-only file and audio-only file
- **THEN** the output file contains both a video stream and an audio stream verified by `ffprobe`

### Requirement: MP3 transcoding with metadata
The system SHALL transcode an input audio stream into MP3 at the requested bitrate (`128`, `192`, or `320` kbps) and embed provided ID3 metadata (`title`, `artist`, `date`) and optional cover art.

#### Scenario: Audio converts to tagged MP3
- **WHEN** `convert_to_mp3` runs with `bitrate_kbps=192`, `title`, and `artist`
- **THEN** `ffprobe` confirms an MP3 audio stream with matching `title` and `artist` format tags

### Requirement: Safe intermediate cleanup and failure preservation
The system SHALL preserve source intermediate files when `ffmpeg` or `ffprobe` fails and SHALL support `merge`, `audio_only`, and `both` output modes.

#### Scenario: Failed post-processing preserves inputs
- **WHEN** `ffmpeg` exits non-zero
- **THEN** `PostProcessError` is raised, temporary output is removed, and the original downloaded input files remain intact
