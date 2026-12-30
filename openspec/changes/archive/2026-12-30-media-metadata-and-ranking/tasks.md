# Tasks

## 1. Domain Models & Attribute-Aware Fallback

- [x] 1.1 Extend `MediaFormat` and `StreamRef` in `src/ytdl/models.py` with defaulted fields (`vcodec_family`, `acodec_family`, `dynamic_range`, `bit_depth`, `sample_rate_hz`, `channels`, `is_original_audio`, `is_drc`, `has_drm`), add `normalize_vcodec_family` / `normalize_acodec_family` helpers, keep `StreamRef.from_dict()` backward-compatible with existing `.ytdl.json` sidecars, and verify unit tests covering defaults and round-trip serialization pass.
- [x] 1.2 Add the shared `match_fallback_format(formats, stream_ref)` helper in `src/ytdl/models.py` preserving video `(height, vcodec_family, dynamic_range, fps, tbr)` and audio `(language, is_original_audio, not is_drc, acodec_family, abr)`, and verify unit tests cover exact match, same-height codec/HDR tie-breaking, and original-over-dubbed audio selection.

## 2. Backend Normalization & Probe Fallback

- [x] 2.1 Update `normalize_ytdlp_info` and `YtDlpBackend.probe` in `src/ytdl/backends/ytdlp.py` to populate the extended attributes (including original-audio, DRC, and DRM heuristics) and use `match_fallback_format`, and verify `tests/test_backend_ytdlp.py` covers HDR/codec/audio attributes and fallback matching.
- [x] 2.2 Populate `vcodec_family`/`acodec_family` and switch fallback probing to `match_fallback_format` in `src/ytdl/backends/piped.py` and `src/ytdl/backends/invidious.py`, and verify `tests/test_alternate_backends.py` passes.

## 3. Profile-Aware Ranking, Comparison & Picker

- [x] 3.1 Add `RankingProfile = Literal["quality", "compatibility"]`, `rank_video_formats`, `rank_audio_formats`, and `SelectionSummary` / `describe_selection` in `src/ytdl/picker.py` (with `quality` preferring `av1 > vp9 > hevc > h264` & `opus > aac`, `compatibility` preferring `h264 > hevc > vp9 > av1` SDR & `aac > opus`, both preferring original non-DRC audio and demoting DRM), update `build_presets` and `VideoInfo` helpers to use them, and verify `tests/test_picker.py` and `tests/test_video_sound_filter.py` cover both profiles, original-vs-dub ordering, and lossless-vs-transcode comparison metadata.
- [x] 3.2 Extend `OutputMode` in `src/ytdl/picker.py` with `"audio_copy"` and wire optional `--profile` (`quality` | `compatibility`) and `--audio-copy` CLI flags in `src/ytdl/cli.py`, verifying `tests/test_cli.py` and `tests/test_picker.py` pass for both flags and default backward compatibility.

## 4. Lossless Audio Copy Post-Processing

- [x] 4.1 Add `choose_audio_container`, `build_audio_copy_command`, and `copy_audio_stream` in `src/ytdl/media.py` (using `-c:a copy`, metadata tags, atomic temp file, and `ffprobe` codec verification), wire `output_mode="audio_copy"` into `process_outputs`, and verify `tests/test_media.py` passes with real synthetic `ffmpeg`/`ffprobe` audio files (including failure cleanup and source preservation).

## 5. Integration Verification

- [x] 5.1 Run the full test suite (`uv run pytest`) inside `/home/vahid/workspace/project/downloader` and confirm all existing and new tests pass with zero regressions.
- [x] 5.2 Run `openspec validate media-metadata-and-ranking` and verify all delta specs pass validation cleanly.

## Workflow follow-up

- After implementation and review, archive the change with `openspec archive media-metadata-and-ranking`.
- Proceed to Slice 2 (`subtitles-and-chapters`).
