# Proposal

## Why

Current format normalization and ranking in `ytdl` drop critical media attributes (codec family, HDR/dynamic range, audio channels, sample rate, DRC, and original vs. auto-dubbed audio flags), sort video purely by raw bitrate (`tbr_kbps`) rather than codec efficiency or playback compatibility, lose stream fidelity on resume fallback, and always transcode `audio_only` to lossy MP3 instead of supporting lossless audio stream copy. Fixing this foundation first ensures every downstream slice (subtitles, daemon queue, segmented engine, standalone Qt Quick app, and Omarchy bar plugin) selects, resumes, and muxes the exact right video and audio streams.

## What Changes

- **Rich `MediaFormat` & `StreamRef` metadata**: Preserve normalized `vcodec_family`, `acodec_family`, `dynamic_range`, `bit_depth`, `sample_rate_hz`, `channels`, `is_original_audio`, `is_drc`, and `has_drm` fields from `yt-dlp` JSON payloads (with safe defaults for older backends and existing `.ytdl.json` sidecars).
- **Resilient expired-URL fallback matching**: Update `YtDlpBackend.probe` (and other backends' fallback matching) so resume fallback preserves video `(height, fps, vcodec_family, dynamic_range)` and audio `(language, is_original_audio, acodec_family, abr_kbps)` instead of falling back to `height` alone or blindly picking `audio_formats[0]` (which can silently switch to an auto-dubbed track).
- **Profile-aware format ranking & comparison**: Add `quality` (codec efficiency: `av1 > vp9 > hevc > h264`, `opus > aac`) and `compatibility` (broad playback: `h264 > hevc > vp9 > av1`, `aac > opus`, SDR preferred) ranking profiles, prefer original non-DRC audio by default, expose compatibility ratings and codec/HDR/language badges, and compute combined size + copy-vs-transcode indicators for stream pairs.
- **Lossless audio copy mode (`audio_copy`)**: Add `audio_copy` as a supported output mode alongside `merge`, `audio_only` (MP3), and `both`, remuxing/saving the native audio stream (`opus`/`m4a`/`webm`) with `-c:a copy` and container metadata without lossy re-encoding.
- **Expanded container & CLI compatibility**: Keep `choose_mux_container` deterministic (`mp4` with `+faststart`, `webm`, or `mkv`), preserve backward compatibility with existing `FormatSelection`, `.ytdl.json`, CLI flags, TUI, and Web Studio behavior.

## Capabilities

### New Capabilities

_(None — these changes extend three existing durable capabilities rather than introducing a duplicate capability.)_

### Modified Capabilities

- `backend-providers`: Preserve extended video/audio media attributes (codec family, HDR/dynamic range, bit depth, sample rate, channels, original-audio flag, DRC flag, DRM flag) during normalization and use attribute-aware fallback matching when refreshing expired stream URLs.
- `format-selection`: Add `quality` vs `compatibility` ranking profiles, prefer original non-DRC audio tracks by default, expose codec/HDR/language/compatibility comparison metadata for format pairs, and allow selecting `audio_copy` (lossless native audio) alongside `merge`, `audio_only`, and `both`.
- `media-postprocessing`: Support lossless native audio stream-copy output (`audio_copy`) with metadata tagging and `ffprobe` verification, while keeping existing `merge`, `audio_only`, and `both` behavior intact.

## Impact

- **Affected modules**: `src/ytdl/models.py`, `src/ytdl/backends/ytdlp.py`, `src/ytdl/backends/piped.py`, `src/ytdl/backends/invidious.py`, `src/ytdl/picker.py`, `src/ytdl/media.py`, and minor integration touchpoints in `src/ytdl/cli.py` (optional `--profile` / `--audio-copy` flags).
- **Backward compatibility**: All new dataclass fields default to `None`/`False` so existing tests, alternate backends (`cobalt`), and saved `.ytdl.json` sidecars load without migration.
- **Dependencies**: No new third-party Python dependencies required (uses existing `yt-dlp`, `ffmpeg`, `ffprobe`).
- **Out of scope for this slice**: Subtitles/chapters extraction (Slice 2), Unix socket daemon + SQLite queue (Slice 3), parallel segmented Range workers/proxy/speed limit (Slice 4), playlist UI + post-completion shutdown (Slice 5), native C++/Qt Quick app (Slice 6), and Omarchy QML bar plugin (Slice 7).
