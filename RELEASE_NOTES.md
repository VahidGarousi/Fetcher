# Fetchly v1.1.1

> **Urgent Windows hotfix:** Fixes a bug in `v1.1.0` where `Fetchly.exe` repeatedly spawned new windows of itself on Windows if `ytdl.exe` wasn't installed.

## Downloads

| Platform | File | Install |
| --- | --- | --- |
| **Windows** | `Fetchly-1.1.1.exe` / `Fetchly-1.1.1.msi` / `Fetchly-windows-x86_64.zip` | Run installer (requires Python 3.11+, `uv`, `ffmpeg`, and `uv tool install git+https://github.com/VahidGarousi/Fetcher.git`) |
| **Ubuntu / Pop!_OS / Debian** | `fetchly_1.1.1_amd64.deb` | `sudo dpkg -i fetchly_*.deb` |
| **Omarchy / Arch / Other Linux** | `Fetchly-linux-x86_64.tar.gz` | `tar -xzf Fetchly-linux-x86_64.tar.gz && ./Fetchly/bin/Fetchly` |
| **macOS** | `Fetchly-1.1.1.dmg` | Open `.dmg` and drag **Fetchly** to **Applications** |
| **Android (companion)** | `androidApp-debug.apk` | Enable unknown apps, install APK, set PC daemon address in Settings |

## What changed in v1.1.1

- Removed `fetchly` / `fetchly.exe` from `DaemonLauncher` daemon candidates (Windows `CreateProcess` resolved it to the GUI `Fetchly.exe` itself!).
- Added a self-executable guard in `DaemonLauncher` and CLI-arg guard in `Main.kt` so the GUI never re-launches itself as a daemon.
- Checked additional Windows `uv` install locations (`%LOCALAPPDATA%\uv\tools\ytdl\Scripts\ytdl.exe`).
