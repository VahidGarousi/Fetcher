# Design

## Context

See [proposal.md](proposal.md) for motivation and scope. This is a greenfield repository targeting Linux first (with clean POSIX/cross-platform path abstractions). Tools verified in the local environment: `python3` 3.15.3, `uv` 0.13.12, `yt-dlp` 2026.12.12, `ffmpeg` n9.1, `ffprobe` n9.1, `node` 26.14.0 (`aria2c` is absent).

## Goals / Non-Goals

**Goals:**
- Provide a clean, minimal `src/`-layout Python package installable with `uv` (`ytdl` CLI entrypoint).
- Keep dependencies lightweight (`typer`, `rich`; dev: `pytest`).
- Ensure every unit of foundation logic (paths, logging, doctor probing) is pure/injectable so tests run offline without modifying user home directories or requiring real binaries.
- Lay down a package structure that downstream changes (`backend-provider-interface`, `interactive-format-picker`, `resumable-download-engine`, `alternate-api-backends`) can extend without reorganizing files.

**Non-Goals:**
- No YouTube URL extraction, format listing, downloading, racing, or `ffmpeg` muxing in this change.
- No interactive picker dependency (`questionary`) until `interactive-format-picker`.
- No persistent user config file parsing/editing commands until `batch-playlist-and-config`.

## Decisions

### 1. Package layout & toolchain: Python (`uv` + `src/ytdl/`)
- **Decision:** Use a `src/ytdl/` layout managed by `uv` (`pyproject.toml` with `hatchling` build backend, script entrypoint `ytdl = "ytdl.cli:app"`).
- **Rationale:** Async racing, resumable HTTP Range transfers, JSON sidecar state, and rich dual progress bars (upcoming changes) are significantly cleaner, safer, and easier to test in Python than in shell scripts. `uv` is already installed and gives fast, reproducible virtualenvs.
- **Alternative considered:** Bash script wrapping `yt-dlp` + `ffmpeg` + `fzf`/`gum` — lighter upfront, but brittle for parallel racing, resume state, and automated testing.

### 2. CLI framework: `typer` + `rich`
- **Decision:** Use `typer` for command routing, option parsing, and help output, paired with `rich` for structured tables/status formatting in `ytdl doctor`.
- **Rationale:** Both are lightweight, widely understood, support clean CLI testing via `typer.testing.CliRunner`, and integrate cleanly with upcoming progress bars (`rich.progress`).
- **Alternative considered:** Stdlib `argparse` — zero runtime dependencies, but more boilerplate and less polished help/output UX.

### 3. Module layout
```text
src/ytdl/
  __init__.py        # package metadata & __version__
  cli.py             # Typer app, global verbosity callback, doctor command
  paths.py           # AppPaths dataclass + resolve_paths() / ensure_dirs()
  logging_config.py  # configure_logging(quiet, verbose) -> stderr handler
  doctor.py          # ToolSpec, ToolCheckResult, check_tool(), run_doctor()
tests/
  test_cli.py
  test_paths.py
  test_logging.py
  test_doctor.py
```

### 4. Dependency probing in `doctor.py`
- **Decision:** Use injectable `which` and `runner` callables defaulting to `shutil.which` and `subprocess.run(..., timeout=5, capture_output=True, text=True)`. Parse the first non-empty line of stdout/stderr for version reporting.
- **Rationale:** Avoids hangs from misbehaving executables (5s timeout), cleanly reports `error` when a binary exists but fails to execute, and makes unit testing trivial without mocking global subprocess internals.
- **Required vs. Optional:** `yt-dlp`, `ffmpeg`, `ffprobe` are required (missing => exit code `1`). `node` and `aria2c` are optional (missing => informational hint, exit code `0`).

### 5. Path resolution precedence
- **Decision:** Resolve in order:
  1. Explicit `YTDL_CONFIG_DIR` / `YTDL_STATE_DIR`
  2. `XDG_CONFIG_HOME` / `XDG_STATE_HOME` (+ `/ytdl`)
  3. `~/.config/ytdl` / `~/.local/state/ytdl`
  - Log directory derives from `<state_dir>/logs`.
- **Rationale:** Matches Linux XDG standards while making isolated testing and custom portable setups straightforward. Do not eagerly create directories on import or `--help`/`--version`.

### 6. Logging to `stderr`
- **Decision:** Route application logs to `stderr` so `stdout` stays clean for machine-readable output (such as `ytdl doctor --json` and future `--json` flags).
- **Rationale:** Prevents JSON/pipe corruption when users run with `--verbose`.

## Risks / Trade-offs

- **Python 3.15 compatibility of wheels:** `python3` in this environment is 3.15.3 (very new). → Keep `requires-python = ">=3.11"` and pick pure-Python runtime deps (`typer`, `rich`, `pytest`), verifying installation with `uv sync` during implementation.
- **Version flag inconsistency across external tools:** `yt-dlp --version`, `ffmpeg -version`, `ffprobe -version`, `node --version`, and `aria2c --version` use slightly different flags (`-version` vs `--version`). → Define the exact `version_args` per `ToolSpec` in `doctor.py`.
- **Non-TTY / piped output:** `rich` formatting must not emit stray ANSI codes when redirected or in `--json` mode. → Print raw JSON via `print(json.dumps(...))` for `--json` and let `rich.console.Console` auto-detect terminal capabilities for human output.
