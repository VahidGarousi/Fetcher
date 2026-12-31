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

enum class QueueView {
    ACTIVE,
    DONE,
    ALL,
}

enum class DownloadCategory(val wireName: String) {
    ALL("all"),
    VIDEO("video"),
    AUDIO("audio"),
    SUBTITLES("subtitles"),
    PLAYLISTS("playlists"),
}

enum class ThemePreset(val wireName: String) {
    FETCHLY("fetchly"),
    DOCBOX("docbox"),
    OMARCHY("omarchy"),
}

enum class ThemeMode(val wireName: String) {
    DARK("dark"),
    LIGHT("light"),
}

enum class SimpleQualityPreset(val qualitySpec: String, val outputMode: OutputMode) {
    FULL_HD("1080p", OutputMode.MERGE),
    COMPACT_HD("720p", OutputMode.MERGE),
    AUDIO_MP3("mp3", OutputMode.AUDIO_ONLY),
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

enum class VideoFilter {
    ALL,
    WITH_SOUND,
    VIDEO_ONLY,
}

fun isPlaylistUrl(url: String): Boolean {
    val lowered = url.trim().lowercase()
    return lowered.contains("list=") || lowered.contains("/playlist")
}

fun deriveYouTubeThumbnail(url: String): String? {
    val trimmed = url.trim()
    val vMatch = Regex("""[?&]v=([A-Za-z0-9_-]{6,})""").find(trimmed)
    if (vMatch != null) return "https://i.ytimg.com/vi/${vMatch.groupValues[1]}/mqdefault.jpg"
    val shortMatch = Regex("""youtu\.be/([A-Za-z0-9_-]{6,})""").find(trimmed)
    if (shortMatch != null) return "https://i.ytimg.com/vi/${shortMatch.groupValues[1]}/mqdefault.jpg"
    return null
}

data class VideoFormatOption(
    val formatId: String,
    val ext: String,
    val kind: String,
    val resolution: String,
    val fps: Double? = null,
    val tbrKbps: Double? = null,
    val vcodecFamily: String? = null,
    val dynamicRange: String? = null,
    val isHdr: Boolean = false,
    val filesize: Long? = null,
    val hasDrm: Boolean = false,
)

data class AudioFormatOption(
    val formatId: String,
    val ext: String,
    val acodecFamily: String? = null,
    val abrKbps: Double? = null,
    val sampleRateHz: Int? = null,
    val channels: Int? = null,
    val language: String? = null,
    val isOriginalAudio: Boolean = false,
    val isDrc: Boolean = false,
    val filesize: Long? = null,
)

data class SubtitleOption(
    val lang: String,
    val name: String? = null,
    val isAuto: Boolean = false,
)

data class ResolvedMedia(
    val videoId: String,
    val title: String,
    val url: String,
    val uploader: String? = null,
    val durationSeconds: Int? = null,
    val thumbnailUrl: String? = null,
    val chaptersCount: Int = 0,
    val videos: List<VideoFormatOption> = emptyList(),
    val audios: List<AudioFormatOption> = emptyList(),
    val subtitles: List<SubtitleOption> = emptyList(),
)

data class PlaylistItemDraft(
    val index: Int,
    val url: String,
    val title: String = "",
    val durationSeconds: Int? = null,
    val thumbnailUrl: String? = null,
    val preset: SimpleQualityPreset = SimpleQualityPreset.FULL_HD,
    val includeSubs: Boolean = true,
    val checked: Boolean = true,
    val isCustomOverride: Boolean = false,
    val isArchived: Boolean = false,
)

data class PlaylistDetails(
    val title: String = "",
    val thumbnailUrl: String? = null,
    val items: List<PlaylistItemDraft> = emptyList(),
)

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
    val thumbnailUrl: String? = null,
) {
    val resolvedThumbnailUrl: String?
        get() = thumbnailUrl ?: deriveYouTubeThumbnail(url)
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

    val isOngoingGroup: Boolean
        get() = status != JobStatus.COMPLETED && status != JobStatus.CANCELLED

    val primaryMediaPath: String?
        get() {
            val mediaExts = setOf("mkv", "mp4", "webm", "mov", "avi", "m4v", "mp3", "m4a", "opus", "ogg", "flac", "wav", "aac")
            return outputPaths.firstOrNull { path ->
                path.substringAfterLast('.', "").lowercase() in mediaExts
            } ?: outputPaths.firstOrNull()
        }

    val formattedSize: String?
        get() {
            val bytes = (if (downloadedBytes > 0L) downloadedBytes else totalBytes) ?: return null
            if (bytes <= 0L) return null
            val kb = bytes / 1024.0
            val mb = kb / 1024.0
            val gb = mb / 1024.0
            return when {
                gb >= 1.0 -> "${((gb * 10).toInt() / 10.0)} GB"
                mb >= 1.0 -> "${((mb * 10).toInt() / 10.0)} MB"
                else -> "${kb.toInt()} KB"
            }
        }

    val formattedSpeed: String?
        get() {
            if (speedBps <= 1.0 || status != JobStatus.DOWNLOADING) return null
            val kb = speedBps / 1024.0
            val mb = kb / 1024.0
            return if (mb >= 1.0) "${((mb * 10).toInt() / 10.0)} MB/s" else "${kb.toInt()} KB/s"
        }

    val formattedEta: String?
        get() {
            val total = totalBytes ?: return null
            if (speedBps <= 1.0 || status != JobStatus.DOWNLOADING || total <= downloadedBytes) return null
            val secs = ((total - downloadedBytes) / speedBps).toLong().coerceAtLeast(1L)
            val m = secs / 60L
            val s = secs % 60L
            return when {
                m >= 60L -> "${m / 60}h ${m % 60}m left"
                m >= 1L -> "${m}m ${s}s left"
                else -> "${s}s left"
            }
        }
}

data class AddJobDraft(
    val url: String = "",
    val title: String = "",
    val mediaId: String? = null,
    val quality: String = "1080p",
    val simplePreset: SimpleQualityPreset = SimpleQualityPreset.FULL_HD,
    val rankingProfile: RankingProfile = RankingProfile.QUALITY,
    val outputMode: OutputMode = OutputMode.MERGE,
    val videoFilter: VideoFilter = VideoFilter.ALL,
    val selectedVideoId: String? = null,
    val selectedAudioId: String? = null,
    val subLangs: String = "fa,en",
    val includeSubs: Boolean = true,
    val dualSubs: Boolean = false,
    val embedSubs: Boolean = false,
    val embedChapters: Boolean = true,
    val subBom: Boolean = false,
    val moreOptionsOpen: Boolean = false,
    val isFetching: Boolean = false,
    val fetchError: String? = null,
    val resolvedMedia: ResolvedMedia? = null,
) {
    val selectedVideo: VideoFormatOption?
        get() = resolvedMedia?.videos?.firstOrNull { it.formatId == selectedVideoId }

    val selectedAudio: AudioFormatOption?
        get() = resolvedMedia?.audios?.firstOrNull { it.formatId == selectedAudioId }

    val filteredVideos: List<VideoFormatOption>
        get() {
            val all = resolvedMedia?.videos.orEmpty()
            return when (videoFilter) {
                VideoFilter.ALL -> all
                VideoFilter.WITH_SOUND -> all.filter { it.kind == "progressive" }
                VideoFilter.VIDEO_ONLY -> all.filter { it.kind == "video" }
            }
        }

    val estimatedBytes: Long?
        get() {
            val sizes = mutableListOf<Long>()
            if (outputMode == OutputMode.MERGE || outputMode == OutputMode.BOTH) {
                selectedVideo?.filesize?.let { sizes.add(it) }
                if (selectedVideo?.kind != "progressive") {
                    selectedAudio?.filesize?.let { sizes.add(it) }
                }
            } else {
                (selectedAudio?.filesize ?: selectedVideo?.filesize)?.let { sizes.add(it) }
            }
            return if (sizes.isEmpty()) null else sizes.sum()
        }

    val effectiveQualitySpec: String
        get() = when {
            outputMode == OutputMode.AUDIO_COPY ->
                if (selectedAudioId != null) "fmt:+$selectedAudioId" else "audio-copy"
            outputMode == OutputMode.AUDIO_ONLY ->
                if (selectedAudioId != null) "fmt:+$selectedAudioId" else "mp3"
            selectedVideoId != null && selectedVideo?.kind == "progressive" ->
                "fmt:$selectedVideoId"
            selectedVideoId != null && selectedAudioId != null ->
                "fmt:$selectedVideoId+$selectedAudioId"
            selectedVideoId != null ->
                "fmt:$selectedVideoId"
            else -> quality
        }
}

data class PlaylistDraft(
    val sourceUrl: String = "",
    val title: String = "",
    val thumbnailUrl: String? = null,
    val isLoading: Boolean = false,
    val error: String? = null,
    val items: List<PlaylistItemDraft> = emptyList(),
    val skipArchived: Boolean = true,
    val selectedItemIndex: Int? = null,
    val defaultPreset: SimpleQualityPreset = SimpleQualityPreset.FULL_HD,
) {
    val selectedCount: Int get() = items.count { it.checked }
}

data class AppSettings(
    val language: AppLanguage = AppLanguage.SYSTEM,
    val usePersianDigits: Boolean = false,
    val themePreset: ThemePreset = ThemePreset.FETCHLY,
    val themeMode: ThemeMode = ThemeMode.DARK,
    val defaultPreset: SimpleQualityPreset = SimpleQualityPreset.FULL_HD,
    val rankingProfile: RankingProfile = RankingProfile.QUALITY,
    val maxConcurrentJobs: Int = 2,
    val maxConnections: Int = 4,
    val speedLimitKbps: Int = 0,
    val proxyUrl: String = "",
    val postAction: PostAction = PostAction.NOTIFY,
    val onlyPowerIfAllSucceeded: Boolean = true,
    val autoRetry: Boolean = true,
    val dualSubsDefault: Boolean = true,
    val embedChaptersDefault: Boolean = true,
    val skipArchivedDefault: Boolean = true,
    val daemonEndpoint: String = "unix",
)
