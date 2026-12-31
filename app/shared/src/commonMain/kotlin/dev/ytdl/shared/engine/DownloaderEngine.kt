package dev.ytdl.shared.engine

import dev.ytdl.shared.model.AddJobDraft
import dev.ytdl.shared.model.AppSettings
import dev.ytdl.shared.model.DownloadJob
import dev.ytdl.shared.model.MediaComponentInfo
import dev.ytdl.shared.model.MediaEnvStatus
import dev.ytdl.shared.model.PlaylistDetails
import dev.ytdl.shared.model.PlaylistItemDraft
import dev.ytdl.shared.model.RankingProfile
import dev.ytdl.shared.model.ResolvedMedia
import dev.ytdl.shared.model.UpdatePreferences
import dev.ytdl.shared.model.UpdateReceipt
import dev.ytdl.shared.model.UpdateStatus
import dev.ytdl.shared.model.deriveYouTubeThumbnail

interface DownloaderEngine {
    suspend fun ping(): Boolean
    suspend fun resolveUrl(url: String, profile: RankingProfile): ResolvedMedia
    suspend fun expandPlaylist(url: String): List<String> = listOf(url)
    suspend fun expandPlaylistDetails(url: String): PlaylistDetails {
        val urls = expandPlaylist(url)
        val items = urls.mapIndexed { idx, u ->
            PlaylistItemDraft(index = idx, url = u, title = "Video ${idx + 1}", thumbnailUrl = deriveYouTubeThumbnail(u))
        }
        return PlaylistDetails(thumbnailUrl = items.firstOrNull()?.thumbnailUrl, items = items)
    }
    suspend fun listJobs(): List<DownloadJob>
    suspend fun addJob(draft: AddJobDraft): DownloadJob
    suspend fun pauseJob(jobId: String)
    suspend fun resumeJob(jobId: String)
    suspend fun cancelJob(jobId: String)
    suspend fun removeJob(jobId: String)
    suspend fun getSettings(): AppSettings
    suspend fun updateSettings(settings: AppSettings)
    suspend fun getEngineInfo(): UpdateStatus = UpdateStatus()
    suspend fun checkUpdates(): UpdateStatus = UpdateStatus()
    suspend fun runUpdates(prefs: UpdatePreferences, install: Boolean, proxyUrl: String): UpdateStatus = checkUpdates()
    suspend fun updateEngine(): UpdateReceipt = UpdateReceipt(status = "unsupported", message = "Engine update unavailable")
    suspend fun setBrowserCookies(browser: String): MediaComponentInfo? = null
    suspend fun checkMediaEnv(): MediaEnvStatus = MediaEnvStatus()
    suspend fun installMediaComponent(id: String, confirmed: Boolean): UpdateReceipt =
        UpdateReceipt(status = "unsupported", message = "System installs unavailable on this platform")
}
