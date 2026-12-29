# downloader

A fast, resumable terminal GUI (`ytdl`) and scriptable CLI for downloading YouTube videos and audio (including MP3 and separate high-quality adaptive video/audio streams) with multi-backend speed racing and automatic fallback.

## Quickstart (Full-Screen Terminal GUI)

```bash
uv sync
uv run ytdl                       # launch full-screen studio (mouse + arrow keys)
uv run ytdl tui "YOUTUBE_URL"     # open studio and pre-fetch a URL
```

In the studio you pick **Video quality** and **Audio / MP3 quality** side by side in a single step, choose **Merge into 1 video**, **Merge + keep MP3**, or **MP3 only**, and watch both download concurrently before `ffmpeg` merges them automatically.

## YouTube Sign-In (Cookies)

If YouTube asks to sign in (`Sign in to confirm you're not a bot`), use the built-in **Sign In** modal in the TUI (press `a`), or configure cookies from the CLI:

```bash
uv run ytdl auth                          # show detected browsers & current auth
uv run ytdl auth --browser firefox        # use your signed-in browser session
uv run ytdl auth --open                   # open YouTube + cookie guide in browser
uv run ytdl auth --cookies /path/to/cookies.txt
uv run ytdl auth --clear
```

## Scriptable CLI Commands

```bash
uv run ytdl download "URL" --quality 1080p --merge
uv run ytdl download "URL" --quality 1080p --separate   # merged video + standalone MP3
uv run ytdl download "URL" --mp3 --audio-bitrate 320
uv run ytdl download "URL" --quality best --cookies-from-browser firefox --show-race --json
uv run ytdl download "PLAYLIST_URL" --playlist-start 1 --playlist-end 5 --mp3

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
cookies_from_browser = "firefox"
```
