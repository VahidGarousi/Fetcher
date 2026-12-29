# downloader

A fast, resumable terminal CLI (`ytdl`) for downloading YouTube videos and audio (including MP3 and separate high-quality adaptive video/audio streams) with multi-backend speed racing and automatic fallback.

## Quickstart

```bash
uv sync
uv run ytdl --help
uv run ytdl --version
uv run ytdl doctor
```

## Commands

```bash
# Interactive format picker (presets or separate video + audio streams, merge/both/MP3)
uv run ytdl download "https://www.youtube.com/watch?v=VIDEO_ID"

# Non-interactive high-quality MP4 or MP3
uv run ytdl download "URL" --quality 1080p --merge
uv run ytdl download "URL" --quality 1080p --separate   # merged video + standalone MP3
uv run ytdl download "URL" --mp3 --audio-bitrate 320

# Show backend race table or emit JSON for scripts
uv run ytdl download "URL" --quality best --show-race --json

# Playlists with range slicing and failure isolation
uv run ytdl download "PLAYLIST_URL" --playlist-start 1 --playlist-end 5 --mp3

# Resume incomplete downloads, inspect history, or check dependencies
uv run ytdl resume
uv run ytdl history
uv run ytdl config path
uv run ytdl config show
uv run ytdl config edit
uv run ytdl doctor --json | jq .
```

## Configuration (`config.toml`)

Stored at `$YTDL_CONFIG_DIR/config.toml` (defaults to `$XDG_CONFIG_HOME/ytdl/config.toml` or `~/.config/ytdl/config.toml`):

```toml
output_dir = "/path/to/downloads"
filename_template = "{title} [{id}]"
default_quality = "best"
default_mp3_bitrate = 192
default_output_mode = "merge"
ytdlp_clients = ["default", "ios"]
cobalt_instances = []
piped_instances = []
invidious_instances = []
race_timeout = 6.0
no_race = false
```

### Environment Variables

- `YTDL_CONFIG_DIR` — overrides config directory
- `YTDL_STATE_DIR` — overrides state directory (history ledger & logs live under `<state_dir>`)

## Local Toolchain

Required tools checked by `ytdl doctor`: `yt-dlp`, `ffmpeg`, `ffprobe`.
Optional tools: `node` (JavaScript signature challenges), `aria2c`.

## OpenSpec History

All 9 roadmap changes from [ROADMAP.md](ROADMAP.md) are archived under `openspec/changes/archive/` with durable specs in `openspec/specs/`.
