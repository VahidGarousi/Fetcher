# ytdl — KMP + Compose Multiplatform App (MVI)

Cross-platform client built with **Kotlin Multiplatform (KMP)**, **Compose Multiplatform (CMP)**, and strict **MVI** unidirectional data flow (`DownloaderState`, `DownloaderIntent`, `DownloaderEffect`, pure `DownloaderReducer`, and `DownloaderStore`).

## Targets

- **`:shared`** — Shared MVI core, `DownloaderEngine` contract, English (LTR) & Persian (RTL) i18n, Persian digit toggle, Material 3 palette + live Omarchy `colors.toml` theme reader (Linux).
- **`:desktopApp`** — Standalone desktop app for **Linux (Omarchy)** and **macOS** talking to `ytdl daemon` over `$XDG_RUNTIME_DIR/ytdl.sock` (no browser tab required).
- **`:androidApp`** — Android client shell backed by the same `DownloaderEngine` contract (ready for remote daemon companion TCP or an on-device `youtubedl-android` adapter).

## Prerequisites

- JDK 21 (verified locally with Temurin 21)
- Gradle 9.x (or generate a wrapper with `gradle wrapper --gradle-version 9.9.4`)
- Android SDK (`ANDROID_HOME`) for `:androidApp`
- `ytdl daemon` running for live desktop downloads

## Build & Export Commands

Gradle (`settings.gradle.kts`, `build.gradle.kts`, `gradlew`, `gradle/`) lives at the **repository root** so Android Studio detects the project automatically when you open `/home/vahid/workspace/project/downloader`.

Run commands from the repository root:

```bash
# Run shared MVI unit tests
./gradlew :shared:desktopTest

# Run desktop app (Linux / macOS)
./gradlew :desktopApp:run

# Export native packages
./gradlew :desktopApp:packageAppImage   # Linux AppImage
./gradlew :desktopApp:packageDeb        # Linux .deb
./gradlew :desktopApp:packageDmg        # macOS .dmg (build on macOS)

# Build Android debug APK
./gradlew :androidApp:assembleDebug
```

## Omarchy Bar Plugin

The companion Quickshell bar widget lives in `../omarchy-plugin/`:

```bash
omarchy plugin validate ../omarchy-plugin
cp -a ../omarchy-plugin ~/.config/omarchy/plugins/vahid.downloader
omarchy-shell shell rescanPlugins
omarchy plugin enable vahid.downloader
```
