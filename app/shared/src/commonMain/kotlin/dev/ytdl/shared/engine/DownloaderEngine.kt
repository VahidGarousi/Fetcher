package dev.ytdl.shared.engine

import dev.ytdl.shared.model.AddJobDraft
import dev.ytdl.shared.model.AppSettings
import dev.ytdl.shared.model.DownloadJob
import dev.ytdl.shared.model.RankingProfile
import dev.ytdl.shared.model.ResolvedMedia

interface DownloaderEngine {
    suspend fun ping(): Boolean
    suspend fun resolveUrl(url: String, profile: RankingProfile): ResolvedMedia
    suspend fun expandPlaylist(url: String): List<String> = listOf(url)
    suspend fun listJobs(): List<DownloadJob>
    suspend fun addJob(draft: AddJobDraft): DownloadJob
    suspend fun pauseJob(jobId: String)
    suspend fun resumeJob(jobId: String)
    suspend fun cancelJob(jobId: String)
    suspend fun removeJob(jobId: String)
    suspend fun getSettings(): AppSettings
    suspend fun updateSettings(settings: AppSettings)
}
