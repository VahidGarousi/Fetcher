# Fetchly v1.3.3

First release with a **signed Android release APK (`androidApp-release.apk`)**, plus everything from v1.3.2 (**in-app APK self-updates on Android**, **Android edge-to-edge**, **bundled Vazirmatn Persian font**, and **responsive mobile cards**).

## Downloads

Pick your build from **Assets** below (or visit the [Download & Guide Page](https://vahidgarousi.github.io/Fetchly/)).

> **Android upgrade note:** Because this release switches from a debug-signed APK (`androidApp-debug.apk`) to a release-signed APK (`androidApp-release.apk`), please **uninstall the old debug app once** before installing `v1.3.3`. All future updates will install seamlessly in-place via **Updates → Download update**.

## Highlights in v1.3.3

- **Signed Android Release APK:** Built and signed in CI with Fetchly's dedicated release keystore (`androidApp-release.apk`, no longer debug-signed).
- **Android In-App Self-Updater:** Same smooth experience as Desktop — checks GitHub Releases, downloads `.apk` with live progress & speed, verifies SHA-256, and hands it to Android's package installer via `FileProvider`.
- **Android Edge-to-Edge:** Theme-matched transparent status/navigation bars and `safeDrawing` insets so nothing overlaps notches or gesture bars.
- **Vazirmatn for Persian:** Bundled `Regular`, `Medium`, and `Bold` weights used across Persian RTL and on the `فارسی` language toggle.
- **Responsive Mobile Cards:** `Play` / `Folder` / `Pause` actions stack neatly under titles on narrow phone screens.
