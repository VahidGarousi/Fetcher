# Design

## Context

`ytdl` already has `paths`, `logging_config`, `doctor`, and `cli` modules from `scaffold-cli-foundation`. Now we need the extraction contract so UI, download, alternate API, and racing layers share identical types.

## Goals / Non-Goals

**Goals:**
- Keep models immutable dataclasses (`frozen=True`) for safe concurrent use during async racing.
- Make `YtDlpBackend` fully testable offline via an injectable `runner`.
- Separate `StreamRef` (stable fingerprint for resume/fallback) from ephemeral signed stream URLs.

**Non-Goals:**
- No HTTP downloading or `Range` probing yet (`resumable-download-engine`, `backend-race-and-fallback`).
- No third-party API adapters yet (`alternate-api-backends`).

## Decisions

- Use Python `Protocol` for `BackendProvider` so backends don't need inheritance boilerplate.
- Call `yt-dlp --dump-single-json --no-warnings --no-playlist` via subprocess with configurable timeout (default 30s) rather than importing `yt_dlp` Python internals, keeping the already-installed system `yt-dlp` easy to update independently.
- Exclude `mhtml`/storyboard entries (`vcodec == "none"` and `acodec == "none"`) and entries lacking `url`.
