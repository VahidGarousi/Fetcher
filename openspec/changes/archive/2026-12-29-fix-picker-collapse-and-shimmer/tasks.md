# Tasks

## 1. Layout & Shimmer Fixes

- [x] 1.1 Update `src/ytdl/tui.py` CSS/breakpoints (`narrow` width-only, non-collapsing `#pickers` heights, hidden empty `#audio-hint`, compact `RadioButton`s) and add animated fetch shimmer + elapsed timer.
- [x] 1.2 Add regression tests asserting `size.height >= 4` across `(80, 24)`, `(100, 28)`, `(120, 32)`, `(180, 28)`, `(180, 45)`, `(220, 40)` plus shimmer lifecycle, and verify visually with rendered snapshot.
