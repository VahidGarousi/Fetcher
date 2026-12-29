# progress-and-history Specification

## Purpose

Provides clear real-time progress visibility (including separate video/audio streams and backend failover notices), graceful non-TTY output, persistent download history, and interactive selection of incomplete jobs to resume.

## Requirements

### Requirement: Multi-stream progress reporting with non-TTY fallback
The system SHALL render separate progress bars for video and audio streams alongside winning backend name and fallback notices on interactive terminals, and SHALL emit plain-text progress messages without ANSI codes when stdout is not a TTY.

#### Scenario: Dual-stream reporter tracks video and audio independently
- **WHEN** `DownloadReporter` registers both a video task and an audio task and receives byte updates
- **THEN** each stream progresses independently and fallback/post-processing notices are visibly emitted

#### Scenario: Non-TTY mode emits clean plain text
- **WHEN** `DownloadReporter` runs with `is_tty=False`
- **THEN** output contains status lines with no ANSI escape sequences

### Requirement: Persistent download history ledger
The system SHALL record completed, paused, and failed downloads atomically in `<state_dir>/history.json` so history persists across restarts.

#### Scenario: Recorded entries survive reload
- **WHEN** entries are recorded via `HistoryStore.record()` and a new `HistoryStore` reads the same file
- **THEN** all recorded entries are returned in reverse chronological order with accurate status and sizes

### Requirement: Interactive resume selection
The system SHALL allow users to pick an incomplete `.ytdl.json` job from a formatted table showing progress percentage and size.

#### Scenario: User picks second incomplete job
- **WHEN** two incomplete sidecar jobs exist and the user enters `2`
- **THEN** `pick_incomplete_state()` returns the second job's sidecar path
