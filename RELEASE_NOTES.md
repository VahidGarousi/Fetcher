# Fetchly v1.3.4

Introduces the **new Fetchly app logo on every platform**, a **built-in toggleable system tray icon**, **native Omarchy notifications**, **single-instance desktop window guard**, and the **Linux in-app updater restart fix**.

## Downloads

Pick your build from **Assets** below (or visit the [Download & Guide Page](https://vahidgarousi.github.io/Fetchly/)).

> **Android note:** Signed with Fetchly's release keystore (`androidApp-release.apk`). If you already installed `v1.3.3`, you can update seamlessly in-place via **Updates → Download update**. *(Coming from an older `androidApp-debug.apk`? Uninstall it once first.)*

## Highlights in v1.3.4

- **New Fetchly Logo Everywhere:** Custom vector adaptive icon + Material You monochrome icon on Android, multi-size `.ico` / `.icns` / `.png` on Desktop, window & tray icons, in-app `FetchlyLogoMark`, and web favicon.
- **Built-In System Tray Icon:** Toggle **Show system tray icon** in Settings to keep downloads running in the background with live queue counts, **Open Fetchly**, **Open Downloads**, and **Quit Fetchly** (works natively on Omarchy/Hyprland/KDE/GNOME via `StatusNotifierItem` as well as Windows/macOS).
- **Linux Self-Updater Restart Fix:** Relaunches via a detached transient `systemd-run --user` unit so restarting after an in-app update works reliably on Omarchy/uwsm and systemd desktops.
- **Single-Instance Guard:** Clicking Fetchly while it's already running focuses or wakes the existing window instead of opening duplicates.
- **Native Omarchy Notifications:** Uses `omarchy-notification-send` with the Fetchly glyph, image thumbnails, failure alerts, and click-to-open.
- **Dependency Upgrades:** Kotlin `2.5.0`, Compose Multiplatform `1.13.0`, Material3 `1.13.0`, and `compileSdk 37.1`.
