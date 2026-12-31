# Tasks

## 1. Python backend media categories
- [x] 1.1 Update `CATEGORY_EXTENSIONS`, `ALL_CATEGORIES`, and `classify_category` in `src/ytdl/segmented.py` to use `("video", "audio", "subtitles", "playlists")` with playlist detection and `"video"` default (removing `archives`, `documents`, `programs`, `other`).
- [x] 1.2 Ensure `src/ytdl/daemon.py` preserves valid media categories and maps legacy unknown categories to `"video"` in `add_job` and `list_jobs`.
- [x] 1.3 Update `tests/test_segmented.py` to cover `video`, `audio`, `subtitles`, `playlists`, and fallback to `video`.

## 2. Shared KMP/Compose MVI model & i18n
- [x] 2.1 Replace `DownloadCategory` entries in `app/shared/src/commonMain/kotlin/dev/ytdl/shared/model/Models.kt` with `ALL`, `VIDEO`, `AUDIO`, `SUBTITLES`, `PLAYLISTS`, and add `QueueView` (`ALL`, `ACTIVE`, `DONE`).
- [x] 2.2 Add `selectedView` and `SelectView` intent to `Contract.kt`, update `DownloaderReducer`, and combine status view + media category + search in `visibleJobs`.
- [x] 2.3 Add EN (LTR) and FA (RTL) strings for `QueueView` labels and updated `DownloadCategory` names in `Strings.kt`.
- [x] 2.4 Update `app/shared/src/commonMain/kotlin/dev/ytdl/shared/ui/DownloaderApp.kt` to use the calm Fetchly UX, Fetchly/DocBox/Omarchy themes (Dark/Light), single-video vs playlist batch flow with per-item customize detail, and quick Speed/When-Done controls.

## 3. Verification
- [x] 3.1 Update `DownloaderReducerTest.kt` to test `QueueView` filtering, combined view + category + search filtering, palettes, playlist overrides, and updated categories.
- [x] 3.2 Run `uv run pytest tests/test_segmented.py tests/test_daemon.py` and `ANDROID_HOME=/home/vahid/Android/Sdk ./gradlew :shared:desktopTest :desktopApp:assemble :androidApp:assembleDebug`.
- [x] 3.3 Validate and archive the OpenSpec change with `openspec validate media-download-manager-views`.
