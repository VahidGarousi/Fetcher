package dev.ytdl.shared.mvi

import dev.ytdl.shared.model.AddJobDraft
import dev.ytdl.shared.model.AppLanguage
import dev.ytdl.shared.model.AppSettings
import dev.ytdl.shared.model.DownloadCategory
import dev.ytdl.shared.model.DownloadJob
import dev.ytdl.shared.model.OutputMode
import dev.ytdl.shared.model.PlaylistDetails
import dev.ytdl.shared.model.PlaylistDraft
import dev.ytdl.shared.model.PlaylistItemDraft
import dev.ytdl.shared.model.PostAction
import dev.ytdl.shared.model.QueueView
import dev.ytdl.shared.model.RankingProfile
import dev.ytdl.shared.model.ResolvedMedia
import dev.ytdl.shared.model.SimpleQualityPreset
import dev.ytdl.shared.model.ThemeMode
import dev.ytdl.shared.model.ThemePreset
import dev.ytdl.shared.model.VideoFilter

data class DownloaderState(
    val isLoading: Boolean = false,
    val daemonConnected: Boolean = false,
    val jobs: List<DownloadJob> = emptyList(),
    val selectedView: QueueView = QueueView.ALL,
    val selectedCategory: DownloadCategory = DownloadCategory.ALL,
    val searchQuery: String = "",
    val addDialogOpen: Boolean = false,
    val playlistDialogOpen: Boolean = false,
    val settingsOpen: Boolean = false,
    val draft: AddJobDraft = AddJobDraft(),
    val playlistDraft: PlaylistDraft = PlaylistDraft(),
    val settings: AppSettings = AppSettings(),
    val errorMessage: String? = null,
) {
    val visibleJobs: List<DownloadJob>
        get() = jobs.filter { job ->
            val viewMatch = when (selectedView) {
                QueueView.ALL -> true
                QueueView.ACTIVE -> job.isOngoingGroup
                QueueView.DONE -> job.status.name == "COMPLETED"
            }
            val catMatch = selectedCategory == DownloadCategory.ALL || job.category == selectedCategory
            val q = searchQuery.trim().lowercase()
            val textMatch = q.isEmpty() ||
                job.title.lowercase().contains(q) ||
                job.url.lowercase().contains(q)
            viewMatch && catMatch && textMatch
        }

    val activeCount: Int get() = jobs.count { it.isActive }
    val ongoingCount: Int get() = jobs.count { it.isOngoingGroup }
    val doneCount: Int get() = jobs.count { it.status.name == "COMPLETED" }
}

sealed interface DownloaderIntent {
    data object Refresh : DownloaderIntent
    data class SelectView(val view: QueueView) : DownloaderIntent
    data class SelectCategory(val category: DownloadCategory) : DownloaderIntent
    data class UpdateSearch(val query: String) : DownloaderIntent
    data class OpenAddDialog(val prefillUrl: String = "") : DownloaderIntent
    data object CloseAddDialog : DownloaderIntent
    data class UpdateDraftUrl(val url: String) : DownloaderIntent
    data object SmartFetch : DownloaderIntent
    data object FetchUrl : DownloaderIntent
    data class UrlResolved(val media: ResolvedMedia) : DownloaderIntent
    data class FetchFailed(val message: String) : DownloaderIntent
    data class SelectSimplePreset(val preset: SimpleQualityPreset) : DownloaderIntent
    data class ToggleIncludeSubs(val enabled: Boolean) : DownloaderIntent
    data class ToggleMoreOptions(val open: Boolean) : DownloaderIntent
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

    // Playlist batch & master-detail intents
    data object ClosePlaylistDialog : DownloaderIntent
    data class PlaylistLoaded(val urls: List<String>) : DownloaderIntent
    data class PlaylistDetailsLoaded(val details: PlaylistDetails) : DownloaderIntent
    data class PlaylistFailed(val message: String) : DownloaderIntent
    data class TogglePlaylistItemChecked(val index: Int) : DownloaderIntent
    data object TogglePlaylistSelectAll : DownloaderIntent
    data object TogglePlaylistSkipArchived : DownloaderIntent
    data class SelectPlaylistItemDetail(val index: Int?) : DownloaderIntent
    data class SetPlaylistDefaultPreset(val preset: SimpleQualityPreset) : DownloaderIntent
    data class SetPlaylistItemPreset(val index: Int, val preset: SimpleQualityPreset) : DownloaderIntent
    data class TogglePlaylistItemSubs(val index: Int) : DownloaderIntent
    data object SubmitPlaylist : DownloaderIntent

    // Queue actions
    data class PauseJob(val jobId: String) : DownloaderIntent
    data class ResumeJob(val jobId: String) : DownloaderIntent
    data class CancelJob(val jobId: String) : DownloaderIntent
    data class RemoveJob(val jobId: String) : DownloaderIntent
    data object PauseAll : DownloaderIntent
    data object ResumeAll : DownloaderIntent

    // Settings & Theme
    data class OpenSettings(val open: Boolean) : DownloaderIntent
    data class SetLanguage(val language: AppLanguage) : DownloaderIntent
    data class SetPersianDigits(val enabled: Boolean) : DownloaderIntent
    data class SetThemePreset(val preset: ThemePreset) : DownloaderIntent
    data class SetThemeMode(val mode: ThemeMode) : DownloaderIntent
    data class SetSpeedLimitKbps(val kbps: Int) : DownloaderIntent
    data class SetProxyUrl(val proxyUrl: String) : DownloaderIntent
    data class SetPostAction(val action: PostAction) : DownloaderIntent
    data class ToggleAutoRetry(val enabled: Boolean) : DownloaderIntent
    data object DismissError : DownloaderIntent

    // Internal engine responses
    data class JobsLoaded(val jobs: List<DownloadJob>, val connected: Boolean) : DownloaderIntent
    data class SettingsLoaded(val settings: AppSettings) : DownloaderIntent
    data class EngineFailed(val message: String) : DownloaderIntent
    data class ShowNotice(val message: String) : DownloaderIntent
}

sealed interface DownloaderEffect {
    data class ShowMessage(val message: String) : DownloaderEffect
    data class OpenFolder(val path: String) : DownloaderEffect
    data class NotifyComplete(val title: String, val body: String) : DownloaderEffect
}

object DownloaderReducer {
    fun reduce(state: DownloaderState, intent: DownloaderIntent): DownloaderState = when (intent) {
        DownloaderIntent.Refresh -> state.copy(isLoading = true, errorMessage = null)
        is DownloaderIntent.SelectView -> state.copy(selectedView = intent.view)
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
        DownloaderIntent.SmartFetch -> state.copy(errorMessage = null)
        DownloaderIntent.FetchUrl -> state.copy(
            addDialogOpen = true,
            draft = state.draft.copy(isFetching = true, fetchError = null),
        )
        is DownloaderIntent.UrlResolved -> {
            val firstVideo = intent.media.videos.firstOrNull { !it.hasDrm } ?: intent.media.videos.firstOrNull()
            val firstAudio = intent.media.audios.firstOrNull()
            val availSubs = intent.media.subtitles.map { it.lang }.distinct()
            val defaultSubs = listOf("fa", "en").filter { it in availSubs }
            state.copy(
                addDialogOpen = true,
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
        is DownloaderIntent.SelectSimplePreset -> state.copy(
            draft = state.draft.copy(
                simplePreset = intent.preset,
                quality = intent.preset.qualitySpec,
                outputMode = intent.preset.outputMode,
                selectedVideoId = if (intent.preset == SimpleQualityPreset.AUDIO_MP3) null else state.draft.selectedVideoId,
            )
        )
        is DownloaderIntent.ToggleIncludeSubs -> state.copy(
            draft = state.draft.copy(includeSubs = intent.enabled)
        )
        is DownloaderIntent.ToggleMoreOptions -> state.copy(
            draft = state.draft.copy(moreOptionsOpen = intent.open)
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

        DownloaderIntent.ClosePlaylistDialog -> state.copy(playlistDialogOpen = false)
        is DownloaderIntent.PlaylistLoaded -> {
            val items = intent.urls.mapIndexed { idx, itemUrl ->
                PlaylistItemDraft(
                    index = idx,
                    url = itemUrl,
                    title = "Video ${idx + 1}",
                    preset = state.playlistDraft.defaultPreset,
                    includeSubs = true,
                    checked = true,
                )
            }
            state.copy(
                playlistDialogOpen = true,
                playlistDraft = state.playlistDraft.copy(
                    isLoading = false,
                    error = null,
                    items = items,
                    selectedItemIndex = null,
                ),
            )
        }
        is DownloaderIntent.PlaylistDetailsLoaded -> {
            val applied = intent.details.items.mapIndexed { idx, item ->
                item.copy(index = idx, preset = state.playlistDraft.defaultPreset)
            }
            state.copy(
                playlistDialogOpen = true,
                playlistDraft = state.playlistDraft.copy(
                    title = intent.details.title,
                    thumbnailUrl = intent.details.thumbnailUrl,
                    isLoading = false,
                    error = null,
                    items = applied,
                    selectedItemIndex = null,
                ),
            )
        }
        is DownloaderIntent.PlaylistFailed -> state.copy(
            playlistDialogOpen = true,
            playlistDraft = state.playlistDraft.copy(isLoading = false, error = intent.message),
        )
        is DownloaderIntent.TogglePlaylistItemChecked -> state.copy(
            playlistDraft = state.playlistDraft.copy(
                items = state.playlistDraft.items.map {
                    if (it.index == intent.index) it.copy(checked = !it.checked) else it
                }
            )
        )
        DownloaderIntent.TogglePlaylistSelectAll -> {
            val eligible = state.playlistDraft.items.filter { !(state.playlistDraft.skipArchived && it.isArchived) }
            val allOn = eligible.all { it.checked }
            state.copy(
                playlistDraft = state.playlistDraft.copy(
                    items = state.playlistDraft.items.map {
                        if (state.playlistDraft.skipArchived && it.isArchived) it
                        else it.copy(checked = !allOn)
                    }
                )
            )
        }
        DownloaderIntent.TogglePlaylistSkipArchived -> {
            val next = !state.playlistDraft.skipArchived
            state.copy(
                playlistDraft = state.playlistDraft.copy(
                    skipArchived = next,
                    items = state.playlistDraft.items.map {
                        if (it.isArchived) it.copy(checked = !next) else it
                    }
                )
            )
        }
        is DownloaderIntent.SelectPlaylistItemDetail -> state.copy(
            playlistDraft = state.playlistDraft.copy(selectedItemIndex = intent.index)
        )
        is DownloaderIntent.SetPlaylistDefaultPreset -> state.copy(
            playlistDraft = state.playlistDraft.copy(
                defaultPreset = intent.preset,
                items = state.playlistDraft.items.map {
                    if (!it.isCustomOverride) it.copy(preset = intent.preset) else it
                }
            )
        )
        is DownloaderIntent.SetPlaylistItemPreset -> state.copy(
            playlistDraft = state.playlistDraft.copy(
                items = state.playlistDraft.items.map {
                    if (it.index == intent.index) it.copy(preset = intent.preset, isCustomOverride = true) else it
                }
            )
        )
        is DownloaderIntent.TogglePlaylistItemSubs -> state.copy(
            playlistDraft = state.playlistDraft.copy(
                items = state.playlistDraft.items.map {
                    if (it.index == intent.index) it.copy(includeSubs = !it.includeSubs, isCustomOverride = true) else it
                }
            )
        )
        DownloaderIntent.SubmitPlaylist -> state.copy(playlistDialogOpen = false, isLoading = true, errorMessage = null)

        is DownloaderIntent.PauseJob,
        is DownloaderIntent.ResumeJob,
        is DownloaderIntent.CancelJob,
        is DownloaderIntent.RemoveJob,
        DownloaderIntent.PauseAll,
        DownloaderIntent.ResumeAll,
        -> state.copy(errorMessage = null)

        is DownloaderIntent.OpenSettings -> state.copy(settingsOpen = intent.open)
        is DownloaderIntent.SetLanguage -> state.copy(settings = state.settings.copy(language = intent.language))
        is DownloaderIntent.SetPersianDigits -> state.copy(settings = state.settings.copy(usePersianDigits = intent.enabled))
        is DownloaderIntent.SetThemePreset -> state.copy(settings = state.settings.copy(themePreset = intent.preset))
        is DownloaderIntent.SetThemeMode -> state.copy(settings = state.settings.copy(themeMode = intent.mode))
        is DownloaderIntent.SetSpeedLimitKbps -> state.copy(
            settings = state.settings.copy(speedLimitKbps = intent.kbps.coerceAtLeast(0))
        )
        is DownloaderIntent.SetProxyUrl -> state.copy(settings = state.settings.copy(proxyUrl = intent.proxyUrl))
        is DownloaderIntent.SetPostAction -> state.copy(settings = state.settings.copy(postAction = intent.action))
        is DownloaderIntent.ToggleAutoRetry -> state.copy(settings = state.settings.copy(autoRetry = intent.enabled))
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
        is DownloaderIntent.ShowNotice -> state.copy(errorMessage = intent.message)
    }
}
