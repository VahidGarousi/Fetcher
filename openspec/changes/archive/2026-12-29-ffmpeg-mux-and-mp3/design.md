# Design

## Context

Uses `ffmpeg` and `ffprobe` verified by `ytdl doctor` and `OutputMode` from `picker.py`.

## Decisions

- Prefer `mp4` when video ext is `mp4` and audio ext is `m4a`/`mp4` (adding `-movflags +faststart`); fall back to `mkv` for cross-container combinations (e.g., `mp4` + `webm`/`opus`) so stream copy stays lossless and never fails on incompatible muxer codecs.
- Verify every generated artifact with `ffprobe -v error -show_entries stream=codec_type:format_tags -of json` before `os.replace`.
- Delete intermediate files in `process_outputs()` only when `cleanup_inputs=True` AND every requested output succeeded.
