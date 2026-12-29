# ytdl

[![CI](https://github.com/VahidGarousi/downloader/actions/workflows/ci.yml/badge.svg)](https://github.com/VahidGarousi/downloader/actions/workflows/ci.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

A fast, resumable YouTube video & MP3 downloader featuring a **local Light & Dark Web Studio**, a **full-screen Textual TUI**, and a **scriptable CLI** — powered by multi-backend speed racing, chunked HTTP `Range` downloads, and lossless `ffmpeg` muxing.

---

## Features

- **3 interfaces, one engine:** Local browser Web Studio (`ytdl` / `ytdl web`), full-screen terminal UI (`ytdl tui`), and automation-friendly CLI (`ytdl download`).
- **Organized downloads by default:** Saves every download into its own folder inside `~/Downloads/<title> [<id>]/` so merged videos, MP3s, `.part` files, and `.ytdl.json` sidecars never clutter your folder.
- **Resumable & faster transfers:** Chunked HTTP `Range` downloads with clean pause/resume, expired signed-URL refresh, and subfolder-aware incomplete job discovery.
- **Multi-backend speed racing & fallback:** Uses `yt-dlp` direct clients by default and can optionally race Cobalt, Piped, and Invidious instances with mid-download fallback.
- **Smart quality picking:** Separate **`All`**, **`With sound`**, and **`Video only`** filters, skipping redundant audio downloads when a progressive stream is selected.
- **Lossless muxing & tagged MP3:** Stream-copies video + audio into `.mp4`, `.webm`, or `.mkv` without re-encoding, or transcodes audio to 128/192/320 kbps MP3 verified with `ffprobe`.
- **Local-first & private:** Web Studio binds strictly to `127.0.0.1` with zero external CDN requests and never exposes `cookies.txt` contents to the UI.

---

## Prerequisites

- **Python 3.11+** and [uv](https://docs.astral.sh/uv/)
- **`yt-dlp`**, **`ffmpeg`**, and **`ffprobe`** on `PATH`
- Optional: **`node`** (helps `yt-dlp` solve JS player challenges)

Verify your setup anytime with:

```bash
uv run ytdl doctor
```

---

## Quick Start

### 1. Local Web Studio (recommended)

```bash
git clone https://github.com/VahidGarousi/downloader.git
cd downloader
uv sync
uv run ytdl
```

Your default browser opens automatically to `http://127.0.0.1:<port>`.

```bash
uv run ytdl web --browser firefox              # open in a specific browser
uv run ytdl web --browser chrome
uv run ytdl "https://www.youtube.com/watch?v=VIDEO_ID"   # prefill & fetch immediately
```

Inside the Web Studio:
1. Paste a YouTube URL and click **Fetch Formats**.
2. Pick a **Video Quality** (`With sound` for ready-to-play streams, `Video only` for 1080p/4K pairs) and/or **Audio / MP3**.
3. Choose **Merge video**, **Merge + MP3**, or **MP3 only**, and click **Download Now**.
4. Pause/resume live jobs anytime or click **Open Folder** on a completed item to jump straight to its subfolder.

Use the **Dark / Light** toggle in the header to switch themes.

### 2. Full-Screen Terminal UI (TUI)

```bash
uv run ytdl tui
uv run ytdl tui "https://www.youtube.com/watch?v=VIDEO_ID"
```

### 3. Power-User CLI

```bash
uv run ytdl download "URL" --quality 1080p --merge       # single merged video
uv run ytdl download "URL" --quality 1080p --separate    # merged video + standalone MP3
uv run ytdl download "URL" --mp3 --audio-bitrate 320     # MP3 only
uv run ytdl download "PLAYLIST_URL" --playlist-start 1 --playlist-end 5
uv run ytdl download "URL" --output ~/Videos --json      # scriptable JSON output
uv run ytdl resume                                       # resume paused downloads
uv run ytdl history                                      # view download history
uv run ytdl auth                                         # configure cookies/auth
uv run ytdl config show                                  # inspect effective config
```

---

## Output Layout & Configuration

By default, downloads are saved under `~/Downloads` (or `$XDG_DOWNLOAD_DIR` if set):

```text
~/Downloads/
└── My Video Title [dQw4w9WgXcQ]/
    ├── My Video Title [dQw4w9WgXcQ].mkv    # or .mp4 / .webm (lossless mux)
    └── My Video Title [dQw4w9WgXcQ].mp3    # when "Merge + MP3" or "MP3 only" is selected
```

Persistent settings live in `~/.config/ytdl/config.toml` (override with `YTDL_CONFIG_DIR` or `XDG_CONFIG_HOME`):

```bash
uv run ytdl config path
uv run ytdl config show
uv run ytdl config edit
```

Download history and logs live in `~/.local/state/ytdl/` (override with `YTDL_STATE_DIR` or `XDG_STATE_HOME`).

### Authentication (when YouTube asks you to sign in)

Open **Sign In / Settings** in the Web Studio (or run `uv run ytdl auth`):
- **Browser cookies:** use a signed-in browser (e.g. `ytdl auth --browser firefox`).
- **Cookie file:** point to a Netscape-format `cookies.txt` (`ytdl auth --cookies /path/to/cookies.txt`).
- **Alternate API instances:** add Cobalt, Piped, or Invidious URLs if you prefer not to use cookies.

---

## Architecture

```mermaid
flowchart LR
    UI["Web Studio / TUI / CLI"] --> Studio["Orchestrator"]
    Studio --> Race["Backend Racer"]
    Race --> Backends["yt-dlp / Cobalt / Piped / Invidious"]
    Studio --> DL["Resumable Chunked Downloader"]
    DL --> State[".part + .ytdl.json"]
    DL --> Media["ffmpeg / ffprobe"]
    Media --> Out["~/Downloads/<title> [<id>]/"]
```

---

## Development

```bash
uv sync --dev
uv run pytest
```

See [CONTRIBUTING.md](CONTRIBUTING.md) for guidelines, [CHANGELOG.md](CHANGELOG.md) for release notes, [ROADMAP.md](ROADMAP.md) for the OpenSpec design history, and [SECURITY.md](SECURITY.md) for vulnerability reporting and privacy details.

---

## Disclaimer

This tool is intended for downloading content you own or have permission to download, and for personal/archival use in accordance with applicable laws and platform terms of service.

## License

[MIT](LICENSE) © 2026 Vahid Garousi
