package dev.ytdl.shared.engine

import dev.ytdl.shared.model.AddJobDraft
import dev.ytdl.shared.model.AppSettings
import dev.ytdl.shared.model.DownloadJob

interface DownloaderEngine {
    suspend fun ping(): Boolean
    suspend fun listJobs(): List<DownloadJob>
    suspend fun addJob(draft: AddJobDraft): DownloadJob
    suspend fun pauseJob(jobId: String)
    suspend fun resumeJob(jobId: String)
    suspend fun cancelJob(jobId: String)
    suspend fun removeJob(jobId: String)
    suspend fun getSettings(): AppSettings
    suspend fun updateSettings(settings: AppSettings)
}
