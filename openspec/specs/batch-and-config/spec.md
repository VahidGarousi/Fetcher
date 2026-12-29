# batch-and-config Specification

## Purpose

Adds persistent TOML configuration, playlist and multi-URL batch downloads with failure isolation, safe filename templating, and full CLI orchestration across all previously built modules.

## Requirements

### Requirement: Persistent TOML config with CLI flag precedence
The system SHALL load user defaults from `<config_dir>/config.toml` when present, fall back to built-in defaults when absent, and allow CLI flags to override config values for a single invocation.

#### Scenario: Config file overrides defaults and CLI overrides config
- **WHEN** `config.toml` sets `default_mp3_bitrate = 128` and `output_dir = "/tmp/music"`
- **THEN** `load_config()` returns those values, and passing `--audio-bitrate 320` overrides only the bitrate

### Requirement: Playlist expansion and failure-isolated batch execution
The system SHALL expand playlist URLs (supporting optional start/end ranges) and run batch items independently so one failed video does not abort subsequent downloads.

#### Scenario: One failing item does not abort the batch
- **WHEN** `run_batch()` processes three URLs and the second raises an error
- **THEN** items 1 and 3 still succeed and item 2 is recorded as failed in the batch summary

### Requirement: End-to-end CLI commands and scriptable JSON mode
The system SHALL expose `download`, `resume`, `history`, `config` (`show`, `path`, `edit`), and `doctor` subcommands, including non-interactive flags and `--json` output on `download` and `history`.

#### Scenario: Non-interactive download emits JSON summary
- **WHEN** `ytdl download URL --quality 1080p --json` completes
- **THEN** stdout contains valid JSON summarizing each processed item's status, outputs, and winning backend
