# Contributing to ytdl

Thanks for your interest in contributing to **ytdl**!

## Development Setup

### Prerequisites
- Python **3.11+**
- [uv](https://docs.astral.sh/uv/) for dependency management
- `ffmpeg` and `ffprobe` (used by post-processing and integration tests)
- `yt-dlp` (optional `node` improves JS challenge handling)

### Clone & install

```bash
git clone https://github.com/VahidGarousi/Fetchly.git
cd downloader
uv sync --dev
```

Check your local environment:

```bash
uv run ytdl doctor
```

## Running Tests

```bash
uv run pytest
```

All tests should pass without requiring live YouTube network access. Media tests in `tests/test_media.py` generate small synthetic fixtures and run automatically when `ffmpeg` and `ffprobe` are installed.

## Making Changes

1. Create a focused branch from `main` (for example `feat/...`, `fix/...`, `docs/...`, or `chore/...`).
2. Keep changes small and add or update unit tests for new behavior.
3. Never commit downloaded media files (`*.mkv`, `*.mp4`, `*.webm`, `*.mp3`, `*.m4a`), `.part` / `.ytdl.json` sidecars, or `cookies*.txt` files.
4. Use [Conventional Commits](https://www.conventionalcommits.org/) for commit messages (`feat:`, `fix:`, `docs:`, `chore:`, `test:`).
5. Open a Pull Request against `main` and fill out the PR checklist.

## OpenSpec Workflow

Larger features in this repository are tracked with [OpenSpec](openspec/) proposals and specs alongside GitHub issues (see [ROADMAP.md](ROADMAP.md)). Bug fixes and small polish PRs do not require a full proposal.

## Omarchy Shell Plugin Sync

The Omarchy bar widget lives in [omarchy-plugin/](omarchy-plugin/) as the single source of truth and is mirrored to the marketplace repository [VahidGarousi/omarchy-fetchly](https://github.com/VahidGarousi/omarchy-fetchly).

After editing anything under `omarchy-plugin/`, validate and sync both repos together:

```bash
./scripts/sync-omarchy-plugin.sh --push "fix(plugin): ..."
```

(On GitHub, `.github/workflows/sync-omarchy-plugin.yml` also mirrors `omarchy-plugin/` automatically on push to `main` whenever `OMARCHY_PLUGIN_SYNC_TOKEN` is configured.)

## License

By contributing, you agree that your contributions will be licensed under the [MIT License](LICENSE).
