# environment-doctor Specification

## Purpose

Inspects the local system environment via `ytdl doctor` so users can immediately verify whether required and optional external tools needed by the downloader are installed and usable.

## Requirements

### Requirement: Inspect required and optional system dependencies
The system SHALL check the presence, resolved executable path, and version string of required tools (`yt-dlp`, `ffmpeg`, `ffprobe`) and optional tools (`node`, `aria2c`) when `ytdl doctor` is executed.

#### Scenario: All required tools available
- **WHEN** `yt-dlp`, `ffmpeg`, and `ffprobe` are found on `PATH` and report versions
- **THEN** `ytdl doctor` displays each tool's status, path, and detected version and exits with code `0` even if optional tools are missing

#### Scenario: Missing optional tool is reported as non-fatal
- **WHEN** all required tools are present and `aria2c` or `node` is missing
- **THEN** `ytdl doctor` marks the missing optional tool as optional/missing with an install hint and still exits with code `0`

#### Scenario: Missing required tool fails with actionable hint
- **WHEN** one or more required tools (`yt-dlp`, `ffmpeg`, or `ffprobe`) cannot be found on `PATH`
- **THEN** `ytdl doctor` marks the missing tool as failed, prints an actionable installation hint, and exits with a non-zero status code

#### Scenario: Version probe failure is handled gracefully
- **WHEN** a tool executable exists on `PATH` but running its version command times out or returns non-zero output
- **THEN** `ytdl doctor` reports the tool path alongside an error/unknown version status without crashing

### Requirement: Doctor output supports machine-readable JSON
The system SHALL support a `--json` flag on `ytdl doctor` that outputs structured dependency status records suitable for scripting and automated checks.

#### Scenario: JSON output contains required schema fields
- **WHEN** a user runs `ytdl doctor --json`
- **THEN** stdout contains valid JSON listing each checked tool with `name`, `required`, `status`, `path`, `version`, and `hint` fields and exits with the same status code rule as text output
