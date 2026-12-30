package dev.ytdl.shared.mvi

import dev.ytdl.shared.engine.DownloaderEngine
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
            DownloaderIntent.FetchUrl -> launchFetchUrl()
            DownloaderIntent.SubmitDraft -> launchAddJob()
            is DownloaderIntent.PauseJob -> launchJobAction { engine.pauseJob(intent.jobId) }
            is DownloaderIntent.ResumeJob -> launchJobAction { engine.resumeJob(intent.jobId) }
            is DownloaderIntent.CancelJob -> launchJobAction { engine.cancelJob(intent.jobId) }
            is DownloaderIntent.RemoveJob -> launchJobAction { engine.removeJob(intent.jobId) }
            is DownloaderIntent.SetLanguage,
            is DownloaderIntent.SetPersianDigits,
            is DownloaderIntent.SetSpeedLimitKbps,
            is DownloaderIntent.SetProxyUrl,
            is DownloaderIntent.SetPostAction,
            -> launchSaveSettings()
            else -> Unit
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
                dispatch(DownloaderIntent.EngineFailed(err.message ?: "Daemon unreachable"))
            }
        }
    }

    private fun launchFetchUrl() {
        val draft = _state.value.draft
        if (draft.url.isBlank()) {
            dispatch(DownloaderIntent.FetchFailed("Please enter a URL first"))
            return
        }
        scope.launch {
            runCatching { engine.resolveUrl(draft.url.trim(), draft.rankingProfile) }
                .onSuccess { media -> dispatch(DownloaderIntent.UrlResolved(media)) }
                .onFailure { err -> dispatch(DownloaderIntent.FetchFailed(err.message ?: "Failed to fetch formats")) }
        }
    }

    private fun launchAddJob() {
        val draft = _state.value.draft
        if (draft.url.isBlank()) {
            _effects.tryEmit(DownloaderEffect.ShowMessage("URL is required"))
            dispatch(DownloaderIntent.JobsLoaded(_state.value.jobs, _state.value.daemonConnected))
            return
        }
        scope.launch {
            runCatching {
                engine.addJob(draft)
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
                _effects.tryEmit(DownloaderEffect.ShowMessage("Queued download"))
            }.onFailure { err ->
                dispatch(DownloaderIntent.EngineFailed(err.message ?: "Failed to add download"))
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
        val snapshot = _state.value.settings
        scope.launch {
            runCatching { engine.updateSettings(snapshot) }
                .onFailure { err ->
                    _effects.tryEmit(DownloaderEffect.ShowMessage(err.message ?: "Failed to save settings"))
                }
        }
    }
}
