# Tasks

## 1. Filtering & Auto-Skip Audio Logic

- [x] 1.1 Add `VideoFilter` and `filter_video_formats()` to `src/ytdl/picker.py`.
- [x] 1.2 Add `All` / `With sound` / `Video only` filter buttons, clear tags, audio panel auto-disable, and skip-redundant-audio logic in `src/ytdl/tui.py`.
- [x] 1.3 Add unit and Textual Pilot tests in `tests/test_video_sound_filter.py` and verify `uv run pytest && openspec validate video-sound-filter`.
