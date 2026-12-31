package dev.ytdl.shared

import dev.ytdl.shared.i18n.localizeDigits
import dev.ytdl.shared.i18n.stringsFor
import dev.ytdl.shared.model.AppLanguage
import dev.ytdl.shared.model.AudioFormatOption
import dev.ytdl.shared.model.DownloadCategory
import dev.ytdl.shared.model.DownloadJob
import dev.ytdl.shared.model.JobStatus
import dev.ytdl.shared.model.OutputMode
import dev.ytdl.shared.model.QueueView
import dev.ytdl.shared.model.RankingProfile
import dev.ytdl.shared.model.ResolvedMedia
import dev.ytdl.shared.model.SimpleQualityPreset
import dev.ytdl.shared.model.ThemeMode
import dev.ytdl.shared.model.UpdatePreferences
import dev.ytdl.shared.model.UpdateReceipt
import dev.ytdl.shared.model.UpdateStatus
import dev.ytdl.shared.model.VideoFilter
import dev.ytdl.shared.model.VideoFormatOption
import dev.ytdl.shared.model.deriveYouTubeThumbnail
import dev.ytdl.shared.model.isPlaylistUrl
import dev.ytdl.shared.mvi.DownloaderIntent
import dev.ytdl.shared.mvi.DownloaderReducer
import dev.ytdl.shared.mvi.DownloaderState
import dev.ytdl.shared.theme.fetchlyPalette
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertTrue

class DownloaderReducerTest {
    @Test
    fun filtersByViewCategoryAndSearch() {
        val jobs = listOf(
            DownloadJob(id = "1", url = "https://a", title = "Kotlin Talk", category = DownloadCategory.VIDEO, status = JobStatus.DOWNLOADING),
            DownloadJob(id = "2", url = "https://b", title = "Piano Track", category = DownloadCategory.AUDIO, status = JobStatus.COMPLETED),
        )
        val loaded = DownloaderReducer.reduce(DownloaderState(), DownloaderIntent.JobsLoaded(jobs, connected = true))

        val activeOnly = DownloaderReducer.reduce(loaded, DownloaderIntent.SelectView(QueueView.ACTIVE))
        assertEquals(listOf("1"), activeOnly.visibleJobs.map { it.id })

        val doneOnly = DownloaderReducer.reduce(loaded, DownloaderIntent.SelectView(QueueView.DONE))
        assertEquals(listOf("2"), doneOnly.visibleJobs.map { it.id })

        val audioOnly = DownloaderReducer.reduce(loaded, DownloaderIntent.SelectCategory(DownloadCategory.AUDIO))
        assertEquals(listOf("2"), audioOnly.visibleJobs.map { it.id })

        val searched = DownloaderReducer.reduce(loaded, DownloaderIntent.UpdateSearch("kotlin"))
        assertEquals(listOf("1"), searched.visibleJobs.map { it.id })
    }

    @Test
    fun updatesDraftAndSettingsImmutably() {
        var state = DownloaderState()
        state = DownloaderReducer.reduce(state, DownloaderIntent.OpenAddDialog("https://youtu.be/abc"))
        state = DownloaderReducer.reduce(state, DownloaderIntent.UpdateDraftOutputMode(OutputMode.AUDIO_COPY))
        state = DownloaderReducer.reduce(state, DownloaderIntent.ToggleDraftDualSubs(true))
        state = DownloaderReducer.reduce(state, DownloaderIntent.SetLanguage(AppLanguage.FA))
        state = DownloaderReducer.reduce(state, DownloaderIntent.SetThemeMode(ThemeMode.LIGHT))
        state = DownloaderReducer.reduce(state, DownloaderIntent.SetSpeedLimitKbps(-5))

        assertTrue(state.addDialogOpen)
        assertEquals("https://youtu.be/abc", state.draft.url)
        assertEquals(OutputMode.AUDIO_COPY, state.draft.outputMode)
        assertTrue(state.draft.dualSubs)
        assertEquals(AppLanguage.FA, state.settings.language)
        assertEquals(ThemeMode.LIGHT, state.settings.themeMode)
        assertEquals(0, state.settings.speedLimitKbps)
    }

    @Test
    fun resolvesFetchlyLightAndDarkPalettes() {
        assertTrue(fetchlyPalette(ThemeMode.LIGHT).isLight)
        assertFalse(fetchlyPalette(ThemeMode.DARK).isLight)
    }

    @Test
    fun playlistDetectionAndPerItemOverrides() {
        assertTrue(isPlaylistUrl("https://www.youtube.com/playlist?list=PL123"))
        assertFalse(isPlaylistUrl("https://www.youtube.com/watch?v=abc&list=PL123"))
        assertFalse(isPlaylistUrl("https://www.youtube.com/watch?v=abc"))

        var state = DownloaderReducer.reduce(
            DownloaderState(),
            DownloaderIntent.PlaylistLoaded(listOf("https://youtu.be/1", "https://youtu.be/2")),
        )
        assertTrue(state.playlistDialogOpen)
        assertEquals(2, state.playlistDraft.selectedCount)

        state = DownloaderReducer.reduce(state, DownloaderIntent.SetPlaylistItemPreset(1, SimpleQualityPreset.AUDIO_MP3))
        assertEquals(SimpleQualityPreset.FULL_HD, state.playlistDraft.items[0].preset)
        assertEquals(SimpleQualityPreset.AUDIO_MP3, state.playlistDraft.items[1].preset)
        assertTrue(state.playlistDraft.items[1].isCustomOverride)

        state = DownloaderReducer.reduce(state, DownloaderIntent.TogglePlaylistItemChecked(0))
        assertEquals(1, state.playlistDraft.selectedCount)
    }

    @Test
    fun derivesYouTubeThumbnails() {
        assertEquals(
            "https://i.ytimg.com/vi/dQw4w9WgXcQ/mqdefault.jpg",
            deriveYouTubeThumbnail("https://www.youtube.com/watch?v=dQw4w9WgXcQ"),
        )
        assertEquals(
            "https://i.ytimg.com/vi/abc123XYZ/mqdefault.jpg",
            deriveYouTubeThumbnail("https://youtu.be/abc123XYZ?t=10"),
        )
        assertEquals(null, deriveYouTubeThumbnail("https://example.com/file.mp4"))
    }

    @Test
    fun prefersMediaFileOverSubtitlesAndFormatsSize() {
        val job = DownloadJob(
            id = "1",
            url = "https://www.youtube.com/watch?v=XprUPQyZZEA",
            title = "Ship an app",
            status = JobStatus.COMPLETED,
            downloadedBytes = 220_171_600L,
            outputPaths = listOf("/tmp/video.fa.srt", "/tmp/video.mkv"),
        )
        assertEquals("/tmp/video.mkv", job.primaryMediaPath)
        assertEquals("209.9 MB", job.formattedSize)
    }

    @Test
    fun formatsLiveSpeedAndEta() {
        val job = DownloadJob(
            id = "2",
            url = "https://www.youtube.com/watch?v=abc",
            title = "Live",
            status = JobStatus.DOWNLOADING,
            downloadedBytes = 10_000_000L,
            totalBytes = 100_000_000L,
            speedBps = 2.0 * 1024.0 * 1024.0,
        )
        assertEquals("2.0 MB/s", job.formattedSpeed)
        assertEquals("42s left", job.formattedEta)
    }

    @Test
    fun persianStringsAndDigits() {
        assertEquals("Fetchly", stringsFor(AppLanguage.EN).appTitle)
        assertTrue(stringsFor(AppLanguage.FA).isRtl)
        assertFalse(stringsFor(AppLanguage.EN).isRtl)
        assertEquals("۴۲%", localizeDigits("42%", usePersian = true))
        assertEquals("42%", localizeDigits("42%", usePersian = false))
    }

    @Test
    fun fetchUrlSelectsFormatsFiltersAndBuildsQualitySpec() {
        val media = ResolvedMedia(
            videoId = "abc",
            title = "Sample",
            url = "https://youtu.be/abc",
            videos = listOf(
                VideoFormatOption("137", "mp4", "video", "1080p", vcodecFamily = "h264", filesize = 40_000_000),
                VideoFormatOption("18", "mp4", "progressive", "360p", vcodecFamily = "h264", filesize = 10_000_000),
            ),
            audios = listOf(
                AudioFormatOption("251", "webm", acodecFamily = "opus", abrKbps = 160.0, language = "en", isOriginalAudio = true, filesize = 4_000_000),
            ),
        )
        var state = DownloaderReducer.reduce(DownloaderState(), DownloaderIntent.UpdateDraftUrl("https://youtu.be/abc"))
        state = DownloaderReducer.reduce(state, DownloaderIntent.FetchUrl)
        assertTrue(state.draft.isFetching)
        state = DownloaderReducer.reduce(state, DownloaderIntent.UrlResolved(media))
        assertFalse(state.draft.isFetching)
        assertEquals("fmt:137+251", state.draft.effectiveQualitySpec)
        assertEquals(44_000_000L, state.draft.estimatedBytes)

        state = DownloaderReducer.reduce(state, DownloaderIntent.UpdateDraftVideoFilter(VideoFilter.WITH_SOUND))
        assertEquals(listOf("18"), state.draft.filteredVideos.map { it.formatId })
        assertEquals("fmt:18", state.draft.effectiveQualitySpec)
        assertEquals(10_000_000L, state.draft.estimatedBytes)
    }

    @Test
    fun compatibilityDefaultsToH264AndSupportsProfileSwitchAndVideoOnly() {
        val media = ResolvedMedia(
            videoId = "xyz",
            title = "Codec Test",
            url = "https://youtu.be/xyz",
            videos = listOf(
                VideoFormatOption("401", "mp4", "video", "2160p", vcodecFamily = "av1", filesize = 900_000_000),
                VideoFormatOption("399", "mp4", "video", "1080p", vcodecFamily = "av1", filesize = 180_000_000),
                VideoFormatOption("137", "mp4", "video", "1080p", vcodecFamily = "h264", filesize = 260_000_000),
            ),
            audios = listOf(
                AudioFormatOption("251", "webm", acodecFamily = "opus", abrKbps = 160.0, isOriginalAudio = true, filesize = 28_000_000),
                AudioFormatOption("140", "m4a", acodecFamily = "aac", abrKbps = 128.0, isOriginalAudio = true, filesize = 22_000_000),
            ),
        )
        var state = DownloaderReducer.reduce(DownloaderState(), DownloaderIntent.UpdateDraftUrl("https://youtu.be/xyz"))
        assertEquals(RankingProfile.COMPATIBILITY, state.draft.rankingProfile)

        state = DownloaderReducer.reduce(state, DownloaderIntent.UrlResolved(media))
        // Default COMPATIBILITY picks H.264 1080p + AAC m4a -> MP4 container
        assertEquals("137", state.draft.selectedVideoId)
        assertEquals("140", state.draft.selectedAudioId)
        assertEquals("MP4", state.draft.estimatedContainer)

        // Switching to QUALITY picks 4K AV1 + Opus
        state = DownloaderReducer.reduce(state, DownloaderIntent.UpdateDraftProfile(RankingProfile.QUALITY))
        assertEquals("401", state.draft.selectedVideoId)
        assertEquals("251", state.draft.selectedAudioId)
        assertEquals("MKV", state.draft.estimatedContainer)

        // Selecting None (Video only) removes audio from spec & estimate
        state = DownloaderReducer.reduce(state, DownloaderIntent.SelectAudioFormat(null))
        assertEquals("fmt:401", state.draft.effectiveQualitySpec)
        assertEquals(900_000_000L, state.draft.estimatedBytes)

        // Toggling subtitle chips updates includeSubs
        state = DownloaderReducer.reduce(state, DownloaderIntent.UpdateDraftSubLangs("en"))
        state = DownloaderReducer.reduce(state, DownloaderIntent.ToggleSubtitleLang("en"))
        assertFalse(state.draft.includeSubs)
        state = DownloaderReducer.reduce(state, DownloaderIntent.ToggleSubtitleLang("fa"))
        assertTrue(state.draft.includeSubs)
        assertEquals("fa", state.draft.subLangs)
    }

    @Test
    fun detectsPlatformsAndInstagramKinds() {
        assertEquals("youtube", dev.ytdl.shared.model.detectPlatform("https://www.youtube.com/watch?v=abc"))
        assertEquals("instagram", dev.ytdl.shared.model.detectPlatform("https://www.instagram.com/reel/C12345/"))
        assertEquals("instagram", dev.ytdl.shared.model.detectPlatform("https://instagr.am/p/C98765/"))
        assertEquals("tiktok", dev.ytdl.shared.model.detectPlatform("https://vm.tiktok.com/abc/"))
        assertEquals("twitter", dev.ytdl.shared.model.detectPlatform("https://x.com/user/status/123"))
        assertEquals("reddit", dev.ytdl.shared.model.detectPlatform("https://www.reddit.com/r/kotlin/"))
        assertEquals("generic", dev.ytdl.shared.model.detectPlatform("https://example.com/file.mp4"))

        assertEquals("Instagram", dev.ytdl.shared.model.platformDisplayLabel("instagram"))
        assertEquals("X", dev.ytdl.shared.model.platformDisplayLabel("twitter"))
        assertTrue(dev.ytdl.shared.model.isInstagramCarouselUrl("https://www.instagram.com/p/ABC/"))
        assertFalse(dev.ytdl.shared.model.isInstagramCarouselUrl("https://www.instagram.com/reel/ABC/"))
        assertTrue(dev.ytdl.shared.model.isInstagramStoryUrl("https://www.instagram.com/stories/user/123/"))
        assertTrue(dev.ytdl.shared.model.isInstagramStoryUrl("https://www.instagram.com/stories/highlights/456/"))
    }

    @Test
    fun tracksUpdatesReceiptsCookiesAndErrorDiagnosis() {
        var state = DownloaderState()
        val update = UpdateStatus(
            appVersion = "0.4.0",
            appLatest = "0.4.1",
            appUpdateAvailable = true,
            engineVersion = "2026.12.12",
            engineLatest = "2026.12.20",
            engineUpdateAvailable = true,
        )
        state = DownloaderReducer.reduce(state, DownloaderIntent.CheckUpdates)
        assertTrue(state.isCheckingUpdates)
        state = DownloaderReducer.reduce(state, DownloaderIntent.UpdatesLoaded(update))
        assertFalse(state.isCheckingUpdates)
        assertTrue(state.updateStatus.hasAnyUpdate)
        assertFalse(state.updateBannerDismissed)

        state = DownloaderReducer.reduce(state, DownloaderIntent.DismissUpdateBanner)
        assertTrue(state.updateBannerDismissed)

        state = DownloaderReducer.reduce(state, DownloaderIntent.UpdateEngine)
        assertTrue(state.isUpdatingEngine)
        state = DownloaderReducer.reduce(
            state,
            DownloaderIntent.EngineUpdateFinished(
                UpdateReceipt(status = "verified", previousVersion = "2026.12.12", newVersion = "2026.12.20", message = "Updated")
            ),
        )
        assertFalse(state.isUpdatingEngine)
        assertFalse(state.updateStatus.engineUpdateAvailable)
        assertEquals("2026.12.20", state.updateStatus.engineVersion)

        state = DownloaderReducer.reduce(
            state,
            DownloaderIntent.FetchFailed(
                message = "Sign in to confirm",
                errorKind = "auth_required",
                errorHint = "Select browser cookies",
                suggestEngineUpdate = true,
                suggestCookies = true,
            ),
        )
        assertEquals("auth_required", state.draft.fetchErrorKind)
        assertTrue(state.draft.suggestCookies)
        assertFalse(state.draft.showRawFetchError)
        state = DownloaderReducer.reduce(state, DownloaderIntent.ToggleRawFetchError(true))
        assertTrue(state.draft.showRawFetchError)
        state = DownloaderReducer.reduce(state, DownloaderIntent.SetBrowserCookies("firefox"))
        assertEquals("firefox", state.updateStatus.cookiesFromBrowser)

        state = DownloaderReducer.reduce(state, DownloaderIntent.OpenUpdatesDialog(true))
        assertTrue(state.updatesDialogOpen)
        state = DownloaderReducer.reduce(
            state,
            DownloaderIntent.SetUpdatePrefs(UpdatePreferences(enginePrerelease = true, useProxy = true)),
        )
        assertTrue(state.updatePrefs.enginePrerelease)
        assertTrue(state.updatePrefs.useProxy)
        state = DownloaderReducer.reduce(state, DownloaderIntent.RunUpdates(install = false))
        assertTrue(state.isCheckingUpdates)
        state = DownloaderReducer.reduce(state, DownloaderIntent.RunUpdates(install = true))
        assertTrue(state.isUpdatingEngine)
    }
}
