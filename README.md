# downloader

A fast, resumable terminal CLI (`ytdl`) for downloading YouTube videos and audio (including MP3 and separate high-quality adaptive video/audio streams) with multi-backend speed racing and automatic fallback.

## Quickstart

Install dependencies with [`uv`](https://docs.astral.sh/uv/) and verify your local toolchain:

```bash
uv sync
uv run ytdl --help
uv run ytdl --version
uv run ytdl doctor
uv run ytdl doctor --json | jq .
```

### Environment Variables

- `YTDL_CONFIG_DIR` — overrides config directory (default: `$XDG_CONFIG_HOME/ytdl` or `~/.config/ytdl`)
- `YTDL_STATE_DIR` — overrides state directory (default: `$XDG_STATE_HOME/ytdl` or `~/.local/state/ytdl`; logs live under `<state_dir>/logs`)

## Local Toolchain

Required tools checked by `ytdl doctor`:

- `yt-dlp`
- `ffmpeg`
- `ffprobe`

Optional tools:

- `node` (JavaScript signature challenges)
- `aria2c` (optional accelerated downloads)

## Workflow (OpenSpec-Driven)

Each task on the [ROADMAP.md](ROADMAP.md) corresponds 1-to-1 with a GitHub Issue and an OpenSpec change:

1. Pick the next unblocked issue from [ROADMAP.md](ROADMAP.md).
2. Create its OpenSpec change proposal using `/openspec-propose <change-slug>` (or `openspec new change <change-slug>`).
3. Implement and verify the change with `/openspec-apply-change`.
4. Archive the completed change with `/openspec-archive-change` and close the matching GitHub Issue.
