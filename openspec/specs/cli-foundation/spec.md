# cli-foundation Specification

## Purpose

Provides the core `ytdl` command-line entrypoint, help and version reporting, standardized configuration/state/log directory resolution, and configurable logging for all subsequent CLI commands.

## Requirements

### Requirement: CLI entrypoint exposes help and version
The system SHALL provide a `ytdl` executable command that prints usage and available subcommands when invoked with `--help`, and prints the application name and version when invoked with `--version`.

#### Scenario: Help output lists available commands
- **WHEN** a user invokes `ytdl --help`
- **THEN** the command exits with code `0` and displays usage information including the `doctor` subcommand

#### Scenario: Version flag reports package version
- **WHEN** a user invokes `ytdl --version`
- **THEN** the command exits with code `0` and outputs the CLI name and semantic version string

### Requirement: Standardized OS/XDG directory resolution
The system SHALL resolve dedicated directories for configuration, download state, and logs following XDG base directory conventions on POSIX systems, honoring explicit `YTDL_CONFIG_DIR` and `YTDL_STATE_DIR` overrides as well as `XDG_CONFIG_HOME` and `XDG_STATE_HOME`.

#### Scenario: Default POSIX directories
- **WHEN** neither `YTDL_*` nor `XDG_*` environment variables are set
- **THEN** configuration resolves to `~/.config/ytdl`, state resolves to `~/.local/state/ytdl`, and logs resolve to `~/.local/state/ytdl/logs`

#### Scenario: XDG base directory variables are honored
- **WHEN** `XDG_CONFIG_HOME` and `XDG_STATE_HOME` are set and `YTDL_*` overrides are unset
- **THEN** configuration resolves under `$XDG_CONFIG_HOME/ytdl` and state resolves under `$XDG_STATE_HOME/ytdl`

#### Scenario: Explicit YTDL overrides take precedence
- **WHEN** `YTDL_CONFIG_DIR` or `YTDL_STATE_DIR` is set alongside `XDG_*` variables
- **THEN** the explicit `YTDL_*` path is used instead of the XDG or home default

#### Scenario: Ensure directory creation is safe and idempotent
- **WHEN** the application requests creation of its config, state, or log directory
- **THEN** missing parent directories are created and repeated calls succeed without error

### Requirement: Configurable logging verbosity
The system SHALL support `--quiet` (`-q`) and `--verbose` (`-v`) global flags to control log verbosity without interleaving debug messages into normal command output when not requested.

#### Scenario: Default verbosity hides debug logs
- **WHEN** a command runs with neither `--quiet` nor `--verbose`
- **THEN** debug-level diagnostic logs are suppressed and informational/warning/error output remains clean

#### Scenario: Verbose mode enables debug diagnostics
- **WHEN** a command runs with `--verbose`
- **THEN** debug-level diagnostics are emitted to stderr

#### Scenario: Quiet mode suppresses non-error logs
- **WHEN** a command runs with `--quiet`
- **THEN** informational and debug logs are suppressed while errors remain visible

#### Scenario: Mutually exclusive verbosity flags
- **WHEN** a user supplies both `--quiet` and `--verbose`
- **THEN** the CLI exits with a non-zero usage error explaining the conflict
