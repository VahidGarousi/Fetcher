# Proposal

## Why

Some video formats (progressive streams) already contain embedded audio, whereas high-resolution DASH streams are video-only and require a separate audio download plus muxing. Users should be able to filter between videos with sound and videos without sound, and when a video with sound is chosen, `ytdl` must not waste bandwidth downloading a separate audio track.

## What Changes

- Add `VideoFilter` (`"all"`, `"with_sound"`, `"video_only"`) and `filter_video_formats()` in `src/ytdl/picker.py`.
- Add filter buttons (`All`, `With sound`, `Video only`) above the Video Quality list in `src/ytdl/tui.py`.
- Label rows clearly as `with sound` (progressive) vs. `no sound` (video-only).
- Disable the separate Audio / MP3 picker and show a clear explanation whenever a video with sound is selected in `Merge video` mode (and skip downloading a separate audio stream completely in `_download_worker()` — extracting MP3 directly from the progressive file if `Merge + MP3` or `MP3 only` is chosen).
- Add unit and Textual Pilot tests in `tests/test_video_sound_filter.py`.

## Capabilities

### Modified Capabilities

- `format-selection`: Filter video streams by embedded audio presence (`all`, `with_sound`, `video_only`) and skip redundant separate audio downloads when a progressive video is chosen.
- `tui-studio`: In-panel sound filter toggles and automatic Audio/MP3 picker disabling when a combined (with-sound) video is selected.

## Impact

- Updates `src/ytdl/picker.py` and `src/ytdl/tui.py`.
- Adds `tests/test_video_sound_filter.py`.
