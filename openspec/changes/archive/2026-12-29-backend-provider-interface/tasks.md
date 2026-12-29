# Tasks

## 1. Models & Error Taxonomy

- [x] 1.1 Implement `src/ytdl/models.py` with `VideoInfo`, `MediaFormat`, `StreamRef`, `ResolvedStream`, and `ProbeResult`; verify imports and helper properties work cleanly via unit tests.
- [x] 1.2 Implement `src/ytdl/errors.py` with typed `BackendError` subclasses and `classify_ytdlp_error()`; verify all error mappings pass unit tests.

## 2. Backend Contract & yt-dlp Adapter

- [x] 2.1 Implement `src/ytdl/backends/base.py`, `src/ytdl/backends/ytdlp.py`, and `src/ytdl/backends/__init__.py` supporting multi-client `yt-dlp` extraction, format normalization, `get_stream_url()`, and `probe()`.
- [x] 2.2 Add offline unit tests in `tests/test_backend_ytdlp.py` and verify `uv run pytest && openspec validate backend-provider-interface` passes.
