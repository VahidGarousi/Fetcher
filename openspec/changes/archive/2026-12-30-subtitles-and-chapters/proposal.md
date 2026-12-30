# Proposal

## Why

`ytdl` currently discards `subtitles`, `automatic_captions`, and `chapters` from `yt-dlp` metadata, leaving users without transcript downloads, Persian/English subtitle support, dual-language study subtitles, or chapter markers in downloaded videos. Adding a first-class subtitle, BiDi, and chapter pipeline gives users genuine feature parity over existing thin `yt-dlp` wrappers and prepares clean data contracts for the upcoming `ytdl-daemon`, Qt Quick desktop app, and Omarchy bar plugin.

## What Changes

- **Subtitle & chapter metadata extraction**: Normalize `subtitles` (manual), `automatic_captions` (auto-generated), and `chapters` from `yt-dlp` JSON payloads onto `VideoInfo` (with safe empty tuple defaults for alternate backends and legacy callers).
- **Subtitle download, cleaning, and export (`src/ytdl/subtitles.py`)**:
  - Fetch requested subtitle track(s) preferring manual tracks over auto-captions for the same language.
  - Deduplicate rolling/overlapping YouTube auto-caption cues when converting WebVTT/JSON3 to clean SRT, VTT, or plain TXT transcripts.
  - Apply UTF-8 encoding (optional BOM for legacy Windows/TV players) and Unicode RTL BiDi isolation (`FSI`/`PDI` or `RLE`/`PDF`) for Persian (`fa`) and other RTL languages when mixed with Latin terms, URLs, or numbers.
  - Align and merge two subtitle tracks (e.g. Persian + English) into a single dual-language SRT file by timestamp overlap.
- **Container embedding in `ffmpeg` post-processing**:
  - Optional soft-muxing of one or more subtitle files into `mkv` (`srt`) or `mp4` (`mov_text`) with language metadata tags and default/forced disposition.
  - Optional chapter embedding via `ffmpeg` `ffmetadata` file when chapter timestamps are present.
  - Optional embedded thumbnail cover attachment in `mkv`/`mp4` when a thumbnail image path is provided.
- **CLI integration**: Add optional flags (`--subs`, `--sub-lang`, `--sub-format`, `--dual-subs`, `--embed-subs`, `--embed-chapters`, `--sub-bom`) to `ytdl download` while keeping default behavior unchanged when omitted.

## Capabilities

### New Capabilities

- `subtitles-and-chapters`: Extract, clean, deduplicate, align (dual-language), BiDi-format (Persian/RTL), and export subtitle/transcript tracks (SRT, VTT, TXT) and chapter metadata.

### Modified Capabilities

- `backend-providers`: Preserve normalized manual subtitles, automatic captions, and chapter entries on `VideoInfo` when provided by the extractor payload.
- `media-postprocessing`: Support optional soft-muxing of subtitle tracks with language metadata, embedding chapter metadata via `ffmetadata`, and preserving source files on failure.

## Impact

- **Affected modules**: `src/ytdl/models.py`, `src/ytdl/backends/ytdlp.py`, new `src/ytdl/subtitles.py`, `src/ytdl/media.py`, and `src/ytdl/cli.py`.
- **Tests**: New `tests/test_subtitles.py` plus additions to `tests/test_backend_ytdlp.py`, `tests/test_media.py`, and `tests/test_cli.py`.
- **Backward compatibility**: All new `VideoInfo` fields default to empty tuples `()`, and all new CLI/post-processing options are opt-in and off by default.
- **Dependencies**: Zero new third-party Python dependencies (uses standard library + existing `httpx`, `ffmpeg`, `ffprobe`).
- **Out of scope**: Daemon/SQLite queue (Slice 3), parallel segmented Range downloads/proxy/speed limiter (Slice 4), playlist UI + post-completion shutdown (Slice 5), native C++/Qt Quick app (Slice 6), and Omarchy QML bar plugin (Slice 7).
