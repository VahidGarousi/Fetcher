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

### Requirement: Responsive TUI layout across terminal sizes
The system SHALL adapt its layout to narrow or short terminals (including `80x24` and `100x30`) using a scrollable download view, responsive stacking below 92 columns, fluid modal sizing, and throttled progress updates so controls remain reachable and the UI stays responsive.

#### Scenario: Small terminal keeps Download button and Progress card reachable
- **WHEN** `YtdlApp` renders at `80x24` or `100x30`
- **THEN** the download view is scrollable without clipping inaccessible controls, and narrow widths switch pickers into compact stacked mode

#### Scenario: Progress updates are throttled
- **WHEN** rapid byte updates arrive during a download
- **THEN** `YtdlApp` throttles intermediate `call_from_thread` UI updates while always delivering final completion updates

### Requirement: Direct URL invocation launches TUI
The system SHALL route a bare URL argument (`ytdl https://...` or `ytdl http://...`) straight to the TUI with the URL prefilled instead of failing with `No such command`.

#### Scenario: URL passed as first CLI argument
- **WHEN** `ytdl.cli.run()` receives `["ytdl", "https://youtu.be/abc"]`
- **THEN** it launches the TUI with `initial_url="https://youtu.be/abc"`

### Requirement: Sign-In modal supports alternate API instance fallback
The system SHALL allow users in `AuthModal` who cannot extract browser cookies to configure a custom Cobalt, Piped, or Invidious instance URL saved to `config.toml`.

#### Scenario: User saves a custom Piped URL from AuthModal
- **WHEN** a user enters `https://piped.example` and saves it as an alternate backend
- **THEN** `config.toml` persists it and subsequent fetches include it

### Requirement: TUI video panel exposes sound filter toggles
The system SHALL render `All`, `With sound`, and `Video only` filter buttons inside the Video Quality panel and update the displayed list immediately when clicked.

#### Scenario: Clicking With sound shows only combined formats
- **WHEN** a user clicks the `With sound` filter button after fetching a video with both progressive and video-only streams
- **THEN** `#video-list` displays only progressive streams tagged `with sound`

### Requirement: Non-collapsing picker lists across terminal dimensions
The system SHALL keep both Video Quality and Audio / MP3 lists visibly populated with at least 4 rows of height across narrow, short-wide, and fullscreen terminal dimensions (`80x24`, `100x28`, `120x32`, `180x28`, `180x45`), stacking vertically only when terminal width is below 92 columns.

#### Scenario: Short wide fullscreen terminal keeps side-by-side visible rows
- **WHEN** `YtdlApp` renders at `180x28` after fetching formats
- **THEN** `#pickers` remains horizontal (not stacked) and both `#video-list` and `#audio-list` report `size.height >= 4`

#### Scenario: Narrow terminal stacks pickers with visible rows
- **WHEN** `YtdlApp` renders at `80x24` after fetching formats
- **THEN** both `#video-list` and `#audio-list` remain scrollable and report `size.height >= 4`

### Requirement: Animated loading shimmer during format fetch
The system SHALL display an animated spinner with elapsed time in `#video-meta` and animated shimmer placeholder rows inside both picker panels while fetching metadata, clearing them as soon as real formats arrive or fetching fails.

#### Scenario: Shimmer appears while fetch worker runs and clears on completion
- **WHEN** a fetch starts against a backend
- **THEN** `#video-meta` displays a fetching spinner with elapsed seconds and both lists show shimmer rows until replaced by real formats
