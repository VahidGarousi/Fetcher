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
    IMAGES("images"),
    SUBTITLES("subtitles"),
    PLAYLISTS("playlists"),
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
    return lowered.contains("/playlist") ||
        (lowered.contains("list=") && !Regex("""[?&]v=""").containsMatchIn(lowered))
}

fun detectPlatform(url: String): String {
    val lowered = url.trim().lowercase()
    val host = Regex("""^https?://([^/?#]+)""").find(lowered)?.groupValues?.get(1).orEmpty()
    return when {
        host.contains("youtube.com") || host == "youtu.be" -> "youtube"
        host.contains("instagram.com") || host.contains("instagr.am") -> "instagram"
        host.contains("tiktok.com") -> "tiktok"
        host == "x.com" || host.endsWith(".x.com") || host.contains("twitter.com") -> "twitter"
        host.contains("reddit.com") || host == "redd.it" || host == "v.redd.it" -> "reddit"
        host.contains("pinterest.com") || host == "pin.it" -> "pinterest"
        host.contains("twitch.tv") -> "twitch"
        host.contains("soundcloud.com") -> "soundcloud"
        else -> "generic"
    }
}

fun platformDisplayLabel(platform: String): String = when (platform.lowercase()) {
    "youtube" -> "YouTube"
    "instagram" -> "Instagram"
    "tiktok" -> "TikTok"
    "twitter" -> "X"
    "reddit" -> "Reddit"
    "pinterest" -> "Pinterest"
    "twitch" -> "Twitch"
    "soundcloud" -> "SoundCloud"
    else -> "Link"
}

fun isInstagramCarouselUrl(url: String): Boolean {
    if (detectPlatform(url) != "instagram") return false
    val path = url.trim().lowercase().substringAfter("://").substringAfter("/", "").substringBefore("?")
    return path.startsWith("p/") || path.startsWith("tv/")
}

fun isInstagramStoryUrl(url: String): Boolean {
    if (detectPlatform(url) != "instagram") return false
    val path = url.trim().lowercase().substringAfter("://").substringAfter("/", "").substringBefore("?")
    return path.startsWith("stories/")
}

private fun videoCodecRank(family: String?, profile: RankingProfile): Int = when (family?.lowercase()) {
    "h264", "avc" -> if (profile == RankingProfile.COMPATIBILITY) 4 else 1
    "hevc", "h265" -> if (profile == RankingProfile.COMPATIBILITY) 3 else 2
    "vp9" -> if (profile == RankingProfile.COMPATIBILITY) 2 else 3
    "av1" -> if (profile == RankingProfile.COMPATIBILITY) 1 else 4
    else -> 0
}

private fun audioCodecRank(family: String?, profile: RankingProfile): Int = when (family?.lowercase()) {
    "aac", "mp4a" -> if (profile == RankingProfile.COMPATIBILITY) 4 else 2
    "mp3" -> if (profile == RankingProfile.COMPATIBILITY) 3 else 1
    "flac" -> 4
    "opus" -> if (profile == RankingProfile.COMPATIBILITY) 2 else 4
    "vorbis" -> 1
    else -> 0
}

fun videoComparator(profile: RankingProfile): Comparator<VideoFormatOption> = compareByDescending<VideoFormatOption> {
    !it.hasDrm
}.thenByDescending {
    if (profile == RankingProfile.COMPATIBILITY) {
        // Favor universal H.264/MP4 playback at crisp resolutions up to 1080p first.
        when {
            it.isHighCompat && it.heightPx in 720..1080 -> 3
            it.isHighCompat && it.heightPx > 0 -> 2
            it.vcodecFamily?.lowercase() in setOf("hevc", "vp9") && !it.isHdr -> 1
            else -> 0
        }
    } else {
        0
    }
}.thenByDescending {
    it.heightPx
}.thenByDescending {
    videoCodecRank(it.vcodecFamily, profile)
}.thenByDescending {
    if (profile == RankingProfile.COMPATIBILITY) !it.isHdr else it.isHdr
}.thenByDescending {
    it.fps ?: 0.0
}.thenByDescending {
    it.tbrKbps ?: 0.0
}

fun audioComparator(profile: RankingProfile): Comparator<AudioFormatOption> = compareByDescending<AudioFormatOption> {
    it.isOriginalAudio
}.thenByDescending {
    !it.isDrc
}.thenByDescending {
    audioCodecRank(it.acodecFamily, profile)
}.thenByDescending {
    it.abrKbps ?: 0.0
}.thenByDescending {
    it.sampleRateHz ?: 0
}

fun deriveYouTubeThumbnail(url: String): String? {
    val trimmed = url.trim()
    val vMatch = Regex("""[?&]v=([A-Za-z0-9_-]{6,})""").find(trimmed)
    if (vMatch != null) return "https://i.ytimg.com/vi/${vMatch.groupValues[1]}/mqdefault.jpg"
    val shortMatch = Regex("""youtu\.be/([A-Za-z0-9_-]{6,})""").find(trimmed)
    if (shortMatch != null) return "https://i.ytimg.com/vi/${shortMatch.groupValues[1]}/mqdefault.jpg"
    return null
}

fun formatBytes(bytes: Long?): String? {
    val value = bytes ?: return null
    if (value <= 0L) return null
    val kb = value / 1024.0
    val mb = kb / 1024.0
    val gb = mb / 1024.0
    return when {
        gb >= 1.0 -> "${((gb * 10).toInt() / 10.0)} GB"
        mb >= 1.0 -> "${((mb * 10).toInt() / 10.0)} MB"
        else -> "${kb.toInt()} KB"
    }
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
) {
    val heightPx: Int
        get() = Regex("""(\d+)""").find(resolution)?.groupValues?.getOrNull(1)?.toIntOrNull() ?: 0

    val displayResolution: String
        get() = when {
            fps != null && fps >= 50.0 && !resolution.contains("60") -> "${resolution}${fps.toInt()}"
            heightPx >= 2160 && !resolution.contains("4K", ignoreCase = true) -> "$resolution 4K"
            else -> resolution
        }

    val displayCodec: String
        get() = when (vcodecFamily?.lowercase()) {
            "h264", "avc" -> "H.264"
            "hevc", "h265" -> "H.265"
            "vp9" -> "VP9"
            "av1" -> "AV1"
            null, "" -> "Video"
            else -> vcodecFamily.uppercase()
        }

    val isAv1: Boolean get() = vcodecFamily?.lowercase() == "av1"
    val isHighCompat: Boolean get() = vcodecFamily?.lowercase() in setOf("h264", "avc") && !isHdr
}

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
) {
    val displayCodec: String
        get() = when (acodecFamily?.lowercase()) {
            "aac", "mp4a" -> "AAC"
            "opus" -> "Opus"
            "mp3" -> "MP3"
            "flac" -> "FLAC"
            "vorbis" -> "Vorbis"
            null, "" -> ext.uppercase()
            else -> acodecFamily.uppercase()
        }

    val displayTitle: String
        get() = when {
            isOriginalAudio && !language.isNullOrBlank() -> "Original (${language.uppercase()})"
            isOriginalAudio -> "Original"
            !language.isNullOrBlank() -> language.uppercase()
            else -> "$displayCodec audio"
        }
}

data class SubtitleOption(
    val lang: String,
    val name: String? = null,
    val isAuto: Boolean = false,
)

data class ImageAssetOption(
    val url: String,
    val ext: String = "jpg",
    val width: Int? = null,
    val height: Int? = null,
    val index: Int = 1,
)

data class ResolvedMedia(
    val videoId: String,
    val title: String,
    val url: String,
    val uploader: String? = null,
    val durationSeconds: Int? = null,
    val thumbnailUrl: String? = null,
    val chaptersCount: Int = 0,
    val platform: String = "generic",
    val videos: List<VideoFormatOption> = emptyList(),
    val audios: List<AudioFormatOption> = emptyList(),
    val images: List<ImageAssetOption> = emptyList(),
    val subtitles: List<SubtitleOption> = emptyList(),
)

data class PlaylistItemDraft(
    val index: Int,
    val url: String,
    val videoId: String = "",
    val title: String = "",
    val durationSeconds: Int? = null,
    val thumbnailUrl: String? = null,
    val preset: SimpleQualityPreset = SimpleQualityPreset.FULL_HD,
    val includeSubs: Boolean = true,
    val checked: Boolean = true,
    val isCustomOverride: Boolean = false,
    val isArchived: Boolean = false,
) {
    val formattedDuration: String?
        get() = durationSeconds?.takeIf { it > 0 }?.let { sec ->
            val h = sec / 3600
            val m = (sec % 3600) / 60
            val s = sec % 60
            if (h > 0) "$h:${m.toString().padStart(2, '0')}:${s.toString().padStart(2, '0')}"
            else "$m:${s.toString().padStart(2, '0')}"
        }
}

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
        get() = formatBytes(if (downloadedBytes > 0L) downloadedBytes else totalBytes)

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
    val rankingProfile: RankingProfile = RankingProfile.COMPATIBILITY,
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
    val fetchErrorKind: String? = null,
    val fetchErrorHint: String? = null,
    val suggestEngineUpdate: Boolean = false,
    val suggestCookies: Boolean = false,
    val showRawFetchError: Boolean = false,
    val resolvedMedia: ResolvedMedia? = null,
) {
    val selectedVideo: VideoFormatOption?
        get() = resolvedMedia?.videos?.firstOrNull { it.formatId == selectedVideoId }

    val selectedAudio: AudioFormatOption?
        get() = resolvedMedia?.audios?.firstOrNull { it.formatId == selectedAudioId }

    val filteredVideos: List<VideoFormatOption>
        get() {
            val all = resolvedMedia?.videos.orEmpty()
            val subset = when (videoFilter) {
                VideoFilter.ALL -> all
                VideoFilter.WITH_SOUND -> all.filter { it.kind == "progressive" }
                VideoFilter.VIDEO_ONLY -> all.filter { it.kind == "video" }
            }
            return subset.sortedWith(videoComparator(rankingProfile))
        }

    val sortedAudios: List<AudioFormatOption>
        get() = resolvedMedia?.audios.orEmpty().sortedWith(audioComparator(rankingProfile))

    val estimatedContainer: String
        get() = when (outputMode) {
            OutputMode.AUDIO_ONLY -> "MP3"
            OutputMode.AUDIO_COPY -> (selectedAudio?.ext ?: "M4A").uppercase()
            OutputMode.MERGE, OutputMode.BOTH -> {
                val vExt = selectedVideo?.ext?.lowercase()
                val aExt = selectedAudio?.ext?.lowercase()
                when {
                    selectedVideo?.kind == "progressive" && vExt != null -> vExt.uppercase()
                    vExt == "mp4" && (aExt == null || aExt in setOf("m4a", "mp4", "aac")) -> "MP4"
                    vExt == "webm" && (aExt == null || aExt == "webm") && !includeSubs -> "WEBM"
                    selectedVideo == null -> "MP4"
                    else -> "MKV"
                }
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
    val themeMode: ThemeMode = ThemeMode.DARK,
    val defaultPreset: SimpleQualityPreset = SimpleQualityPreset.FULL_HD,
    val rankingProfile: RankingProfile = RankingProfile.COMPATIBILITY,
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
    val showTrayIcon: Boolean = true,
    val daemonEndpoint: String = "unix",
)

class DaemonRpcException(
    message: String,
    val errorKind: String? = null,
    val errorHint: String? = null,
    val suggestEngineUpdate: Boolean = false,
    val suggestCookies: Boolean = false,
) : RuntimeException(message)

data class UpdateReceipt(
    val operationId: String = "",
    val target: String = "",
    val status: String = "",
    val previousVersion: String? = null,
    val newVersion: String? = null,
    val sha256: String? = null,
    val message: String = "",
    val completedAt: String = "",
)

data class UpdatePreferences(
    val checkApp: Boolean = true,
    val appPrerelease: Boolean = false,
    val checkEngine: Boolean = true,
    val enginePrerelease: Boolean = false,
    val checkPacks: Boolean = true,
    val useProxy: Boolean = false,
)

data class AppUpdateProgress(
    val isActive: Boolean = false,
    val phase: String = "idle",
    val targetVersion: String? = null,
    val downloadedBytes: Long = 0L,
    val totalBytes: Long? = null,
    val speedBps: Double = 0.0,
    val message: String = "",
    val error: String? = null,
    val restartRequired: Boolean = false,
    val downloadedFilePath: String? = null,
) {
    val fraction: Float?
        get() {
            val total = totalBytes ?: return null
            if (total <= 0L) return null
            return (downloadedBytes.toDouble() / total.toDouble()).toFloat().coerceIn(0f, 1f)
        }
}

data class UpdateStatus(
    val appVersion: String = "1.3.3",
    val appLatest: String? = null,
    val appUpdateAvailable: Boolean = false,
    val appReleaseUrl: String = "https://github.com/VahidGarousi/Fetchly/releases",
    val appDownloadUrl: String = "https://github.com/VahidGarousi/Fetchly/releases",
    val appReleaseNotes: String = "",
    val appStatusText: String = "",
    val engineVersion: String? = null,
    val engineLatest: String? = null,
    val engineUpdateAvailable: Boolean = false,
    val engineReleaseUrl: String = "https://github.com/yt-dlp/yt-dlp/releases",
    val engineDownloadUrl: String = "https://github.com/yt-dlp/yt-dlp/releases",
    val engineStatusText: String = "",
    val packsStatusText: String = "",
    val cookiesFromBrowser: String = "",
    val keyringBackend: String = "unavailable",
    val packVerification: String = "ed25519+sha256",
    val installedPacksCount: Int = 0,
    val lastReceipt: UpdateReceipt? = null,
    val checkedAt: String? = null,
    val checkError: String? = null,
) {
    val hasAnyUpdate: Boolean get() = appUpdateAvailable || engineUpdateAvailable
}

data class MediaComponentInfo(
    val id: String = "",
    val label: String = "",
    val installed: Boolean = false,
    val reason: String = "",
    val packageName: String = "",
    val installCommand: String = "",
    val canInstall: Boolean = false,
)

data class MediaEnvStatus(
    val packageManager: String = "unknown",
    val defaultPlayer: String = "",
    val av1Supported: Boolean = true,
    val mpvInstalled: Boolean = false,
    val ffmpegInstalled: Boolean = true,
    val components: List<MediaComponentInfo> = emptyList(),
)
