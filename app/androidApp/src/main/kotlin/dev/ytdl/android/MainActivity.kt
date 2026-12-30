package dev.ytdl.android

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import dev.ytdl.shared.engine.DownloaderEngine
import dev.ytdl.shared.model.AddJobDraft
import dev.ytdl.shared.model.AppSettings
import dev.ytdl.shared.model.DownloadJob
import dev.ytdl.shared.model.RankingProfile
import dev.ytdl.shared.model.ResolvedMedia
import dev.ytdl.shared.mvi.DownloaderStore
import dev.ytdl.shared.ui.DownloaderApp
import java.util.Locale

private class UnconfiguredRemoteEngine : DownloaderEngine {
    override suspend fun ping(): Boolean = false
    override suspend fun resolveUrl(url: String, profile: RankingProfile): ResolvedMedia =
        error("Configure daemon TCP endpoint or enable on-device engine")
    override suspend fun listJobs(): List<DownloadJob> = emptyList()
    override suspend fun addJob(draft: AddJobDraft): DownloadJob =
        error("Configure daemon TCP endpoint or enable on-device engine")
    override suspend fun pauseJob(jobId: String) = Unit
    override suspend fun resumeJob(jobId: String) = Unit
    override suspend fun cancelJob(jobId: String) = Unit
    override suspend fun removeJob(jobId: String) = Unit
    override suspend fun getSettings(): AppSettings = AppSettings()
    override suspend fun updateSettings(settings: AppSettings) = Unit
}

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            val scope = rememberCoroutineScope()
            val store = remember { DownloaderStore(UnconfiguredRemoteEngine(), scope) }
            val state by store.state.collectAsState()
            DownloaderApp(
                state = state,
                onIntent = store::dispatch,
                systemLanguageCode = Locale.getDefault().language,
            )
        }
    }
}
