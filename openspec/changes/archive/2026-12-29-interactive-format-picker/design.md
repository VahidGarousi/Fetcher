# Design

## Context

Builds on `VideoInfo` and `MediaFormat` from `backend-provider-interface`.

## Decisions

- Use `rich` tables + injectable `input_fn` (defaulting to `input`) instead of heavy curses widgets so the picker works cleanly in any terminal and is deterministically testable without pseudo-TTY hacks.
- Represent output intent with `OutputMode = Literal["merge", "audio_only", "both"]`.
- Expose `select_by_preset(info, preset_id, output_mode=...)` separately so non-interactive CLI flags (`#9`) reuse the exact same selection logic.
