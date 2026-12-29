# Spec Delta

## ADDED Requirements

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
