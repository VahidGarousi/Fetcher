# Tasks

## 1. Config & Playlist Modules

- [x] 1.1 Implement `src/ytdl/config.py` with `UserConfig`, `load_config()`, `save_config()`, `to_registry_config()`, and `render_filename_stem()`.
- [x] 1.2 Implement `src/ytdl/playlist.py` with `expand_playlist_url()`, `expand_urls()`, and `run_batch()`.

## 2. Full CLI Integration & Documentation

- [x] 2.1 Upgrade `src/ytdl/cli.py` with `download`, `resume`, `history`, `config` (`show`, `path`, `edit`), and `doctor` subcommands.
- [x] 2.2 Update `README.md` with complete CLI usage guide and configuration example.
- [x] 2.3 Add tests in `tests/test_config_playlist.py` and verify `uv run pytest && openspec validate batch-playlist-and-config` passes.
