# Fetchly v1.1.0

A calm, fast, open-source YouTube & media downloader for **Windows**, **Linux (Omarchy, Ubuntu, Pop!_OS)**, **macOS**, **Android**, and **CLI** — with smart format picking, playlist batch downloads, in-app GitHub updates, and privacy-first bug reporting.

## Downloads

Pick the package for your device from the **Assets** section below (or visit the [Download Page](https://vahidgarousi.github.io/Fetcher/)):

| Platform | File | Install |
| --- | --- | --- |
| **Windows** | `Fetchly-1.1.0.exe` / `Fetchly-1.1.0.msi` / `Fetchly-windows-x86_64.zip` | Run installer (requires Python 3.11+, `uv`, `ffmpeg`, and `uv tool install git+https://github.com/VahidGarousi/Fetcher.git`) |
| **Ubuntu / Pop!_OS / Debian** | `fetchly_1.1.0_amd64.deb` | `sudo dpkg -i fetchly_*.deb` |
| **Omarchy / Arch / Other Linux** | `Fetchly-linux-x86_64.tar.gz` | `tar -xzf Fetchly-linux-x86_64.tar.gz && ./Fetchly/bin/Fetchly` |
| **macOS** | `Fetchly-1.1.0.dmg` | Open `.dmg` and drag **Fetchly** to **Applications** |
| **Android (companion)** | `androidApp-debug.apk` | Enable unknown apps, install APK, set PC daemon address in Settings |
| **CLI (`fetchly` / `ytdl`)** | Python package | `uv tool install git+https://github.com/VahidGarousi/Fetcher.git` |

## Highlights in v1.1.0

- **Windows Desktop Support & Installers:** Native `.exe`, `.msi`, and portable `.zip` builds via GitHub Actions (`windows-latest`), loopback TCP daemon support (`127.0.0.1:47890`), Windows `AppData` config/crash paths, and automatic `ytdl daemon --tcp` launch.
- **SOCKS5 Proxy & Download Resilience (#39):** Added `httpx[socks]`, transient retry backoff, range-ignore safety, live daemon speed reporting, expired URL refresh on resume, and clean shutdown.
- **Updated GitHub Links (#38):** All updater and issue-reporter links point to `VahidGarousi/Fetcher`.
- **Android Chapter Count Fix:** `TcpDaemonEngine` now reads `chaptersCount` properly from the `chapters` JSON array.
- **Smart Fetch Formats Dialog, Playlist Batch Manager, One-Confirm Setup, Consent-First Issue Reporter & RTL Persian UI** carried forward from `v1.0.0`.
