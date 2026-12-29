# Proposal

## Why

Adaptive high-quality YouTube downloads deliver separate video-only and audio-only files, and users often want either a single playable merged video, a tagged MP3 file, or both. Post-processing with `ffmpeg`/`ffprobe` completes the core download pipeline safely without destroying intermediate files if conversion fails.

## What Changes

- Add `src/ytdl/media.py` implementing container compatibility selection, lossless `ffmpeg` stream-copy muxing (`mux_streams`), MP3 encoding with ID3 metadata and optional cover art (`convert_to_mp3`), `ffprobe` output verification, and `process_outputs` supporting `merge`, `audio_only`, and `both`.
- Preserve intermediate input files whenever `ffmpeg` or `ffprobe` fails.
- Add unit and real synthetic-media `ffmpeg`/`ffprobe` end-to-end tests in `tests/test_media.py`.

## Capabilities

### New Capabilities

- `media-postprocessing`: Lossless DASH stream muxing, selectable-bitrate MP3 transcoding with metadata/thumbnail embedding, dual output (`merge` + standalone MP3), `ffprobe` verification, and safe intermediate retention on failure.

### Modified Capabilities

<!-- None. -->

## Impact

- Adds `src/ytdl/media.py` and `tests/test_media.py`.
- Uses system `ffmpeg` and `ffprobe` (no new Python dependencies).
- Corresponds 1-to-1 with GitHub Issue #5 (`[5/9] ffmpeg-mux-and-mp3`).
