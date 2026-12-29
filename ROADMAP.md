# Roadmap

Each roadmap task equals **one OpenSpec change** and **one GitHub Issue**. Complete them in dependency order to keep every slice small, testable, and independently shippable.

## Dependency Graph

```text
Phase 1: Foundation
  [1] scaffold-cli-foundation
         |
         v
  [2] backend-provider-interface
         |-------------------+--------------------+
         v                   v                    v
  [3] interactive-format-picker  [4] resumable-download-engine  [6] alternate-api-backends
         |                   |                    |
         +---------+---------+                    |
                   v                              v
         [5] ffmpeg-mux-and-mp3          [7] backend-race-and-fallback
                   |                              |
                   +--------------+---------------+
                                  v
                       [8] rich-progress-and-history
                                  |
                                  v
                       [9] batch-playlist-and-config
```

## Task Order (1 Task = 1 OpenSpec Change = 1 Issue)

### Phase 1: Foundation
| Order | Issue | OpenSpec Change Slug | Depends On | Summary |
|---:|---|---|---|---|
| 1 | #1 | `scaffold-cli-foundation` | None | Project skeleton (`uv` + CLI entrypoint), config directory, logging, and `doctor` check for `yt-dlp`, `ffmpeg`, `ffprobe`, and `node`. |
| 2 | #2 | `backend-provider-interface` | #1 | Pluggable backend interface (`resolve`, `probe`, `get_stream_url`) plus the `yt-dlp` direct backend with multi-client support (`web`, `ios`, `android`, `tv`). |
| 3 | #3 | `interactive-format-picker` | #2 | Interactive terminal picker for video quality (resolution/fps/codec/size), audio quality (bitrate/codec/language/size), quick presets, and merged vs. separate output mode. |

### Phase 2: Core Engine
| Order | Issue | OpenSpec Change Slug | Depends On | Summary |
|---:|---|---|---|---|
| 4 | #4 | `resumable-download-engine` | #2 | HTTP `Range` resumable downloads with `.part` files, sidecar state JSON, clean pause/resume, expired signed URL refresh, and `resume` subcommand. |
| 5 | #5 | `ffmpeg-mux-and-mp3` | #3, #4 | `ffmpeg` post-processing: lossless stream-copy muxing (MP4/MKV) for separate video + audio, selectable MP3 transcoding with metadata/thumbnail, and optional dual output (video + standalone MP3). |

### Phase 3: Multi-Backend Racing
| Order | Issue | OpenSpec Change Slug | Depends On | Summary |
|---:|---|---|---|---|
| 6 | #6 | `alternate-api-backends` | #2 | Configurable API-based backend adapters (Cobalt, Piped, Invidious instances) with reachability checks and clean error normalization. |
| 7 | #7 | `backend-race-and-fallback` | #4, #6 | Parallel async racing across enabled backends (short-timeout metadata probe + small Range byte-slice speed test + `Accept-Ranges` check), ranking, and mid-download fallback on stall/403/timeout. |

### Phase 4: Polish & Automation
| Order | Issue | OpenSpec Change Slug | Depends On | Summary |
|---:|---|---|---|---|
| 8 | #8 | `rich-progress-and-history` | #5, #7 | Rich terminal progress UI (dual video/audio bars, winning backend badge, speed/ETA/retry counters, mux spinner), download history, and interactive resume picker. |
| 9 | #9 | `batch-playlist-and-config` | #8 | Playlists and multiple URLs, persistent user config (output dir, preferred codecs/quality, backend URLs), and scriptable non-interactive flags (`--mp3`, `--quality`, `--merge`/`--separate`, `--json`). |

## Open Decisions to Confirm Before Starting Each Change

- **Stack choice** (resolve in `scaffold-cli-foundation`): Python CLI (`uv` + `typer` + `rich` + `questionary`) vs. lightweight shell script (`fzf`/`gum`).
- **Additional sites** (resolve in `alternate-api-backends`): Whether to include any specific third-party downloader websites beyond open API backends (Cobalt / Piped / Invidious) and `yt-dlp` direct player clients.
- **Default output behavior** (resolve in `ffmpeg-mux-and-mp3`): Whether selecting both high-quality video and MP3 defaults to merging into one file, saving both separately, or prompting each time.
