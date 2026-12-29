# Tasks

## 1. Alternate API Adapters

- [x] 1.1 Implement `src/ytdl/backends/registry.py`, `src/ytdl/backends/cobalt.py`, `src/ytdl/backends/piped.py`, and `src/ytdl/backends/invidious.py`, and export them from `src/ytdl/backends/__init__.py`.
- [x] 1.2 Add mocked HTTP tests in `tests/test_alternate_backends.py` and verify `uv run pytest && openspec validate alternate-api-backends` passes.
