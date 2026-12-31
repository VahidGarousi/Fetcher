# Changelog

All notable changes to **Fetchly** (`ytdl`) are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.3.4] - 2026-12-31

### Added
- **Brand-new Fetchly logo across every platform (`2430048`):** Replaced the default Kotlin/Compose logo with a luminous indigo → violet → sky cyan Fetchly icon across Android (adaptive vector + Material You monochrome + `mdpi`–`xxxhdpi` legacy PNGs), Desktop (`.png`, 7-size `.ico`, `.icns`, window icon, tray icon), in-app `FetchlyLogoMark` Canvas badge, GitHub Pages favicon/header, and `README.md`.
- **Toggleable built-in system tray icon (`55434dd`, `c4526e4`):** Settings toggle (`showTrayIcon`, EN + FA) with close-to-tray, live queue count, **Open Fetchly**, **Open Downloads**, and **Quit Fetchly**. Uses Compose `Tray` on Windows/macOS and a native `AyatanaAppIndicator3` (`StatusNotifierItem`) bridge on Wayland/Linux (Omarchy, Hyprland, KDE, GNOME).
- **Native Omarchy desktop notifications (`fd7aca6`):** Prefers `omarchy-notification-send` on Omarchy Linux with Fetchly glyph, app name, urgency (`normal` / `critical` on failures), thumbnail preview for image downloads, and click-to-open via safe `--exec xdg-open`.

### Fixed
- **Linux in-app updater restart (`7a24075`):** Relaunches via a detached transient `systemd-run --user` unit so systemd does not kill the relauncher when the parent `gtk-launch`/`uwsm` scope exits; added a 1.5s daemon `exitProcess(0)` watchdog on exit/restart.
- **Single-instance desktop lock (`7568286`):** Acquires a `FileLock` on `app.lock`, focuses/wakes the existing window (including tray-hidden instances via `show.signal`), and prevents duplicate windows.
- **Android `compileSdk` (`2430048`):** Bumped `compileSdk` to `release(37) { minorApiLevel = 1 }` for Compose Multiplatform `1.13.0` (`#42`).

### Changed
- Upgraded Kotlin `2.5.0`, Compose Multiplatform `1.13.0`, and Material3 `1.13.0` (`#42`).
- Bumped Fetchly desktop, Android (`versionCode = 12`), and updater versions to **`1.3.4`**.

## [1.3.3] - 2026-12-31

### Changed
- **Signed Android release APK (`androidApp-release.apk`):** Configured `signingConfigs.release` (`app/androidApp/build.gradle.kts`) and CI keystore decoding from GitHub Actions Secrets so releases ship a properly signed APK instead of `androidApp-debug.apk`. *(One-time uninstall required if upgrading from an older debug APK; future updates install in-place via the in-app updater.)*
- Bumped Fetchly desktop, Android (`versionCode = 11`), and updater versions to **`1.3.3`**, and updated `README.md`, `docs/index.html`, and `AndroidAppUpdater` fallback filename to `androidApp-release.apk`.

## [1.3.2] - 2026-12-31

### Added
- **In-app self-updater on Android (`AndroidAppUpdater`):** Checks GitHub Releases (`VahidGarousi/Fetchly`), streams the APK with resumable `.part` downloads, live progress & speed, **Cancel**, byte size + SHA-256 verification, and launches Android's native package installer via `FileProvider` (handles `REQUEST_INSTALL_PACKAGES` permission prompt automatically).
- **Bundled Vazirmatn font for Persian (`app/shared/src/commonMain/composeResources/font/`):** Automatically used in Persian RTL mode and on Persian toggle labels (`فارسی`) even while English mode is active.

### Fixed
- **Android edge-to-edge support (`c9cb3e1`):** Enabled `enableEdgeToEdge()` with theme-aware status/navigation bar icon contrast and `WindowInsets.safeDrawing` padding.
- **Responsive Android `JobCard` layout (`a74a59f`):** Stacked action buttons beneath the title on narrow phone screens.
- Upgraded all GitHub Actions workflows to Node.js 24 (`#41`).
- Added `CODE_OF_CONDUCT.md`, `.github/dependabot.yml`, `.github/ISSUE_TEMPLATE/config.yml`, updated `bug_report.yml`, and Kotlin CI job (`81ef512`).
- Fixed GitHub Pages dynamic release links so downloads never 404 (`4b687a2`).

## [1.3.1] - 2026-12-31

### Added
- **Updated GitHub Pages site (`docs/index.html`):** Direct download buttons for Windows, standalone Android, Ubuntu/Pop!_OS, Omarchy/Arch, macOS, and CLI, plus full **Features**, **How to Use**, and collapsible **Common Questions (FAQ)** sections.

### Fixed
- Allowlisted `gallery-dl` in `install_media_component` and added live spinner, `Installing…` badge, `LinearProgressIndicator`, and inline error/receipt text to codec install cards (`e46654b`).
- Hid the redundant **`↓ Update now`** button in **Updates & Engine** when everything is already up to date (`57c4f41`).
- Enlarged clickable hit areas, font sizes, rounded borders, and Dark/Light contrast on all 6 text inputs (`43ee0db`).

## [1.3.0] - 2026-12-31

### Added
- **Multi-platform & Instagram downloader (`src/ytdl/platforms.py`):** Supports YouTube, Instagram (Reels, video posts, image posts, carousels, and honest cookie prompt for Stories/Highlights), TikTok, X (Twitter), Reddit, Pinterest, Twitch, SoundCloud, and generic `yt-dlp` links.
- **`Images` category & direct image download:** Added `"images"` category (`jpg`, `jpeg`, `png`, `webp`, `heic`, `gif`), optional `gallery-dl` extractor in **Updates → Playback & Codecs**, and direct no-ffmpeg download path in `QueueWorker`.
- **Platform UI polish:** Replaced hardcoded `YouTube` pill in Smart Fetch with live platform label, added **Images** filter chip, image count pill, and updated EN/FA paste placeholders.

### Fixed
- Detached desktop self-update restart via `setsid` + delay and stopped trusting stale daemon `app_version` over the desktop binary's own version (`77fb45f`).
- Updated all repository URLs to `VahidGarousi/Fetchly` (`5b0533a`).

## [1.2.1] - 2026-12-31

### Fixed
- **In-app self-updater runtime crash (#40):** Replaced `java.net.http.HttpClient` with `java.base`'s `HttpURLConnection` (plus explicit cross-host redirect handling) and declared `modules("java.net.http")` in Compose Desktop `nativeDistributions`, preventing `NoClassDefFoundError: java/net/http/HttpClient` in `jpackage`/`jlink` bundles.

## [1.2.0] - 2026-12-31

### Added
- **Crash-safe in-app self-updater (`AppSelfUpdater`):** Replaces the browser redirect on **Download update** with resumable in-app `.part` downloads, live progress bar + MB/speed + **Cancel**, SHA-256 verification against GitHub Release digests, atomic swap with rollback, and startup crash recovery via `app-update-journal.properties` (plus detached PowerShell swap helper on Windows and **Restart now** button).
- **Standalone Android APK (`LocalAndroidEngine`):** Bundles `youtubedl-android:0.18.1` (`library` + `ffmpeg`, `arm64-v8a` + `armeabi-v7a`) directly inside the APK so Android runs completely standalone with zero PC/daemon required, saves directly to `Downloads/Fetchly/`, scans completed media into Android Gallery, persists jobs, and updates `yt-dlp` on-device.

### Changed
- Bumped Fetchly desktop, Android (`versionCode = 6`), and updater versions to **`1.2.0`**.

## [1.1.1] - 2026-12-31

### Fixed
- **Critical Windows fork-bomb hotfix:** `DaemonLauncher` no longer invokes `fetchly` / `fetchly.exe` (which on Windows matched the installed GUI `Fetchly.exe` case-insensitively and spawned infinite windows when `ytdl.exe` wasn't found). Added a canonical self-executable guard in `DaemonLauncher` and a daemon-flag exit guard in `Main.kt`.

## [1.1.0] - 2026-12-31

### Added
- **Windows desktop support & installers:** Desktop app connects to the local Python daemon over loopback TCP (`127.0.0.1:47890`) on Windows, auto-detects `ytdl.exe`/`fetchly.exe`, and stores preferences/crash logs under `%APPDATA%\Fetchly\` and `%LOCALAPPDATA%\Fetchly\`. Added `TargetFormat.Msi`, `TargetFormat.Exe`, and a `windows-latest` CI job building `.exe`, `.msi`, and portable `Fetchly-windows-x86_64.zip`.
- **SOCKS5 proxy support & retry resilience (#39):** Added `httpx[socks]` support, transient retry backoff, range-ignore safety, live speed reporting in daemon, and clean shutdown wiring.

### Fixed
- Guarded `socketserver.UnixStreamServer` and POSIX `os.chmod` in `src/ytdl/daemon.py`, and defaulted `ytdl daemon` to `--tcp 127.0.0.1:47890` on Windows.
- Fixed Android `TcpDaemonEngine` reading `chaptersCount` from the `chapters` JSON array.
- Updated repository URLs from `VahidGarousi/downloader` to `VahidGarousi/Fetcher` (#38).

### Changed
- Bumped Fetchly desktop, Android (`versionCode = 4`), and updater versions to **`1.1.0`**.

## [1.0.0] - 2026-12-31

### Added
- **Consent-first In-App Issue Reporter:** `IssueReporter` (`commonMain` + `src/ytdl/issue_reporter.py`) with automatic redaction of usernames, proxy credentials, bearer tokens, and query tokens; uncaught exception capture on Desktop & Android with a next-launch **Review & report** banner; **`Report bug`** dialog previewing exact details before opening GitHub Issues.
- **GitHub Pages Download Page:** Standalone dark/light download portal at `docs/index.html` with install commands for Omarchy/Arch, Pop!_OS/Ubuntu, macOS, Android, CLI, and AI agents.
- **`RELEASE_NOTES.md`** published directly with GitHub Releases via `.github/workflows/release-installers.yml`.
- **Android companion polish:** Implemented `PlatformActions.android.kt` (`openUrl`, `playFile`, `openFolder`, `openDownloadsFolder`, `readClipboardText`) and persisted **`Daemon address`** (`host:port`) in Settings.

### Changed
- Bumped Fetchly desktop, Android (`versionCode = 3`), and updater versions to **`1.0.0`** (also resolves macOS `jpackage` major-version requirement).
- Release workflow prints `jpackage` stderr logs on macOS failure and publishes Linux + Android release assets cleanly.

## [0.4.2] - 2026-12-31

### Added
- **Omarchy-style `fetchly` CLI (`gum`):** Interactive launcher (`fetchly` / `fetchly menu`), multi-select playlist picker (`fetchly playlist <url>`), GitHub Releases updater (`fetchly update`), codec checker/installer (`fetchly codecs`), and profile-aware browser cookie wizard with numbered fallback when `gum` is absent.
- **One-confirm Linux keyring helper:** Auto-attaches `+gnomekeyring` for Chromium browsers on Linux, discovers browser profile names without reading cookies, and prompts one OS confirmation (`pkexec`) to install `python-secretstorage` / `python3-secretstorage`.
- **Friendly failed-job cards:** Replaces raw `yt-dlp` stderr with actionable **`Cookies`** and **`Updates`** buttons.

### Fixed
- Playlist expansion now uses `resolve_ytdlp_executable()`, passes configured cookies, and skips `[Deleted video]`/`[Private video]`.
- Aligned Kotlin `isPlaylistUrl` with Python (`list=` without `v=` or `/playlist`).
- **`Skip videos I already have`** matches completed queue jobs by URL/video ID and shows an **`Already saved`** pill.
- `PlaylistBatchDialog` shows durations, **`All`** toggle, batch quality switcher (`1080p` / `720p` / `MP3`), and scoped `✕`/`Cancel`/`Esc` inside **Customize video** to return to the playlist list.

## [0.4.0] - 2026-12-31

### Added
- **Smart Fetch Formats Dialog** (Figma 2-column video/audio picker): codec (`H.264`/`VP9`/`AV1`), container (`MP4`/`MKV`/`WEBM`), FPS, HDR, file sizes, subtitle chips, dual-subs, chapters, UTF-8 BOM, and live estimated size.
- **GitHub Releases In-App Updater (Fetchly-native UI):** Checks `VahidGarousi/Fetcher` and `yt-dlp/yt-dlp` GitHub Releases with per-component cards, pre-release toggles, proxy toggle, `SHA2-256SUMS` verification, atomic swap, rollback, and `update-journal.json`.
- **Signed Engine Packs (`.fpkg`):** Detached Ed25519 + SHA-256 verification via `openssl`, path-traversal protection, and honest OS keyring reporting (`algoOps`-inspired).
- **Confirmed codec installer** (`ffmpeg`, `dav1d`, `mpv`) via `pkexec` with transparent command preview.

### Changed
- Default ranking profile switched from `quality` (AV1/VP9) to **`compatibility` (`H.264 + AAC → MP4`)** so downloaded videos play out of the box in players like `omaview`, QuickTime, Android Gallery, and Windows Media Player.
- Streamlined to **Fetchly-only theme** (Dark & Light, EN LTR / FA RTL).

## [0.3.2] - 2026-12-31

### Added
- Video & playlist thumbnails, `Play` / `Folder` actions on completed cards, file size & subtitle badges, Enter-to-fetch, Paste/Clear, Downloads shortcut, Search bar, live speed/ETA, and persistent Desktop UI preferences (`~/.config/fetchly/ui.properties`).
- Rebranded user-facing UI and `rootProject.name` to **Fetchly**.
- Automated `ytdl-daemon` launch on Desktop startup and implemented real `TcpDaemonEngine` on Android.

## [0.1.0] - 2026-12-29

### Added
- Local Light & Dark Web Studio (`ytdl` / `ytdl web`) bound to `127.0.0.1`.
- Full-screen Textual TUI (`ytdl tui`).
- Power-user Typer CLI (`ytdl download`, `resume`, `history`, `auth`, `config`, `doctor`).
- Resumable HTTP `Range` download engine, multi-backend racing, lossless `ffmpeg` muxing, and tagged MP3 export.
