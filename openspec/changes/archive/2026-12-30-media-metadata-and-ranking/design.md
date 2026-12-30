# Design

## Context

See `proposal.md` for motivation and scope. Current `MediaFormat` / `StreamRef` live in `src/ytdl/models.py`, normalization and fallback probing live in `src/ytdl/backends/ytdlp.py` (with lighter adapters in `piped.py`, `invidious.py`, and `cobalt.py`), ranking and preset generation live in `src/ytdl/picker.py`, and `ffmpeg`/`ffprobe` post-processing lives in `src/ytdl/media.py`. All existing tests live under `tests/` (`test_backend_ytdlp.py`, `test_picker.py`, `test_media.py`, `test_alternate_backends.py`, `test_video_sound_filter.py`).

## Goals / Non-Goals

**Goals:**
- Normalize codec family, dynamic range, bit depth, sample rate, channels, original-audio status, DRC, and DRM flags without breaking older sidecars or alternate backends.
- Provide deterministic, unit-testable `quality` and `compatibility` ranking profiles plus a clean comparison summary object usable by CLI, TUI, Web Studio, and the future `ytdl-daemon` / Qt Quick UI.
- Preserve original audio language and video codec/HDR traits on expired-URL fallback.
- Support lossless `audio_copy` output alongside `merge`, `audio_only`, and `both`.

**Non-Goals:**
- No subtitle/chapter extraction (Slice 2).
- No daemon/SQLite queue, parallel segmented downloads, or Qt Quick UI changes (Slices 3–6).
- No new Python dependencies or breaking changes to existing `.ytdl.json` sidecar files.

## Decisions

1. **Additive optional fields on `MediaFormat` and `StreamRef` (all defaulted)**
   - Add: `vcodec_family: str | None = None`, `acodec_family: str | None = None`, `dynamic_range: str | None = None`, `bit_depth: int | None = None`, `sample_rate_hz: int | None = None`, `channels: int | None = None`, `is_original_audio: bool = False`, `is_drc: bool = False`, `has_drm: bool = False`.
   - Helper functions `normalize_vcodec_family(codec)` (`av01` → `av1`, `vp9`/`vp09` → `vp9`, `avc1`/`h264` → `h264`, `hev1`/`hvc1`/`h265` → `hevc`) and `normalize_acodec_family(codec)` (`opus` → `opus`, `mp4a`/`aac` → `aac`, `vorbis` → `vorbis`, `flac` → `flac`) live in `models.py` so every backend (`yt-dlp`, `piped`, `invidious`, `cobalt`) shares one canonical vocabulary.
   - `StreamRef.from_dict()` uses `.get()` with defaults so existing `.ytdl.json` files load unchanged.
   - *Alternative rejected:* Separate metadata sidecar table — unnecessary complexity before the SQLite queue exists in Slice 3.

2. **Heuristic original-audio and DRC detection in `ytdlp.py`**
   - YouTube marks original tracks via `format_note` containing `"original"` (case-insensitive) and/or higher `language_preference` (typically `> 0`, e.g., `10`). Set `is_original_audio = True` when either signal is present; if no format in a video declares original, ranking treats all tracks neutrally.
   - Mark `is_drc = True` when `format_id` ends with `-drc` or `format_note` contains `"drc"`.
   - Mark `has_drm = bool(raw.get("has_drm"))`.
   - *Rationale:* Keeps zero extra network calls and matches current `yt-dlp` JSON fields.

3. **Two explicit ranking profiles (`RankingProfile = Literal["quality", "compatibility"]`)**
   - `quality` (default for archiving/desktop):
     - Video key: `(not has_drm, height, fps, is_hdr, vcodec_rank_quality, tbr_kbps)` with `av1: 4, vp9: 3, hevc: 2, h264: 1, other: 0`.
     - Audio key: `(is_original_audio, not is_drc, acodec_rank_quality, abr_kbps, filesize)` with `flac: 4, opus: 3, aac: 2, vorbis: 1, other: 0`.
   - `compatibility` (broad device/mobile/TV playback):
     - Video key: `(not has_drm, height, fps, not is_hdr, vcodec_rank_compat, tbr_kbps)` with `h264: 4, hevc: 3, vp9: 2, av1: 1, other: 0`.
     - Audio key: `(is_original_audio, not is_drc, acodec_rank_compat, abr_kbps, filesize)` with `aac: 4, opus: 3, vorbis: 2, flac: 1, other: 0`.
   - Keep `VideoInfo.video_formats` / `audio_formats` / `progressive_formats` backward-compatible by delegating to `rank_video_formats(info, profile="quality")` and `rank_audio_formats(info, profile="quality")` (or explicit helper functions in `picker.py` / `models.py` so existing callers see smarter ordering automatically without signature breaks).

4. **Weighted attribute-aware fallback matcher (`match_fallback_format`)**
   - Shared helper in `models.py` used by `YtDlpBackend.probe`, `PipedBackend.probe`, and `InvidiousBackend.probe`.
   - Priority: exact `format_id` → video score `(same_height, same_vcodec_family, same_dynamic_range, closest_fps, closest_tbr)` → audio score `(same_language, same_is_original, not is_drc, same_acodec_family, closest_abr)`.
   - *Rationale:* Centralizes fallback logic in one tested function instead of duplicating ad-hoc `next(...)` checks across three backends.

5. **Lossless `audio_copy` via `ffmpeg -c:a copy`**
   - Extend `OutputMode = Literal["merge", "audio_only", "both", "audio_copy"]`.
   - Choose native output container: `opus` → `.opus` (or `.ogg` if ffmpeg rejects `.opus` — verify with existing system `ffmpeg` in tests!), `m4a`/`mp4`/`aac` → `.m4a`, `webm` → `.webm`.
   - Atomic temp write + `ffprobe` codec verification confirming an audio stream exists (and matches source codec family).
   - *Alternative rejected:* Copying raw downloaded bytes directly without remuxing — misses metadata tags (`title`, `artist`, `date`) and risks broken container indices.

6. **Comparison summary helper (`describe_selection`)**
   - Returns a lightweight dataclass (`SelectionSummary`) with `estimated_size_bytes`, `container`, `video_codec`, `audio_codec`, `dynamic_range`, `audio_language`, `is_original_audio`, `compatibility_stars` (`1..3`), `is_lossless_copy` (`bool`), and `processing_label` (`"stream copy"` vs `"MP3 192k transcode"`).
   - Reused directly by CLI `--json`, TUI, Web Studio, and later Slice 6 Qt Quick UI.

## Risks / Trade-offs

- [DRM-flagged formats returned by extractors] → Exclude or sort `has_drm=True` last in both ranking profiles so presets never pick unplayable streams.
- [`ffmpeg` container quirks when copying `opus` from `webm` into `.opus`] → Test with real synthetic `ffmpeg`/`ffprobe` in `tests/test_media.py`; default `opus`-in-`webm` to `.opus` only when `ffmpeg` accepts `-c:a copy` cleanly, otherwise keep `.webm` or `.ogg`.
- [YouTube omits `language_preference` on single-language videos] → Default `is_original_audio=False` cleanly so ranking degrades gracefully to `(not is_drc, acodec, abr)`.
- [Existing tests assuming raw bitrate sort] → Verify all existing tests in `tests/` pass or explicitly update only tests whose expectations relied on the old `tbr`-only bug.
