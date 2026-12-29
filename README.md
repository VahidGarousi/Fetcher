# downloader

A fast, resumable terminal CLI for downloading YouTube videos and audio (including MP3 and separate high-quality adaptive video/audio streams) with multi-backend speed racing and automatic fallback.

## Workflow (OpenSpec-Driven)

Each task on the [ROADMAP.md](ROADMAP.md) corresponds 1-to-1 with a GitHub Issue and an OpenSpec change:

1. Pick the next unblocked issue from [ROADMAP.md](ROADMAP.md).
2. Create its OpenSpec change proposal using `/openspec-propose <change-slug>` (or `openspec new change <change-slug>`).
3. Implement and verify the change with `/openspec-apply-change`.
4. Archive the completed change with `/openspec-archive-change` and close the matching GitHub Issue.

## Local Toolchain

Required/supported system tools detected in development:

- `python3` + `uv`
- `yt-dlp`
- `ffmpeg` / `ffprobe`
- `node` (for JS signature extraction where needed)

## Status

OpenSpec initialized (`openspec/config.yaml`). Ready to start Phase 1 with change `scaffold-cli-foundation`.
