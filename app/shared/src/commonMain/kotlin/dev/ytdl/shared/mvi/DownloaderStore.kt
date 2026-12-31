package dev.ytdl.shared.mvi

import dev.ytdl.shared.engine.DownloaderEngine
import dev.ytdl.shared.model.AddJobDraft
import dev.ytdl.shared.model.JobStatus
import dev.ytdl.shared.model.isPlaylistUrl
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.flow.MutableSharedFlow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharedFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asSharedFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

/**
 * Unidirectional MVI store managing DownloaderState, DownloaderIntent, and DownloaderEffect.
 */
class DownloaderStore(
    private val engine: DownloaderEngine,
    private val scope: CoroutineScope,
    initialState: DownloaderState = DownloaderState(),
) {
    private val _state = MutableStateFlow(initialState)
    val state: StateFlow<DownloaderState> = _state.asStateFlow()

    private val _effects = MutableSharedFlow<DownloaderEffect>(extraBufferCapacity = 16)
    val effects: SharedFlow<DownloaderEffect> = _effects.asSharedFlow()

    fun dispatch(intent: DownloaderIntent) {
        _state.update { current -> DownloaderReducer.reduce(current, intent) }
        handleSideEffects(intent)
    }

    private fun handleSideEffects(intent: DownloaderIntent) {
        when (intent) {
            DownloaderIntent.Refresh -> launchLoadJobs()
            DownloaderIntent.SmartFetch -> launchSmartFetch()
            DownloaderIntent.FetchUrl -> launchFetchUrl()
            DownloaderIntent.SubmitDraft -> launchAddJob()
            DownloaderIntent.SubmitPlaylist -> launchAddPlaylist()
            is DownloaderIntent.PauseJob -> launchJobAction { engine.pauseJob(intent.jobId) }
            is DownloaderIntent.ResumeJob -> launchJobAction { engine.resumeJob(intent.jobId) }
            is DownloaderIntent.CancelJob -> launchJobAction { engine.cancelJob(intent.jobId) }
            is DownloaderIntent.RemoveJob -> launchJobAction { engine.removeJob(intent.jobId) }
            DownloaderIntent.PauseAll -> launchJobAction {
                _state.value.jobs.filter { it.isActive }.forEach { engine.pauseJob(it.id) }
            }
            DownloaderIntent.ResumeAll -> launchJobAction {
                _state.value.jobs.filter { it.status == JobStatus.PAUSED }.forEach { engine.resumeJob(it.id) }
            }
            is DownloaderIntent.SetLanguage,
            is DownloaderIntent.SetPersianDigits,
            is DownloaderIntent.SetSpeedLimitKbps,
            is DownloaderIntent.SetProxyUrl,
            is DownloaderIntent.SetPostAction,
            -> launchSaveSettings()
            else -> Unit
        }
    }

    private fun launchSmartFetch() {
        val url = _state.value.draft.url.trim()
        if (url.isBlank()) return
        if (isPlaylistUrl(url)) {
            _state.update {
                it.copy(
                    playlistDialogOpen = true,
                    playlistDraft = it.playlistDraft.copy(
                        sourceUrl = url,
                        isLoading = true,
                        error = null,
                        items = emptyList(),
                        selectedItemIndex = null,
                    ),
                )
            }
            scope.launch {
                runCatching { engine.expandPlaylistDetails(url) }
                    .onSuccess { details -> dispatch(DownloaderIntent.PlaylistDetailsLoaded(details)) }
                    .onFailure { err ->
                        dispatch(DownloaderIntent.PlaylistFailed(err.message ?: "Couldn't read playlist"))
                    }
            }
        } else {
            dispatch(DownloaderIntent.FetchUrl)
        }
    }

    private fun launchLoadJobs() {
        scope.launch {
            runCatching {
                val ok = engine.ping()
                val jobs = if (ok) engine.listJobs() else emptyList()
                ok to jobs
            }.onSuccess { (connected, jobs) ->
                dispatch(DownloaderIntent.JobsLoaded(jobs = jobs, connected = connected))
            }.onFailure { err ->
                dispatch(DownloaderIntent.EngineFailed(err.message ?: "Service unreachable"))
            }
        }
    }

    private fun launchFetchUrl() {
        val draft = _state.value.draft
        if (draft.url.isBlank()) {
            dispatch(DownloaderIntent.FetchFailed("Paste a YouTube link first"))
            return
        }
        scope.launch {
            runCatching { engine.resolveUrl(draft.url.trim(), draft.rankingProfile) }
                .onSuccess { media -> dispatch(DownloaderIntent.UrlResolved(media)) }
                .onFailure { err -> dispatch(DownloaderIntent.FetchFailed(err.message ?: "Couldn't check this link")) }
        }
    }

    private fun launchAddJob() {
        val draft = _state.value.draft
        if (draft.url.isBlank()) {
            _effects.tryEmit(DownloaderEffect.ShowMessage("Paste a link first"))
            dispatch(DownloaderIntent.JobsLoaded(_state.value.jobs, _state.value.daemonConnected))
            return
        }
        val effectiveDraft = if (!draft.includeSubs) draft.copy(subLangs = "", dualSubs = false, embedSubs = false) else draft
        scope.launch {
            runCatching {
                engine.addJob(effectiveDraft)
                engine.listJobs()
            }.onSuccess { jobs ->
                _state.update {
                    it.copy(
                        draft = it.draft.copy(
                            url = "",
                            title = "",
                            mediaId = null,
                            resolvedMedia = null,
                            selectedVideoId = null,
                            selectedAudioId = null,
                            fetchError = null,
                        )
                    )
                }
                dispatch(DownloaderIntent.JobsLoaded(jobs = jobs, connected = true))
                _effects.tryEmit(DownloaderEffect.ShowMessage("Started downloading!"))
            }.onFailure { err ->
                dispatch(DownloaderIntent.EngineFailed(err.message ?: "Couldn't start download"))
            }
        }
    }

    private fun launchAddPlaylist() {
        val selected = _state.value.playlistDraft.items.filter { it.checked }
        if (selected.isEmpty()) {
            dispatch(DownloaderIntent.JobsLoaded(_state.value.jobs, _state.value.daemonConnected))
            return
        }
        scope.launch {
            runCatching {
                selected.forEach { item ->
                    engine.addJob(
                        AddJobDraft(
                            url = item.url,
                            title = item.title,
                            quality = item.preset.qualitySpec,
                            outputMode = item.preset.outputMode,
                            subLangs = if (item.includeSubs) "fa,en" else "",
                            includeSubs = item.includeSubs,
                        )
                    )
                }
                engine.listJobs()
            }.onSuccess { jobs ->
                _state.update {
                    it.copy(draft = it.draft.copy(url = ""))
                }
                dispatch(DownloaderIntent.JobsLoaded(jobs = jobs, connected = true))
                _effects.tryEmit(DownloaderEffect.ShowMessage("Started ${selected.size} videos"))
            }.onFailure { err ->
                dispatch(DownloaderIntent.EngineFailed(err.message ?: "Couldn't start playlist"))
            }
        }
    }

    private fun launchJobAction(block: suspend () -> Unit) {
        scope.launch {
            runCatching {
                block()
                engine.listJobs()
            }.onSuccess { jobs ->
                dispatch(DownloaderIntent.JobsLoaded(jobs = jobs, connected = true))
            }.onFailure { err ->
                dispatch(DownloaderIntent.EngineFailed(err.message ?: "Action failed"))
            }
        }
    }

    private fun launchSaveSettings() {
        val settings = _state.value.settings
        scope.launch {
            runCatching { engine.updateSettings(settings) }
                .onFailure { err ->
                    _effects.tryEmit(DownloaderEffect.ShowMessage(err.message ?: "Failed to save settings"))
                }
        }
    }
}
