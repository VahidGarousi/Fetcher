# tui-studio Specification

## Purpose

Provides a modern full-screen terminal UI (Textual) with single-step side-by-side video and audio/MP3 selection, concurrent dual-stream downloads with automatic `ffmpeg` merging, and a guided YouTube authentication/cookie setup flow.

## Requirements

### Requirement: Single-step side-by-side video and audio selection
The system SHALL provide a full-screen Textual TUI launched by `ytdl` or `ytdl tui` that presents Video Quality and Audio/MP3 Quality selectors side by side on the same screen, along with output mode selection (`merge`, `both`, `audio_only`) and a single Download action.

#### Scenario: Fetching metadata populates both pickers simultaneously
- **WHEN** a user fetches a valid URL in `YtdlApp`
- **THEN** both the Video Quality list and the Audio / MP3 list populate on the same screen with sizes, codecs, and MP3 bitrate options

#### Scenario: Concurrent dual-stream download updates both progress bars
- **WHEN** a user starts a download with both video and audio selected
- **THEN** both streams download concurrently, each updating its own progress bar before `ffmpeg` merges them (or exports standalone MP3 when requested)

### Requirement: Guided YouTube authentication and cookie support
The system SHALL classify YouTube sign-in/bot-check responses as `AuthRequiredError`, expose `--cookies-from-browser` and `--cookies` in both `config.toml` and `ytdl download`, and open a friendly Sign-In modal in the TUI offering detected browsers and a `cookies.txt` path flow with an option to open YouTube in the browser.

#### Scenario: Auth error triggers Sign-In modal instead of raw crash
- **WHEN** fetching a URL raises `AuthRequiredError` in the TUI
- **THEN** `YtdlApp` displays the Sign-In modal with detected browser choices and a `cookies.txt` input without exposing a traceback

#### Scenario: Cookie flags are forwarded to yt-dlp
- **WHEN** `YtDlpBackend` is configured with `cookies_from_browser="firefox"` or `cookies_file="/path/cookies.txt"`
- **THEN** the generated `yt-dlp` command includes `--cookies-from-browser firefox` or `--cookies /path/cookies.txt`

### Requirement: Literal error output without Rich markup mangling
The system SHALL print backend error text with Rich markup disabled so bracketed tags such as `[youtube]` remain intact.

#### Scenario: Bracketed tags in CLI error stay intact
- **WHEN** `ytdl download` displays an error containing `[youtube]`
- **THEN** `[youtube]` appears verbatim in terminal output
