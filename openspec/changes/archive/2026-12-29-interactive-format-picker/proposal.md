# Proposal

## Why

High-quality YouTube videos (1080p, 1440p, 4K) are served as separate video-only and audio-only streams. Users need a clear terminal picker to choose either a quick preset (e.g., Best quality, 1080p, MP3 320k) or independently pick video and audio streams and decide whether to merge them or keep a standalone MP3 as well.

## What Changes

- Add `src/ytdl/picker.py` implementing format filtering/sorting helpers, preset generation, `FormatSelection`, human-readable size formatting, and interactive Rich terminal selection (`pick_format()`).
- Add non-TTY guard (`NonInteractiveError`) and clean cancellation (`SelectionCancelled`).
- Add unit tests in `tests/test_picker.py`.

## Capabilities

### New Capabilities

- `format-selection`: Preset generation, adaptive video+audio pairing with combined size estimates, output mode selection (`merge`, `audio_only`, `both`), cancellation handling, and non-TTY guard.

### Modified Capabilities

<!-- None. -->

## Impact

- Adds `src/ytdl/picker.py` and `tests/test_picker.py`.
- Reuses `rich` (no extra runtime dependencies).
- Corresponds 1-to-1 with GitHub Issue #3 (`[3/9] interactive-format-picker`).
