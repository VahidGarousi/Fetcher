# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- Default output directory set to `~/Downloads` (respects `XDG_DOWNLOAD_DIR`).
- Per-download subfolders (`<output_dir>/<title> [<id>]/<title> [<id>].*`) across Web Studio, CLI, and TUI so merged media, MP3s, `.part`, and `.ytdl.json` sidecars stay grouped together.
- Subfolder-aware resume discovery in `list_incomplete_states()` (scans root and direct subfolders).
- Job-specific `Open Folder` button and relative `<folder>/<file>` completion message in Web Studio.
- Open-source repository files: MIT `LICENSE`, GitHub Actions CI matrix (Python 3.11–3.13 + `ffmpeg`), `CONTRIBUTING.md`, `SECURITY.md`, issue forms, PR template, and updated `README.md`.

## [0.1.0] - 2026-12-29

### Added
- Local Light & Dark Web Studio (`ytdl` / `ytdl web`) bound to `127.0.0.1` with live video/audio progress bars, pause/resume controls, format filters (`All`, `With sound`, `Video only`), settings modal, and history tab.
- Full-screen Textual TUI (`ytdl tui`) with responsive layout, fetch shimmer, video sound filters, and auth setup modal.
- Power-user Typer CLI (`ytdl download`, `resume`, `history`, `auth`, `config`, `doctor`) with playlist ranges and `--json` output.
- Resumable HTTP `Range` + chunked download engine with `.part` files, `.ytdl.json` sidecar state, and expired URL refresh.
- Multi-backend provider interface (`yt-dlp` direct clients plus optional Cobalt, Piped, and Invidious instances) with parallel speed racing and mid-download fallback.
- Lossless `ffmpeg` stream-copy muxing (`.mp4` / `.webm` / `.mkv`) and tagged MP3 transcoding with `ffprobe` verification.
- Prefetched stream URL reuse to avoid redundant backend racing during download startup.
