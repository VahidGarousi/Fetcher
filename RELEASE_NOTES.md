# Fetchly v1.2.1

> Fixes GitHub Issue #40 (`NoClassDefFoundError: java/net/http/HttpClient` in the in-app self-updater on packaged desktop builds).

## Downloads

| Platform | File | Install |
| --- | --- | --- |
| **Windows** | `Fetchly-1.2.1.exe` / `Fetchly-1.2.1.msi` / `Fetchly-windows-x86_64.zip` | Run installer (requires Python 3.11+, `uv`, `ffmpeg`, and `uv tool install git+https://github.com/VahidGarousi/Fetcher.git`) |
| **Android (standalone)** | `androidApp-debug.apk` | Enable unknown apps and install APK — runs on-device with no PC required! |
| **Ubuntu / Pop!_OS / Debian** | `fetchly_1.2.1_amd64.deb` | `sudo dpkg -i fetchly_*.deb` |
| **Omarchy / Arch / Other Linux** | `Fetchly-linux-x86_64.tar.gz` | `tar -xzf Fetchly-linux-x86_64.tar.gz && ./Fetchly/bin/Fetchly` |
| **macOS** | `Fetchly-1.2.1.dmg` | Open `.dmg` and drag **Fetchly** to **Applications** |

## What changed in v1.2.1

- Switched `AppSelfUpdater` from `java.net.http.HttpClient` to `HttpURLConnection` (`java.base`) with manual cross-host redirect following (for GitHub Releases → CDN).
- Added `modules("java.net.http")` to Compose Desktop `nativeDistributions`.
- Includes everything from `v1.2.0` (crash-safe in-app self-updater + standalone Android APK with embedded `yt-dlp` & `ffmpeg`).
