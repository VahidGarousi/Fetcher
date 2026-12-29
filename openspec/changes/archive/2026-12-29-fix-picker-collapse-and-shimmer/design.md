# Design

## Decisions

- Use CSS class `narrow` (`self.size.width < 92`) for horizontal-vs-vertical picker layout. Never stack vertically on wide terminals.
- In wide layout, keep `#download-scroll` non-overflowing so `#pickers` (`height: 1fr; min-height: 10;`) fills remaining vertical space cleanly between `#video-meta` and `#output-bar`, giving 6+ visible rows at `180x28` and 20+ rows at `180x45`.
- In narrow layout, give each `.picker-panel` `height: 10` (border 2 + title 1 + filters 1 + `OptionList` 6 rows) inside `VerticalScroll`.
- Hide `#audio-hint` (`display: none`) when empty so it never steals a row from `#audio-list`.
- Drive shimmer animation with a lightweight `0.12s` Textual interval started on fetch and stopped immediately when the fetch resolves or errors.
