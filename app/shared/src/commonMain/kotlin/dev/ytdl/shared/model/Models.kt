package dev.ytdl.shared.model

enum class JobStatus {
    QUEUED,
    RESOLVING,
    DOWNLOADING,
    WAITING_NETWORK,
    MERGING,
    VERIFYING,
    COMPLETED,
    PAUSED,
    FAILED,
    CANCELLED,
}

enum class DownloadCategory(val wireName: String) {
    ALL("all"),
    VIDEO("video"),
    AUDIO("audio"),
    SUBTITLES("subtitles"),
    ARCHIVES("archives"),
    DOCUMENTS("documents"),
    PROGRAMS("programs"),
    OTHER("other"),
}

enum class RankingProfile(val wireName: String) {
    QUALITY("quality"),
    COMPATIBILITY("compatibility"),
}

enum class OutputMode(val wireName: String) {
    MERGE("merge"),
    BOTH("both"),
    AUDIO_COPY("audio_copy"),
    AUDIO_ONLY("audio_only"),
}

enum class PostAction(val wireName: String) {
    NONE("none"),
    NOTIFY("notify"),
    SUSPEND("suspend"),
    HIBERNATE("hibernate"),
    SHUTDOWN("shutdown"),
}

enum class AppLanguage(val code: String, val isRtl: Boolean) {
    SYSTEM("system", false),
    EN("en", false),
    FA("fa", true),
}

data class DownloadJob(
    val id: String,
    val url: String,
    val title: String,
    val category: DownloadCategory = DownloadCategory.VIDEO,
    val status: JobStatus = JobStatus.QUEUED,
    val downloadedBytes: Long = 0L,
    val totalBytes: Long? = null,
    val speedBps: Double = 0.0,
    val backendName: String? = null,
    val outputMode: OutputMode = OutputMode.MERGE,
    val subLangs: List<String> = emptyList(),
    val dualSubs: Boolean = false,
    val error: String? = null,
    val outputPaths: List<String> = emptyList(),
) {
    val progress: Float
        get() {
            val total = totalBytes ?: return if (status == JobStatus.COMPLETED) 1f else 0f
            if (total <= 0L) return 0f
            return (downloadedBytes.toFloat() / total.toFloat()).coerceIn(0f, 1f)
        }

    val isActive: Boolean
        get() = status == JobStatus.QUEUED ||
            status == JobStatus.RESOLVING ||
            status == JobStatus.DOWNLOADING ||
            status == JobStatus.WAITING_NETWORK ||
            status == JobStatus.MERGING ||
            status == JobStatus.VERIFYING
}

data class AddJobDraft(
    val url: String = "",
    val quality: String = "best",
    val rankingProfile: RankingProfile = RankingProfile.QUALITY,
    val outputMode: OutputMode = OutputMode.MERGE,
    val subLangs: String = "fa,en",
    val dualSubs: Boolean = false,
    val embedSubs: Boolean = false,
    val embedChapters: Boolean = true,
    val subBom: Boolean = false,
)

data class AppSettings(
    val language: AppLanguage = AppLanguage.SYSTEM,
    val usePersianDigits: Boolean = false,
    val rankingProfile: RankingProfile = RankingProfile.QUALITY,
    val maxConcurrentJobs: Int = 2,
    val maxConnections: Int = 4,
    val speedLimitKbps: Int = 0,
    val proxyUrl: String = "",
    val postAction: PostAction = PostAction.NOTIFY,
    val onlyPowerIfAllSucceeded: Boolean = true,
    val daemonEndpoint: String = "unix",
)
