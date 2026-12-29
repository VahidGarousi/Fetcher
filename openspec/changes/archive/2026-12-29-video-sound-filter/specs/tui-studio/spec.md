# Spec Delta

## ADDED Requirements

### Requirement: TUI video panel exposes sound filter toggles
The system SHALL render `All`, `With sound`, and `Video only` filter buttons inside the Video Quality panel and update the displayed list immediately when clicked.

#### Scenario: Clicking With sound shows only combined formats
- **WHEN** a user clicks the `With sound` filter button after fetching a video with both progressive and video-only streams
- **THEN** `#video-list` displays only progressive streams tagged `with sound`
