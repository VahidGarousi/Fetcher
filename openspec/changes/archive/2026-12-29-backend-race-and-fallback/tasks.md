# Tasks

## 1. Racing & Failover Engine

- [x] 1.1 Implement `src/ytdl/racer.py` with `RaceReport`, `probe_range_speed()`, `rank_probe_results()`, `race_backends()`, `download_with_fallback()`, and `render_race_table()`.
- [x] 1.2 Add unit and failover tests in `tests/test_racer.py` and verify `uv run pytest && openspec validate backend-race-and-fallback` passes.
