# Spec Delta

## ADDED Requirements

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
