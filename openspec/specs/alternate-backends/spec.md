# alternate-backends Specification

## Purpose

Provides configurable alternate API backends (Cobalt, Piped, Invidious) that normalize video metadata and stream URLs behind the shared `BackendProvider` interface and fail fast when unreachable or rate-limited.

## Requirements

### Requirement: Alternate API adapters conform to BackendProvider
The system SHALL implement Cobalt, Piped, and Invidious adapters conforming to `BackendProvider`, exposing capability flags (`supports_adaptive`, `supports_mp3_direct`, `supports_range`).

#### Scenario: Piped response normalizes adaptive video and audio streams
- **WHEN** a Piped instance returns JSON with `videoStreams` and `audioStreams`
- **THEN** `PipedBackend.resolve()` classifies video-only, progressive, and audio-only streams accurately

#### Scenario: Invidious response normalizes adaptiveFormats and formatStreams
- **WHEN** an Invidious instance returns JSON with `adaptiveFormats` and `formatStreams`
- **THEN** `InvidiousBackend.resolve()` produces normalized `MediaFormat` entries with heights, bitrates, and codecs

#### Scenario: Cobalt tunnel or redirect response resolves a stream
- **WHEN** a Cobalt instance returns `{"status": "tunnel", "url": "..."}` or `{"status": "redirect", "url": "..."}`
- **THEN** `CobaltBackend.resolve()` returns a usable `VideoInfo` containing the resolved stream

### Requirement: Fast failure and error normalization
The system SHALL map HTTP `429`, timeouts, HTTP `5xx`, invalid JSON, and API error payloads to typed `BackendError` subclasses so dead or throttled instances do not stall other backends.

#### Scenario: Rate-limited or timed-out instance fails cleanly
- **WHEN** an alternate backend receives HTTP `429` or times out
- **THEN** `resolve()` raises `RateLimitedError` or `NetworkTimeoutError`, and `probe()` returns `ProbeResult(available=False, error=...)`

### Requirement: Configurable backend instance registry
The system SHALL support building the active backend list from configuration, allowing users to enable, disable, or add custom instance URLs.

#### Scenario: Custom instances produce matching backend adapters
- **WHEN** `build_backends()` receives enabled Cobalt, Piped, and Invidious URLs alongside `yt-dlp` client names
- **THEN** it returns initialized provider instances for every enabled entry and omits disabled entries
