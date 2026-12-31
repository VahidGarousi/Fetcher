# Fetchly v1.3.0

Now supports **Instagram** (Reels, posts, carousels, photos & Stories with cookies) plus **YouTube, TikTok, X, Reddit, Pinterest, Twitch, SoundCloud**, and any `yt-dlp` link!

## Downloads

| Platform | File | Install |
| --- | --- | --- |
| **Windows** | `Fetchly-1.3.0.exe` / `Fetchly-1.3.0.msi` / `Fetchly-windows-x86_64.zip` | Run installer (requires Python 3.11+, `uv`, `ffmpeg`, and `uv tool install git+https://github.com/VahidGarousi/Fetchly.git`) |
| **Android (standalone)** | `androidApp-debug.apk` | Enable unknown apps and install APK — runs on-device with no PC required! |
| **Ubuntu / Pop!_OS / Debian** | `fetchly_1.3.0_amd64.deb` | `sudo dpkg -i fetchly_*.deb` |
| **Omarchy / Arch / Other Linux** | `Fetchly-linux-x86_64.tar.gz` | `tar -xzf Fetchly-linux-x86_64.tar.gz && ./Fetchly/bin/Fetchly` |
| **macOS** | `Fetchly-1.3.0.dmg` | Open `.dmg` and drag **Fetchly** to **Applications** |

## Highlights in v1.3.0

- **Instagram & Multi-Platform:** Detects YouTube, Instagram, TikTok, X, Reddit, Pinterest, Twitch, SoundCloud, and generic links; shows the platform pill in Smart Fetch and updates placeholders.
- **Images & Carousels:** New **Images** category filter, direct no-ffmpeg image downloads, carousel `entries[]` parsing, and optional `gallery-dl` helper (listed in **Updates → Playback & Codecs**) for single-photo and mixed-carousel Instagram posts.
- **Instagram Stories:** Reuses your browser cookies when Instagram gates Stories/Highlights behind sign-in.
- **Updater Polish:** Reliable detached `setsid` restart on Linux/macOS and accurate desktop version display even when an older daemon is running.
- **Repo Rename:** Updated all links to **`VahidGarousi/Fetchly`**.
