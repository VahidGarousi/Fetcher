# subtitles-and-chapters Specification

## Purpose

Extracts, cleans, aligns, BiDi-formats, and exports subtitle and transcript tracks (SRT, VTT, TXT) and chapter metadata for downloaded media, including first-class Persian (RTL) and dual-language support.

## Requirements

### Requirement: Subtitle track selection preferring manual over automatic captions
The system SHALL select subtitle tracks for requested language code(s) by preferring manual tracks over auto-generated captions for the same language, and SHALL pick the highest-priority downloadable format (`json3`, `vtt`, `srv3`, `srt`, `ttml`).

#### Scenario: Manual track beats auto-caption for the same language
- **WHEN** a video provides both a manual `fa` subtitle and an automatic `fa` caption
- **THEN** selecting language `fa` chooses the manual track

#### Scenario: Missing requested language reports cleanly
- **WHEN** a requested language code is unavailable in both manual and automatic captions
- **THEN** track selection skips it without crashing and reports which languages were unavailable

### Requirement: Rolling auto-caption deduplication and format conversion
The system SHALL convert supported subtitle payloads (`vtt`, `json3`, `srt`) into clean SRT, VTT, or plain TXT transcripts while stripping rolling/duplicate progressive lines produced by YouTube auto-captions and removing inline timing tags (`<c>`, `<00:00:00.000>`).

#### Scenario: Rolling WebVTT auto-captions deduplicate to clean SRT cues
- **WHEN** a YouTube auto-caption WebVTT contains overlapping progressive cues repeating the previous line
- **THEN** conversion emits non-duplicated sequential SRT cues with valid timestamps and no inline timing tags

#### Scenario: Plain transcript export strips timestamps and numbering
- **WHEN** export format `txt` is requested
- **THEN** the output contains deduplicated readable text lines without cue numbers or timecodes

### Requirement: Persian and RTL BiDi-safe subtitle formatting
The system SHALL encode exported subtitles as UTF-8 (with optional UTF-8 BOM for legacy players) and SHALL apply Unicode BiDi isolation (`RLE`/`PDF` or `FSI`/`PDI`) to lines for RTL languages (`fa`, `ar`, `ur`, `he`) containing mixed Latin terms or punctuation.

#### Scenario: Persian cue containing English terms preserves reading order
- **WHEN** a Persian (`fa`) subtitle cue containing an English technical term or trailing punctuation is exported
- **THEN** the cue line is wrapped with Unicode RTL embedding/isolation markers and saved in UTF-8

#### Scenario: Optional UTF-8 BOM is honored
- **WHEN** UTF-8 BOM output is requested
- **THEN** the written subtitle file starts with the UTF-8 BOM bytes (`EF BB BF`)

### Requirement: Dual-language aligned subtitle export
The system SHALL merge a primary subtitle track and a secondary subtitle track (for example `fa` + `en`) into a single dual-language SRT file by matching cues with overlapping timestamps.

#### Scenario: Overlapping primary and secondary cues combine into one SRT cue
- **WHEN** a Persian primary track and an English secondary track overlap in time
- **THEN** the merged SRT emits both lines inside the same cue window with the primary track on top and RTL isolation applied only to the RTL line

### Requirement: Chapter metadata formatting
The system SHALL convert normalized chapter entries (`start_seconds`, `end_seconds`, `title`) into valid `ffmpeg` `ffmetadata` (`;FFMETADATA1`) format with properly escaped special characters and millisecond timebase.

#### Scenario: Chapters serialize to valid FFMETADATA1
- **WHEN** chapter entries containing titles with `=`, `;`, `#`, or `\` are converted to `ffmetadata`
- **THEN** the generated file starts with `;FFMETADATA1`, uses `TIMEBASE=1/1000`, and escapes reserved characters
