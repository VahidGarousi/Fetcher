# Design

## Context

Uses `DownloadState` from `resumable-download-engine` and `format_bytes()` from `interactive-format-picker`.

## Decisions

- Store history as a compact JSON array at `<state_dir>/history.json` written atomically via `.tmp` + `os.replace`.
- Encapsulate Rich vs plain-text behavior inside `DownloadReporter` so callers never branch on `isatty()`.
