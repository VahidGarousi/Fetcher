# Fetchly v1.0.0

A calm, fast, open-source YouTube & media downloader for **Linux (Omarchy, Ubuntu, Pop!_OS)**, **macOS**, **Android**, and **CLI** — with smart format picking, playlist batch downloads, in-app GitHub updates, and privacy-first bug reporting.

## Downloads

Pick the package for your device from the **Assets** section below (or visit the [Download Page](https://vahidgarousi.github.io/downloader/)):

| Platform | File | Install |
| --- | --- | --- |
| **Ubuntu / Pop!_OS / Debian** | `fetchly_1.0.0_amd64.deb` | `sudo dpkg -i fetchly_*.deb` |
| **Omarchy / Arch / Other Linux** | `Fetchly-linux-x86_64.tar.gz` | `tar -xzf Fetchly-linux-x86_64.tar.gz && ./Fetchly/bin/Fetchly` |
| **macOS** | `Fetchly-1.0.0.dmg` | Open `.dmg` and drag **Fetchly** to **Applications** |
| **Android (companion)** | `androidApp-debug.apk` | Enable unknown apps, install APK, set PC daemon address in Settings |
| **CLI (`fetchly` / `ytdl`)** | Python package | `uv tool install git+https://github.com/VahidGarousi/downloader.git` |

## Highlights in v1.0.0

- **Smart Fetch Formats Dialog:** Side-by-side Video & Audio stream picker with resolution, codec (`H.264`, `VP9`, `AV1`), container (`MP4`/`MKV`/`WEBM`), FPS, HDR, file sizes, subtitle chips, dual-subs, chapters, UTF-8 BOM, and live estimated size.
- **Compatible by default (`H.264 + AAC → MP4`):** Videos play out of the box across `omaview`, QuickTime, Android Gallery, and Windows Media Player — while `AV1`/`VP9`/`4K` remain one toggle away.
- **Playlist Batch Manager:** Thumbnails, video durations, **`All`** toggle, batch quality switcher (`1080p` / `720p` / `MP3`), **`Already saved`** auto-skip, and per-video **Customize** panel with proper back navigation.
- **GitHub Releases In-App Updater:** Check & update **Fetchly** and **`yt-dlp`** directly from GitHub Releases with optional pre-releases, proxy toggle, `SHA2-256SUMS` verification, atomic swap, and rollback journal.
- **One-Confirm Setup for Keyring & Codecs:** When YouTube asks for sign-in on Linux Chromium browsers, Fetchly auto-detects your keyring (`+gnomekeyring`) and prompts one confirmation dialog to install `python-secretstorage` (plus optional `ffmpeg`, `dav1d`, `mpv`).
- **Omarchy-Style Interactive CLI (`fetchly`):** Arrow-key menus via `gum` (`fetchly`, `fetchly playlist`, `fetchly update`, `fetchly codecs`).
- **Consent-First Issue Reporter:** Automatically catches unexpected crashes, redacts home paths/tokens/credentials, shows you the exact preview, and opens a pre-filled GitHub Issue only when you click **Open GitHub Issue**.
- **Clean Fetchly Theme & Languages:** Dark & Light mode, English (LTR) & Persian (RTL) with optional Persian digits, persistent preferences.

## Quick Help

- **YouTube asks "Sign in to confirm you're not a bot":** Click **`Cookies`**, choose your signed-in browser (e.g. `Chrome` or `Firefox`), confirm if Fetchly asks to install `python-secretstorage`, then click **`Try again`**.
- **Black screen in `omaview` on an old AV1 `.mkv`:** New downloads default to H.264 MP4; for older AV1 files run `mpv <file>` (or check **Updates → Playback & Codecs**).
- **Found a bug?** Click **`Report bug`** in Fetchly's sidebar to review and submit a redacted issue on GitHub.
