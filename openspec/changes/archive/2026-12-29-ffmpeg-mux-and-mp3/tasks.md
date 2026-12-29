# Tasks

## 1. ffmpeg Post-Processing Pipeline

- [x] 1.1 Implement `src/ytdl/media.py` with `choose_mux_container()`, `build_mux_command()`, `build_mp3_command()`, `probe_media()`, `mux_streams()`, `convert_to_mp3()`, and `process_outputs()`.
- [x] 1.2 Add unit and real synthetic `ffmpeg`/`ffprobe` end-to-end tests in `tests/test_media.py` and verify `uv run pytest && openspec validate ffmpeg-mux-and-mp3` passes.
