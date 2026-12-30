package dev.ytdl.shared

import dev.ytdl.shared.i18n.localizeDigits
import dev.ytdl.shared.i18n.stringsFor
import dev.ytdl.shared.model.AppLanguage
import dev.ytdl.shared.model.DownloadCategory
import dev.ytdl.shared.model.DownloadJob
import dev.ytdl.shared.model.JobStatus
import dev.ytdl.shared.model.OutputMode
import dev.ytdl.shared.mvi.DownloaderIntent
import dev.ytdl.shared.mvi.DownloaderReducer
import dev.ytdl.shared.mvi.DownloaderState
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertTrue

class DownloaderReducerTest {
    @Test
    fun filtersByCategoryAndSearch() {
        val jobs = listOf(
            DownloadJob(id = "1", url = "https://a", title = "Kotlin Talk", category = DownloadCategory.VIDEO),
            DownloadJob(id = "2", url = "https://b", title = "Piano Track", category = DownloadCategory.AUDIO),
        )
        val loaded = DownloaderReducer.reduce(DownloaderState(), DownloaderIntent.JobsLoaded(jobs, connected = true))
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
        state = DownloaderReducer.reduce(state, DownloaderIntent.SetSpeedLimitKbps(-5))

        assertTrue(state.addDialogOpen)
        assertEquals("https://youtu.be/abc", state.draft.url)
        assertEquals(OutputMode.AUDIO_COPY, state.draft.outputMode)
        assertTrue(state.draft.dualSubs)
        assertEquals(AppLanguage.FA, state.settings.language)
        assertEquals(0, state.settings.speedLimitKbps)
    }

    @Test
    fun persianStringsAndDigits() {
        assertTrue(stringsFor(AppLanguage.FA).isRtl)
        assertFalse(stringsFor(AppLanguage.EN).isRtl)
        assertEquals("۴۲%", localizeDigits("42%", usePersian = true))
        assertEquals("42%", localizeDigits("42%", usePersian = false))
    }

    @Test
    fun jobProgressAndActiveFlag() {
        val active = DownloadJob(id = "1", url = "u", title = "t", status = JobStatus.DOWNLOADING, downloadedBytes = 50, totalBytes = 100)
        assertTrue(active.isActive)
        assertEquals(0.5f, active.progress)

        val done = active.copy(status = JobStatus.COMPLETED, downloadedBytes = 100)
        assertFalse(done.isActive)
        assertEquals(1.0f, done.progress)
    }
}
