package dev.ytdl.shared.engine

import dev.ytdl.shared.model.AddJobDraft
import dev.ytdl.shared.model.AppSettings
import dev.ytdl.shared.model.DownloadJob
import dev.ytdl.shared.model.PlaylistDetails
import dev.ytdl.shared.model.PlaylistItemDraft
import dev.ytdl.shared.model.RankingProfile
import dev.ytdl.shared.model.ResolvedMedia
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
}
