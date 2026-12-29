# Proposal

## Why

On fullscreen wide-but-short terminals (e.g. `180x28`) and narrow terminals (`80x24`, `100x28`), `Screen.compact` triggered `height: 6` on `.picker-panel`, leaving `0` rows of height for both `OptionList` widgets so fetched formats looked completely blank even though all data was loaded. In addition, fetching YouTube formats takes several seconds with no animated shimmer/progress feedback inside the panels.

## What Changes

- Replace the combined width+height `compact` rule with a clean `narrow` width-only breakpoint (`width < 92`) so wide fullscreen terminals always render side-by-side pickers that fill available vertical space.
- Guarantee minimum visible height on both `OptionList` widgets across every tested terminal size (`80x24`, `100x28`, `120x32`, `180x28`, `180x45`, `220x40`).
- Fix stretched `RadioButton` spacing inside `#output-bar`.
- Add animated loading shimmer/skeleton rows inside `#video-list` and `#audio-list` plus a live spinner and elapsed-time counter in `#video-meta` while fetching.
- Add strict regression tests asserting actual `OptionList.size.height >= 4` and shimmer lifecycle.

## Capabilities

### Modified Capabilities

- `tui-studio`: Non-collapsing responsive picker sizing across all terminal dimensions, compact radio button layout, and animated fetch shimmer/elapsed feedback.

## Impact

- Updates `src/ytdl/tui.py` and `tests/test_tui_and_auth.py`.
