# Fetchly v1.2.0

A standalone, fast, open-source YouTube & media downloader for **Windows**, **Linux (Omarchy, Ubuntu, Pop!_OS)**, **macOS**, **Android (now standalone — no PC needed!)**, and **CLI**.

## Downloads

| Platform | File | Install |
| --- | --- | --- |
| **Windows** | `Fetchly-1.2.0.exe` / `Fetchly-1.2.0.msi` / `Fetchly-windows-x86_64.zip` | Run installer (requires Python 3.11+, `uv`, `ffmpeg`, and `uv tool install git+https://github.com/VahidGarousi/Fetcher.git`) |
| **Android (standalone)** | `androidApp-debug.apk` | Enable unknown apps and install APK — runs on-device with no PC required! |
| **Ubuntu / Pop!_OS / Debian** | `fetchly_1.2.0_amd64.deb` | `sudo dpkg -i fetchly_*.deb` |
| **Omarchy / Arch / Other Linux** | `Fetchly-linux-x86_64.tar.gz` | `tar -xzf Fetchly-linux-x86_64.tar.gz && ./Fetchly/bin/Fetchly` |
| **macOS** | `Fetchly-1.2.0.dmg` | Open `.dmg` and drag **Fetchly** to **Applications** |

## Highlights in v1.2.0

- **In-App Crash-Safe Self-Updater:** **Download update** now downloads right inside Fetchly with a live progress bar, speed, **Cancel**, and **Restart now** — no browser redirect! Verifies SHA-256 before touching installed files, performs atomic directory swap with backup/rollback, and auto-recovers on next launch after unexpected shutdown or power loss.
- **Standalone Android App:** Embeds Python + `yt-dlp` + `FFmpeg` (`youtubedl-android:0.18.1`) right inside the APK (`arm64-v8a` + `armeabi-v7a`). Downloads directly into `Downloads/Fetchly/`, supports format selection, playlists, subtitles, pause/cancel, persistent history, and on-device `yt-dlp` updates.
- Includes the **`v1.1.1` Windows fork-bomb fix** and **`v1.1.0` SOCKS5/retry resilience**.
