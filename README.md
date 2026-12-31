<p align="center">
  <img src="docs/fetchly-icon.svg" alt="Fetchly" width="88" height="88" />
</p>

# Fetchly

[![CI](https://github.com/VahidGarousi/Fetchly/actions/workflows/ci.yml/badge.svg)](https://github.com/VahidGarousi/Fetchly/actions/workflows/ci.yml)
[![Latest Release](https://img.shields.io/github/v/release/VahidGarousi/Fetchly?label=download)](https://github.com/VahidGarousi/Fetchly/releases/latest)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

A calm, fast, open-source **YouTube, Instagram, TikTok, X & media downloader** for **Windows**, **Omarchy / Arch**, **Ubuntu / Pop!_OS**, **macOS**, **Android (standalone)**, and **CLI** — built with Kotlin Multiplatform + Compose and a resumable Python engine.

- **[Download latest release →](https://github.com/VahidGarousi/Fetchly/releases/latest)**
- **[Download & guide page →](https://vahidgarousi.github.io/Fetchly/)**
- **[Changelog →](CHANGELOG.md)** · **[Release notes →](RELEASE_NOTES.md)** · **[Report a bug →](https://github.com/VahidGarousi/Fetchly/issues/new/choose)**

---

## Screenshots

### Desktop (Windows, Linux, macOS)

| Dark | Light |
| --- | --- |
| ![Fetchly Desktop Dark](docs/screenshots/desktop-home-dark.png) | ![Fetchly Desktop Light](docs/screenshots/desktop-home-light.png) |

| Persian RTL (Vazirmatn) | In-App Self-Updater |
| --- | --- |
| ![Fetchly Desktop Persian RTL](docs/screenshots/desktop-persian-rtl.png) | ![Fetchly In-App Updater Progress](docs/screenshots/desktop-inapp-update.jpg) |

![Fetchly Updates & Engine](docs/screenshots/desktop-updates.png)

### Android (Standalone — No PC Required)

| Dark | Light | Persian RTL (Vazirmatn) |
| --- | --- | --- |
| ![Fetchly Android Dark](docs/screenshots/android-home-dark.png) | ![Fetchly Android Light](docs/screenshots/android-home-light.png) | ![Fetchly Android Persian RTL](docs/screenshots/android-persian-rtl.png) |

---

## Install (End Users)

### Ubuntu / Pop!_OS / Debian
Download `fetchly_*.deb` from [Releases](https://github.com/VahidGarousi/Fetchly/releases/latest) and run:
```bash
sudo dpkg -i fetchly_*.deb
fetchly
```

### Omarchy / Arch / Other Linux
Download `Fetchly-linux-x86_64.tar.gz` from [Releases](https://github.com/VahidGarousi/Fetchly/releases/latest):
```bash
tar -xzf Fetchly-linux-x86_64.tar.gz
./Fetchly/bin/Fetchly
```

### macOS
Download `Fetchly-*.dmg` from [Releases](https://github.com/VahidGarousi/Fetchly/releases/latest), open it, and drag **Fetchly** into **Applications**.

### Windows
Download `Fetchly-*.exe` (or `Fetchly-*.msi` / portable `Fetchly-windows-x86_64.zip`) from [Releases](https://github.com/VahidGarousi/Fetchly/releases/latest).
1. Install Python 3.11+, [uv](https://docs.astral.sh/uv/), and `ffmpeg` (`winget install Gyan.FFmpeg`).
2. Install the Fetchly engine once:
   ```powershell
   uv tool install git+https://github.com/VahidGarousi/Fetchly.git
   ```
3. Launch **Fetchly** — it connects to the local engine over `127.0.0.1:47890` and starts `ytdl daemon --tcp 127.0.0.1:47890` automatically.

### Android (Standalone App)
Download `androidApp-release.apk` from [Releases](https://github.com/VahidGarousi/Fetchly/releases/latest), enable installing apps from unknown sources, and install it. Fetchly Android embeds Python, `yt-dlp`, and `ffmpeg` directly inside the APK — no PC or daemon required. Downloads are saved directly to `Downloads/Fetchly/`. *(Upgrading from an older `androidApp-debug.apk`? Uninstall it once before installing the signed release APK.)*

### Interactive CLI (`fetchly` — Omarchy-style with `gum`)
Requires Python 3.11+ and [uv](https://docs.astral.sh/uv/) (plus `yt-dlp` and `ffmpeg`):
```bash
uv tool install git+https://github.com/VahidGarousi/Fetchly.git
fetchly                                                    # interactive arrow-key menu
fetchly playlist "https://www.youtube.com/playlist?list=..."  # multi-select playlist picker
fetchly update                                             # update Fetchly/yt-dlp from GitHub
fetchly codecs                                             # check ffmpeg / dav1d / mpv / secretstorage
```

---

## Highlights

- **Smart Fetch Formats Dialog:** Pick exact Video & Audio streams (resolution, `H.264`/`VP9`/`AV1`, `MP4`/`MKV`/`WEBM`, FPS, HDR, file sizes), subtitle languages (`EN`, `FA`, dual SRT, embed, UTF-8 BOM), and chapters.
- **Compatible by default (`H.264 + AAC → MP4`):** Downloads play out of the box in `omaview`, QuickTime, Android Gallery, and Windows Media Player. `AV1`/`VP9`/`4K` remain one toggle away.
- **Playlist Batch Manager:** Shows thumbnails and durations, auto-skips already-saved videos, supports **`All`**, batch presets (`1080p` / `720p` / `MP3`), and per-video **Customize** overrides.
- **In-App GitHub Releases Updater:** Updates both **Fetchly** and **`yt-dlp`** from GitHub Releases with optional pre-releases, proxy support, `SHA2-256SUMS` verification, atomic swap, and rollback journal.
- **Signed Engine Packs (`.fpkg`):** Detached Ed25519 + SHA-256 verification before install with honest OS keyring status.
- **One-Confirm Setup:** When a browser keyring helper (`python-secretstorage`) or codec/player (`ffmpeg`, `dav1d`, `mpv`) is missing, Fetchly shows the exact command and runs it via `pkexec` only after you confirm.
- **Dark / Light & English / Persian (RTL):** Built-in toggle with optional Persian digits and persistent preferences.
- **Consent-First Issue Reporter:** Automatically catches unexpected crashes, redacts home paths/tokens/credentials, lets you review the exact text, and opens a pre-filled GitHub Issue only when you click **Open GitHub Issue**.

---

## Guide for AI Agents & Automation

Fetchly exposes machine-readable JSON CLI flags and a local NDJSON RPC daemon:

```bash
# Check environment & codecs as JSON
fetchly doctor --json

# Download deterministically with JSON summary
fetchly download "https://www.youtube.com/watch?v=VIDEO_ID" \
  --quality 1080p --profile compatibility --subs --sub-lang en --json

# Check/update engine from GitHub Releases
fetchly update --check-only
```

### Daemon NDJSON RPC (`$XDG_RUNTIME_DIR/ytdl.sock` or `--tcp host:port`)
Send one JSON object per line (`{"id": 1, "method": "<name>", "params": {...}}\n`):

| Method | Purpose |
| --- | --- |
| `ping` | Health check + categories |
| `resolve_url` | Inspect video streams, audio tracks, subtitles, chapters |
| `expand_playlist` | Expand playlist title, cover, and per-item metadata |
| `add_job` / `list_jobs` / `pause_job` / `resume_job` / `remove_job` | Manage persistent queue |
| `check_updates` / `run_updates` | Check or install Fetchly & `yt-dlp` updates from GitHub Releases |
| `check_media_env` / `install_media_component` | Inspect codecs/helpers (install requires `confirmed: true`) |
| `list_browser_profiles` / `set_browser_cookies` | Configure legitimate browser sign-in cookies (`+gnomekeyring` auto-added on Linux) |
| `get_diagnostics` | Redacted diagnostic bundle + pre-filled GitHub Issue URL |

---

## Troubleshooting

- **"Sign in to confirm you're not a bot":** Click **`Cookies`** in Fetchly and select your signed-in browser. On Arch/Omarchy/Ubuntu, Fetchly automatically attaches `+gnomekeyring` and asks once to install `python-secretstorage` / `python3-secretstorage`.
- **Black screen in `omaview` (older AV1 `.mkv`):** New downloads default to H.264 MP4; play older AV1 files with `mpv <file>`.
- **Report a bug:** Click **`Report bug`** in Fetchly's sidebar (or run `fetchly doctor --json` and attach to a [GitHub Issue](https://github.com/VahidGarousi/Fetchly/issues/new/choose)).

---

## Building From Source

```bash
# Python backend & CLI
uv sync
uv run pytest

# Desktop & Android (JDK 21 + Android SDK)
ANDROID_HOME=/home/$USER/Android/Sdk ./gradlew \
  :shared:desktopTest :desktopApp:createDistributable :androidApp:assembleDebug
```

Licensed under [MIT](LICENSE).
