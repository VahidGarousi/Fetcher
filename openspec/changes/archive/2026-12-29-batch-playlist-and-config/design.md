# Design

## Context

Integrates `backends`, `picker`, `downloader`, `media`, `racer`, `progress`, and `history` into `src/ytdl/cli.py`.

## Decisions

- Use stdlib `tomllib` to read `config.toml` (Python 3.11+ built-in, zero new deps) and a tiny deterministic TOML serializer in `save_config()`.
- Sanitize rendered filename stems by replacing forbidden filesystem characters and collapsing whitespace so YouTube titles with `/`, `:`, or `?` never break writes.
- Keep `download_item()` cleanly factored in `cli.py` so both single and playlist downloads share the exact same race → pick → download → mux/mp3 → history pipeline.
