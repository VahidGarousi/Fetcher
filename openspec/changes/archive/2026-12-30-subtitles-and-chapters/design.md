# Design

## Context

See `proposal.md` for motivation and scope. Slice 1 (`media-metadata-and-ranking`) established canonical `MediaFormat`/`StreamRef` normalization in `src/ytdl/models.py` and atomic `ffmpeg`/`ffprobe` post-processing in `src/ytdl/media.py`. `src/ytdl/backends/ytdlp.py` currently ignores `subtitles`, `automatic_captions`, and `chapters` from `yt-dlp --dump-single-json`.

## Goals / Non-Goals

**Goals:**
- Keep subtitle parsing, deduplication, BiDi isolation, dual-language alignment, and `ffmetadata` generation in one pure, dependency-free module (`src/ytdl/subtitles.py`) that is trivial to unit-test offline.
- Preserve Persian (`fa`) and RTL readability across modern (`mpv`, VLC, Omaview) and legacy (Windows/TV) players.
- Embed subtitles and chapters cleanly without re-encoding video or audio (`-c:v copy -c:a copy`).

**Non-Goals:**
- No burned-in (hardcoded) subtitle rendering (requires full video re-encode; out of scope).
- No machine translation API integration.
- No daemon/Qt UI changes (Slices 3 & 6).

## Decisions

1. **Frozen dataclasses on `models.py` / `VideoInfo`**
   - Add `SubtitleVariant(ext: str, url: str, name: str | None = None)`, `SubtitleTrack(lang: str, is_auto: bool, variants: tuple[SubtitleVariant, ...], name: str | None = None)`, and `Chapter(start_seconds: float, end_seconds: float, title: str)`.
   - Add `subtitles: tuple[SubtitleTrack, ...] = ()`, `automatic_captions: tuple[SubtitleTrack, ...] = ()`, and `chapters: tuple[Chapter, ...] = ()` to `VideoInfo`.
   - *Rationale:* All existing `VideoInfo(...)` call sites stay untouched.

2. **Format download priority & pure-Python conversion (`src/ytdl/subtitles.py`)**
   - Preferred variant order: `vtt` → `srt` → `json3` → `srv3` → `ttml` (since `vtt`/`srt` require zero extra XML libraries and `json3` parses cleanly with stdlib `json`).
   - Rolling auto-caption deduplication: strip inline `<...>` tags, collapse whitespace, drop zero-length/empty cues, and remove repeated prefix lines carried over from the immediately preceding cue (classic YouTube rolling two-line caption artifact).
   - Output formats: `srt`, `vtt`, `txt`.

3. **RTL BiDi strategy (`RTL_LANGS = {"fa", "ar", "ur", "he", "ps"}`)**
   - For RTL tracks, wrap each cue line containing ASCII letters/digits/punctuation with `U+202B` (RLE) ... `U+202C` (PDF) — chosen over `FSI`/`PDI` by default because older TV/desktop players (`libass`, older VLC/MX Player) honor RLE/PDF reliably, while keeping UTF-8 encoding and optional `bom=True` (`\ufeff`).
   - In dual-language SRT alignment, only apply RTL markers to the RTL line(s), never to the LTR line, so mixed Persian + English cues render cleanly in both directions.

4. **Dual-language alignment**
   - For each primary cue `[p_start, p_end]`, find all secondary cues overlapping `[p_start, p_end]` (with overlap >= 20% of the shorter cue or midpoint fallback), join their text on the bottom line beneath the primary line, preserving the primary cue's timestamps.

5. **Container subtitle muxing in `src/ytdl/media.py`**
   - Add `SubtitleInput(path: Path, lang: str, title: str | None = None, is_default: bool = False)` and extend `mux_streams` with optional `subtitles: Sequence[SubtitleInput] = ()` and `chapters: Sequence[Chapter] = ()`.
   - Subtitle codec: `srt` for `.mkv`, `mov_text` for `.mp4`. For `.webm`, skip embedding subtitles (WebM only permits WebVTT and we surface an explicit error or fallback container to `.mkv` when subtitles are requested!).
   - **Rule:** If `subtitles` are provided and `choose_mux_container` would pick `webm`, promote the container to `mkv` automatically in `process_outputs` so SRT soft-muxing always succeeds losslessly.
   - Generate `ffmetadata` into a temporary file, pass `-i <meta> -map_metadata <idx>` (and `-map_chapters <idx>`), and delete the temp metadata file in a `finally:` block.

6. **CLI opt-in flags (`src/ytdl/cli.py`)**
   - `--subs` (download sidecar subtitles)
   - `--sub-lang` (comma-separated, e.g. `fa,en`, default `en` when `--subs` passed)
   - `--sub-format` (`srt` | `vtt` | `txt`, default `srt`)
   - `--dual-subs` (merge first two selected languages into `<stem>.<l1>+<l2>.srt`)
   - `--embed-subs` (soft-mux downloaded SRT into output video; promotes `webm` → `mkv`)
   - `--embed-chapters` (embed `VideoInfo.chapters` via `ffmetadata`)
   - `--sub-bom` (write UTF-8 BOM for legacy players)

## Risks / Trade-offs

- [MP4 `mov_text` drops Unicode BiDi control characters in some players] → Recommend `mkv` for embedded Persian/dual subtitles in docs and CLI help; still allow `mp4` `mov_text` when requested.
- [Rolling auto-caption variations across YouTube videos] → Unit-test with realistic multi-line overlapping WebVTT and `json3` fixtures.
- [Subtitle CDN rate-limiting or HTTP 403] → Isolate subtitle download failures so a missing subtitle logs a warning without destroying a completed video/audio download.
