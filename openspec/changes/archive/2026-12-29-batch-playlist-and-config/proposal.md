# Proposal

## Why

The core modules for extraction, selection, resumable downloading, `ffmpeg` post-processing, alternate API backends, racing/fallback, progress reporting, and history are now complete. This final change wires them into the `ytdl` CLI alongside persistent TOML configuration, playlist/multi-URL batch support with failure isolation, and scriptable non-interactive flags.

## What Changes

- Add `src/ytdl/config.py` (`UserConfig`, `load_config()`, `save_config()`, `render_filename_stem()`) backed by `<config_dir>/config.toml` using stdlib `tomllib`.
- Add `src/ytdl/playlist.py` (`expand_playlist_url()`, `expand_urls()`, `run_batch()`) with range slicing and per-item failure isolation.
- Upgrade `src/ytdl/cli.py` to expose `download`, `resume`, `history`, `config` (`show`, `path`, `edit`), and `doctor`, supporting non-interactive flags (`--mp3`, `--quality`, `--audio-bitrate`, `--merge`, `--both`, `--output`, `--no-race`, `--show-race`, `--backend`, `--playlist-start`, `--playlist-end`, `--json`).
- Update `README.md` with complete end-to-end CLI documentation.
- Add tests in `tests/test_config_playlist.py`.

## Capabilities

### New Capabilities

- `batch-and-config`: Persistent TOML user configuration with CLI flag precedence, safe filename templating, playlist/multi-URL expansion with failure isolation, and full `ytdl` CLI integration.

### Modified Capabilities

<!-- None. -->

## Impact

- Adds `src/ytdl/config.py`, `src/ytdl/playlist.py`, and `tests/test_config_playlist.py`.
- Updates `src/ytdl/cli.py` and `README.md`.
- Zero new runtime dependencies (uses stdlib `tomllib`).
- Corresponds 1-to-1 with GitHub Issue #9 (`[9/9] batch-playlist-and-config`).
