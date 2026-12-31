# Fetchly v1.3.1

Polishes **Instagram / `gallery-dl` install UX**, **Updates dialog clarity**, **larger theme-matched text fields**, and a completely redesigned **[Download & Guide Page](https://vahidgarousi.github.io/Fetchly/)**.

## Downloads

| Platform | File | Install |
| --- | --- | --- |
| **Windows** | `Fetchly-1.3.1.exe` / `Fetchly-1.3.1.msi` / `Fetchly-windows-x86_64.zip` | Run installer (requires Python 3.11+, `uv`, `ffmpeg`, and `uv tool install git+https://github.com/VahidGarousi/Fetchly.git`) |
| **Android (standalone)** | `androidApp-debug.apk` | Enable unknown apps and install APK — runs on-device with no PC required! |
| **Ubuntu / Pop!_OS / Debian** | `fetchly_1.3.1_amd64.deb` | `sudo dpkg -i fetchly_*.deb` |
| **Omarchy / Arch / Other Linux** | `Fetchly-linux-x86_64.tar.gz` | `tar -xzf Fetchly-linux-x86_64.tar.gz && ./Fetchly/bin/Fetchly` |
| **macOS** | `Fetchly-1.3.1.dmg` | Open `.dmg` and drag **Fetchly** to **Applications** |

## What changed in v1.3.1

- **`gallery-dl` installer fix & live progress:** Added `gallery-dl` to the confirmed installer allowlist, plus live spinner, `Installing…` status, progress bar, and inline error/receipt display on codec cards.
- **Cleaner Updates & Engine footer:** Hides **`↓ Update now`** when everything is already up to date (and shows **`Restart now`** when a self-update awaits restart).
- **Better text inputs:** Larger clickable areas, readable text sizes, and proper Dark/Light contrast across URL bar, Search bar, Settings inputs, and Bug Report notes.
- **New GitHub Pages site:** Direct downloads, feature overview, step-by-step **How to Use**, and collapsible **FAQ**.
