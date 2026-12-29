# Tasks

## 1. Package & Project Setup

- [ ] 1.1 Create `pyproject.toml` (`hatchling` build backend, `requires-python = ">=3.11"`, runtime deps `typer` and `rich`, dev dep `pytest`, console script `ytdl = "ytdl.cli:app"`) and `src/ytdl/__init__.py` with `__version__ = "0.1.0"`; verify `uv sync` succeeds cleanly.

## 2. Path Resolution & Logging

- [ ] 2.1 Implement `src/ytdl/paths.py` (`AppPaths`, `resolve_paths()`, `ensure_dirs()`) honoring `YTDL_CONFIG_DIR`/`YTDL_STATE_DIR` over `XDG_CONFIG_HOME`/`XDG_STATE_HOME` over `~/.config/ytdl` and `~/.local/state/ytdl`, plus unit tests in `tests/test_paths.py`; verify `uv run pytest tests/test_paths.py` passes.
- [ ] 2.2 Implement `src/ytdl/logging_config.py` (`configure_logging(quiet, verbose)`) routing logs to `stderr` with mutually exclusive quiet/verbose handling, plus unit tests in `tests/test_logging.py`; verify `uv run pytest tests/test_logging.py` passes.

## 3. Environment Doctor Diagnostics

- [ ] 3.1 Implement `src/ytdl/doctor.py` (`ToolSpec`, `ToolCheckResult`, `check_tool()`, `run_doctor()`) checking required tools (`yt-dlp`, `ffmpeg`, `ffprobe`) and optional tools (`node`, `aria2c`) with injectable `which`/`runner`, 5s timeout, per-tool version flags, error handling, and install hints, plus unit tests in `tests/test_doctor.py` covering all-ok, missing optional, missing required, and failing/timed-out version probe cases; verify `uv run pytest tests/test_doctor.py` passes.

## 4. CLI Entrypoint & Integration

- [ ] 4.1 Implement `src/ytdl/cli.py` exposing `ytdl --help`, `ytdl --version`, global `--quiet`/`-q` and `--verbose`/`-v` flags (rejecting both together), and `ytdl doctor` (rich table default and `--json` output with exit code `0`/`1` matching required tool status), plus tests in `tests/test_cli.py` using `CliRunner`; verify `uv run pytest tests/test_cli.py` passes.
- [ ] 4.2 Update `README.md` with quickstart installation and `ytdl doctor` usage; verify `uv run ytdl --help`, `uv run ytdl --version`, `uv run ytdl doctor`, and `uv run ytdl doctor --json | jq .` execute as documented.

## 5. Final Verification

- [ ] 5.1 Run full test suite and OpenSpec validation (`uv run pytest && openspec validate scaffold-cli-foundation`); verify all tests pass and validation reports no errors.

## Workflow follow-up

- Implement and verify the change via `/openspec-apply-change` in a follow-up PR.
- Archive the completed change via `/openspec-archive-change` and close GitHub Issue #1.
