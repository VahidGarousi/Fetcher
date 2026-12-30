# Tasks

## 1. Domain Models & Extractor Normalization

- [x] 1.1 Add `SubtitleVariant`, `SubtitleTrack`, and `Chapter` dataclasses and defaulted `VideoInfo` fields (`subtitles=()`, `automatic_captions=()`, `chapters=()`) in `src/ytdl/models.py`, verifying existing model tests still pass without changes.
- [x] 1.2 Normalize `subtitles`, `automatic_captions`, and `chapters` in `normalize_ytdlp_info` (`src/ytdl/backends/ytdlp.py`) and add tests in `tests/test_backend_ytdlp.py` covering manual vs auto flags, chapter ordering, and missing keys defaulting to empty tuples.

## 2. Subtitle Cleaning, RTL BiDi, Dual-Language & Chapters Module

- [x] 2.1 Create `src/ytdl/subtitles.py` with track selection (`manual > auto`, variant priority `vtt > srt > json3 > srv3 > ttml`), WebVTT/`json3`/SRT parsing, rolling auto-caption deduplication, inline tag stripping, and SRT/VTT/TXT serialization, verified by offline unit tests in `tests/test_subtitles.py`.
- [x] 2.2 Add RTL BiDi isolation (`RLE`/`PDF` for `fa`, `ar`, `ur`, `he`, `ps` mixed lines), optional UTF-8 BOM writer, dual-language timestamp-overlap SRT merger (RTL markers applied only to RTL lines), and `ffmetadata` (`;FFMETADATA1`) chapter formatter with escaping in `src/ytdl/subtitles.py`, verified by unit tests in `tests/test_subtitles.py`.
- [x] 2.3 Add `download_subtitle_track()` using `httpx` with clean error isolation in `src/ytdl/subtitles.py` and verify mock-transport tests in `tests/test_subtitles.py`.

## 3. Container Embedding & CLI Wiring

- [x] 3.1 Add `SubtitleInput` and optional `subtitles`/`chapters` soft-muxing (`srt` for `.mkv`, `mov_text` for `.mp4`, auto-promoting `.webm` → `.mkv` when embedding subtitles, temp `ffmetadata` cleanup, source preservation on failure) to `src/ytdl/media.py`, verified by real synthetic `ffmpeg`/`ffprobe` tests in `tests/test_media.py`.
- [x] 3.2 Add opt-in CLI flags (`--subs`, `--sub-lang`, `--sub-format`, `--dual-subs`, `--embed-subs`, `--embed-chapters`, `--sub-bom`) to `ytdl download` in `src/ytdl/cli.py`, handling unavailable languages and subtitle fetch warnings gracefully without failing completed media downloads, verified by `tests/test_cli.py`.

## 4. Integration Verification

- [x] 4.1 Run the full test suite (`uv run pytest`) inside `/home/vahid/workspace/project/downloader` and confirm zero regressions.
- [x] 4.2 Run `openspec validate subtitles-and-chapters` and verify all delta specs pass validation cleanly.

## Workflow follow-up

- After implementation and review, archive the change with `openspec archive subtitles-and-chapters`.
- Proceed to Slice 3 (`daemon-and-sqlite-queue`).
