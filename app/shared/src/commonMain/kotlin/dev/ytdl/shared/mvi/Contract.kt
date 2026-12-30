package dev.ytdl.shared.mvi

import dev.ytdl.shared.model.AddJobDraft
import dev.ytdl.shared.model.AppLanguage
import dev.ytdl.shared.model.AppSettings
import dev.ytdl.shared.model.DownloadCategory
import dev.ytdl.shared.model.DownloadJob
import dev.ytdl.shared.model.OutputMode
import dev.ytdl.shared.model.PostAction
import dev.ytdl.shared.model.RankingProfile
import dev.ytdl.shared.model.ResolvedMedia
import dev.ytdl.shared.model.VideoFilter

data class DownloaderState(
    val isLoading: Boolean = false,
    val daemonConnected: Boolean = false,
    val jobs: List<DownloadJob> = emptyList(),
    val selectedCategory: DownloadCategory = DownloadCategory.ALL,
    val searchQuery: String = "",
    val addDialogOpen: Boolean = false,
    val settingsOpen: Boolean = false,
    val draft: AddJobDraft = AddJobDraft(),
    val settings: AppSettings = AppSettings(),
    val errorMessage: String? = null,
) {
    val visibleJobs: List<DownloadJob>
        get() = jobs.filter { job ->
            val catMatch = selectedCategory == DownloadCategory.ALL || job.category == selectedCategory
            val q = searchQuery.trim().lowercase()
            val textMatch = q.isEmpty() ||
                job.title.lowercase().contains(q) ||
                job.url.lowercase().contains(q)
            catMatch && textMatch
        }

    val activeCount: Int
        get() = jobs.count { it.isActive }
}

sealed interface DownloaderIntent {
    data object Refresh : DownloaderIntent
    data class SelectCategory(val category: DownloadCategory) : DownloaderIntent
    data class UpdateSearch(val query: String) : DownloaderIntent
    data class OpenAddDialog(val prefillUrl: String = "") : DownloaderIntent
    data object CloseAddDialog : DownloaderIntent
    data class UpdateDraftUrl(val url: String) : DownloaderIntent
    data object FetchUrl : DownloaderIntent
    data class UrlResolved(val media: ResolvedMedia) : DownloaderIntent
    data class FetchFailed(val message: String) : DownloaderIntent
    data class UpdateDraftVideoFilter(val filter: VideoFilter) : DownloaderIntent
    data class SelectVideoFormat(val formatId: String?) : DownloaderIntent
    data class SelectAudioFormat(val formatId: String?) : DownloaderIntent
    data class ToggleSubtitleLang(val lang: String) : DownloaderIntent
    data class UpdateDraftQuality(val quality: String) : DownloaderIntent
    data class UpdateDraftProfile(val profile: RankingProfile) : DownloaderIntent
    data class UpdateDraftOutputMode(val mode: OutputMode) : DownloaderIntent
    data class UpdateDraftSubLangs(val langs: String) : DownloaderIntent
    data class ToggleDraftDualSubs(val enabled: Boolean) : DownloaderIntent
    data class ToggleDraftEmbedSubs(val enabled: Boolean) : DownloaderIntent
    data class ToggleDraftEmbedChapters(val enabled: Boolean) : DownloaderIntent
    data class ToggleDraftSubBom(val enabled: Boolean) : DownloaderIntent
    data object SubmitDraft : DownloaderIntent
    data class PauseJob(val jobId: String) : DownloaderIntent
    data class ResumeJob(val jobId: String) : DownloaderIntent
    data class CancelJob(val jobId: String) : DownloaderIntent
    data class RemoveJob(val jobId: String) : DownloaderIntent
    data class OpenSettings(val open: Boolean) : DownloaderIntent
    data class SetLanguage(val language: AppLanguage) : DownloaderIntent
    data class SetPersianDigits(val enabled: Boolean) : DownloaderIntent
    data class SetSpeedLimitKbps(val kbps: Int) : DownloaderIntent
    data class SetProxyUrl(val proxyUrl: String) : DownloaderIntent
    data class SetPostAction(val action: PostAction) : DownloaderIntent
    data object DismissError : DownloaderIntent

    // Internal state-reduction messages produced by async engine calls.
    data class JobsLoaded(val jobs: List<DownloadJob>, val connected: Boolean) : DownloaderIntent
    data class SettingsLoaded(val settings: AppSettings) : DownloaderIntent
    data class EngineFailed(val message: String) : DownloaderIntent
}

sealed interface DownloaderEffect {
    data class ShowMessage(val message: String) : DownloaderEffect
    data class OpenFolder(val path: String) : DownloaderEffect
    data class NotifyComplete(val title: String, val body: String) : DownloaderEffect
}

object DownloaderReducer {
    fun reduce(state: DownloaderState, intent: DownloaderIntent): DownloaderState = when (intent) {
        DownloaderIntent.Refresh -> state.copy(isLoading = true, errorMessage = null)
        is DownloaderIntent.SelectCategory -> state.copy(selectedCategory = intent.category)
        is DownloaderIntent.UpdateSearch -> state.copy(searchQuery = intent.query)
        is DownloaderIntent.OpenAddDialog -> state.copy(
            addDialogOpen = true,
            draft = if (intent.prefillUrl.isNotBlank()) state.draft.copy(url = intent.prefillUrl) else state.draft,
        )
        DownloaderIntent.CloseAddDialog -> state.copy(addDialogOpen = false)
        is DownloaderIntent.UpdateDraftUrl -> state.copy(
            draft = state.draft.copy(
                url = intent.url,
                fetchError = null,
                resolvedMedia = if (intent.url != state.draft.url) null else state.draft.resolvedMedia,
                selectedVideoId = if (intent.url != state.draft.url) null else state.draft.selectedVideoId,
                selectedAudioId = if (intent.url != state.draft.url) null else state.draft.selectedAudioId,
            )
        )
        DownloaderIntent.FetchUrl -> state.copy(
            draft = state.draft.copy(isFetching = true, fetchError = null)
        )
        is DownloaderIntent.UrlResolved -> {
            val firstVideo = intent.media.videos.firstOrNull { !it.hasDrm } ?: intent.media.videos.firstOrNull()
            val firstAudio = intent.media.audios.firstOrNull()
            val availSubs = intent.media.subtitles.map { it.lang }.distinct()
            val defaultSubs = listOf("fa", "en").filter { it in availSubs }
            state.copy(
                draft = state.draft.copy(
                    isFetching = false,
                    fetchError = null,
                    resolvedMedia = intent.media,
                    title = intent.media.title,
                    mediaId = intent.media.videoId.ifBlank { null },
                    selectedVideoId = firstVideo?.formatId,
                    selectedAudioId = firstAudio?.formatId,
                    subLangs = if (defaultSubs.isNotEmpty()) defaultSubs.joinToString(",") else state.draft.subLangs,
                )
            )
        }
        is DownloaderIntent.FetchFailed -> state.copy(
            draft = state.draft.copy(isFetching = false, fetchError = intent.message)
        )
        is DownloaderIntent.UpdateDraftVideoFilter -> {
            val filtered = state.draft.copy(videoFilter = intent.filter).filteredVideos
            val keep = filtered.any { it.formatId == state.draft.selectedVideoId }
            state.copy(
                draft = state.draft.copy(
                    videoFilter = intent.filter,
                    selectedVideoId = if (keep) state.draft.selectedVideoId else filtered.firstOrNull()?.formatId,
                )
            )
        }
        is DownloaderIntent.SelectVideoFormat -> state.copy(
            draft = state.draft.copy(selectedVideoId = intent.formatId)
        )
        is DownloaderIntent.SelectAudioFormat -> state.copy(
            draft = state.draft.copy(selectedAudioId = intent.formatId)
        )
        is DownloaderIntent.ToggleSubtitleLang -> {
            val current = state.draft.subLangs.split(',').map { it.trim() }.filter { it.isNotEmpty() }.toMutableList()
            if (intent.lang in current) current.remove(intent.lang) else current.add(intent.lang)
            state.copy(draft = state.draft.copy(subLangs = current.joinToString(",")))
        }
        is DownloaderIntent.UpdateDraftQuality -> state.copy(draft = state.draft.copy(quality = intent.quality))
        is DownloaderIntent.UpdateDraftProfile -> state.copy(draft = state.draft.copy(rankingProfile = intent.profile))
        is DownloaderIntent.UpdateDraftOutputMode -> state.copy(draft = state.draft.copy(outputMode = intent.mode))
        is DownloaderIntent.UpdateDraftSubLangs -> state.copy(draft = state.draft.copy(subLangs = intent.langs))
        is DownloaderIntent.ToggleDraftDualSubs -> state.copy(draft = state.draft.copy(dualSubs = intent.enabled))
        is DownloaderIntent.ToggleDraftEmbedSubs -> state.copy(draft = state.draft.copy(embedSubs = intent.enabled))
        is DownloaderIntent.ToggleDraftEmbedChapters -> state.copy(draft = state.draft.copy(embedChapters = intent.enabled))
        is DownloaderIntent.ToggleDraftSubBom -> state.copy(draft = state.draft.copy(subBom = intent.enabled))
        DownloaderIntent.SubmitDraft -> state.copy(addDialogOpen = false, isLoading = true, errorMessage = null)
        is DownloaderIntent.PauseJob,
        is DownloaderIntent.ResumeJob,
        is DownloaderIntent.CancelJob,
        is DownloaderIntent.RemoveJob,
        -> state.copy(errorMessage = null)
        is DownloaderIntent.OpenSettings -> state.copy(settingsOpen = intent.open)
        is DownloaderIntent.SetLanguage -> state.copy(settings = state.settings.copy(language = intent.language))
        is DownloaderIntent.SetPersianDigits -> state.copy(settings = state.settings.copy(usePersianDigits = intent.enabled))
        is DownloaderIntent.SetSpeedLimitKbps -> state.copy(
            settings = state.settings.copy(speedLimitKbps = intent.kbps.coerceAtLeast(0))
        )
        is DownloaderIntent.SetProxyUrl -> state.copy(settings = state.settings.copy(proxyUrl = intent.proxyUrl))
        is DownloaderIntent.SetPostAction -> state.copy(settings = state.settings.copy(postAction = intent.action))
        DownloaderIntent.DismissError -> state.copy(errorMessage = null)
        is DownloaderIntent.JobsLoaded -> state.copy(
            isLoading = false,
            daemonConnected = intent.connected,
            jobs = intent.jobs,
        )
        is DownloaderIntent.SettingsLoaded -> state.copy(settings = intent.settings)
        is DownloaderIntent.EngineFailed -> state.copy(
            isLoading = false,
            daemonConnected = false,
            errorMessage = intent.message,
        )
    }
}
