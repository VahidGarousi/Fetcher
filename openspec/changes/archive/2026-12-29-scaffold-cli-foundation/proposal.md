# Proposal

## Why

The `downloader` repository currently contains only OpenSpec scaffolding, documentation, and the project roadmap (`ROADMAP.md`), with no runnable CLI package, dependency checks, or standard configuration/state locations. Establishing this foundation first unblocks every downstream change (`backend-provider-interface`, `interactive-format-picker`, `resumable-download-engine`, and `alternate-api-backends`) with a consistent, testable runtime environment.

## What Changes

- Initialize a Python CLI package managed by `uv` (`pyproject.toml`, `src/ytdl/`) exposing the `ytdl` executable entrypoint.
- Add base CLI commands: `ytdl --help`, `ytdl --version`, and `ytdl doctor`.
- Add OS/XDG-aware path helpers for configuration, download state, and log directories with environment-variable overrides.
- Add centralized logging setup supporting quiet, default, and verbose modes without corrupting terminal output.
- Add environment diagnostics (`ytdl doctor`) inspecting required system tools (`yt-dlp`, `ffmpeg`, `ffprobe`) and optional tools (`node`, `aria2c`), reporting resolved paths, detected versions, and actionable hints when missing.
- Add `pytest` test configuration and unit tests covering path resolution, CLI invocation, logging setup, and `doctor` diagnostics with mocked tool probes.

## Capabilities

### New Capabilities

- `cli-foundation`: Core `ytdl` CLI entrypoint, help/version output, OS/XDG config/state/log directory resolution, and configurable logging setup.
- `environment-doctor`: System dependency inspection via `ytdl doctor`, distinguishing required vs. optional tools, reporting versions/paths, returning actionable install hints, and exiting non-zero when required tools are absent.

### Modified Capabilities

<!-- None: greenfield repository with no existing specs. -->

## Impact

- Adds `pyproject.toml`, `uv.lock` (during implementation), `src/ytdl/` package modules, and `tests/`.
- Introduces runtime dependencies `typer` and `rich`, plus dev dependency `pytest` (exact pins/constraints resolved during implementation).
- Keeps external system requirements aligned with tools already present in the target environment (`python3`, `uv`, `yt-dlp`, `ffmpeg`, `ffprobe`, `node`); `aria2c` remains optional.
- Corresponds 1-to-1 with GitHub Issue #1 (`[1/9] scaffold-cli-foundation`).
