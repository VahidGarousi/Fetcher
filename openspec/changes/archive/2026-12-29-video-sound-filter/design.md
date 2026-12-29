# Design

## Decisions

- Keep filtering pure in `picker.py` (`filter_video_formats(info, mode)`) so CLI and TUI share identical behavior.
- In `YtdlApp`, track `self._video_filter: VideoFilter = "all"` and recompute `#video-list` on filter button press without re-fetching metadata.
- Track `self._sync_audio_panel_state()` whenever the highlighted/selected video OR output mode changes:
  - If `selected_video.kind == "progressive"` and `mode == "merge"`: disable `#audio-list`, show `"Included in video — no extra audio download."`
  - If `selected_video.kind == "progressive"` and `mode == "both"`: disable `#audio-list`, show `"MP3 will be extracted from this video (no extra download)."`
  - Otherwise: enable `#audio-list` normally.
- In `_download_worker()`: NEVER submit `_dl_audio` when `selected_video is not None and selected_video.kind == "progressive"`! `process_outputs()` already extracts MP3 directly from `progressive_path` for `both` and `audio_only`.
