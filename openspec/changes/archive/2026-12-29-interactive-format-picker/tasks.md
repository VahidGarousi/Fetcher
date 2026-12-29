# Tasks

## 1. Selection Models & Presets

- [x] 1.1 Implement `src/ytdl/picker.py` with `FormatSelection`, `PresetOption`, `format_bytes()`, `select_best_video()`, `select_best_audio()`, `build_presets()`, `select_by_preset()`, and interactive `pick_format()` with non-TTY and cancellation guards.
- [x] 1.2 Add unit tests in `tests/test_picker.py` and verify `uv run pytest && openspec validate interactive-format-picker` passes.
