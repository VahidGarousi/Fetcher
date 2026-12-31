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
import dev.ytdl.shared.model.ResolvedMedia
import dev.ytdl.shared.model.SimpleQualityPreset
import dev.ytdl.shared.model.ThemeMode
import dev.ytdl.shared.model.ThemePreset
import dev.ytdl.shared.model.VideoFilter
import dev.ytdl.shared.model.VideoFormatOption
import dev.ytdl.shared.model.deriveYouTubeThumbnail
import dev.ytdl.shared.model.isPlaylistUrl
import dev.ytdl.shared.mvi.DownloaderIntent
import dev.ytdl.shared.mvi.DownloaderReducer
import dev.ytdl.shared.mvi.DownloaderState
import dev.ytdl.shared.theme.docBoxPalette
import dev.ytdl.shared.theme.fetchlyPalette
import dev.ytdl.shared.theme.resolvePalette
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
        state = DownloaderReducer.reduce(state, DownloaderIntent.SetThemePreset(ThemePreset.DOCBOX))
        state = DownloaderReducer.reduce(state, DownloaderIntent.SetThemeMode(ThemeMode.LIGHT))
        state = DownloaderReducer.reduce(state, DownloaderIntent.SetSpeedLimitKbps(-5))

        assertTrue(state.addDialogOpen)
        assertEquals("https://youtu.be/abc", state.draft.url)
        assertEquals(OutputMode.AUDIO_COPY, state.draft.outputMode)
        assertTrue(state.draft.dualSubs)
        assertEquals(AppLanguage.FA, state.settings.language)
        assertEquals(ThemePreset.DOCBOX, state.settings.themePreset)
        assertEquals(ThemeMode.LIGHT, state.settings.themeMode)
        assertEquals(0, state.settings.speedLimitKbps)
    }

    @Test
    fun resolvesDocBoxAndFetchlyPalettes() {
        assertEquals(docBoxPalette(ThemeMode.LIGHT), resolvePalette(ThemePreset.DOCBOX, ThemeMode.LIGHT))
        assertEquals(docBoxPalette(ThemeMode.DARK), resolvePalette(ThemePreset.DOCBOX, ThemeMode.DARK))
        assertEquals(fetchlyPalette(ThemeMode.LIGHT), resolvePalette(ThemePreset.FETCHLY, ThemeMode.LIGHT))
        assertTrue(docBoxPalette(ThemeMode.LIGHT).isLight)
        assertFalse(docBoxPalette(ThemeMode.DARK).isLight)
    }

    @Test
    fun playlistDetectionAndPerItemOverrides() {
        assertTrue(isPlaylistUrl("https://www.youtube.com/playlist?list=PL123"))
        assertTrue(isPlaylistUrl("https://www.youtube.com/watch?v=abc&list=PL123"))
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
}
