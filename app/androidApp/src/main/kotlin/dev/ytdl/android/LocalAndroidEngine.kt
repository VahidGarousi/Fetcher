package dev.ytdl.android

import android.content.Context
import android.media.MediaScannerConnection
import android.os.Environment
import com.yausername.youtubedl_android.YoutubeDL
import com.yausername.youtubedl_android.YoutubeDLRequest
import dev.ytdl.shared.engine.DownloaderEngine
import dev.ytdl.shared.model.AddJobDraft
import dev.ytdl.shared.model.AppSettings
import dev.ytdl.shared.model.AudioFormatOption
import dev.ytdl.shared.model.DownloadCategory
import dev.ytdl.shared.model.DownloadJob
import dev.ytdl.shared.model.JobStatus
import dev.ytdl.shared.model.MediaEnvStatus
import dev.ytdl.shared.model.OutputMode
import dev.ytdl.shared.model.PlaylistDetails
import dev.ytdl.shared.model.PlaylistItemDraft
import dev.ytdl.shared.model.RankingProfile
import dev.ytdl.shared.model.ResolvedMedia
import dev.ytdl.shared.model.SubtitleOption
import dev.ytdl.shared.model.UpdatePreferences
import dev.ytdl.shared.model.UpdateReceipt
import dev.ytdl.shared.model.UpdateStatus
import dev.ytdl.shared.model.VideoFormatOption
import dev.ytdl.shared.model.deriveYouTubeThumbnail
import dev.ytdl.shared.model.detectPlatform
import dev.ytdl.shared.model.isInstagramCarouselUrl
import dev.ytdl.shared.model.isInstagramStoryUrl
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.util.UUID
import java.util.concurrent.ConcurrentHashMap

/**
 * Standalone Android download engine powered by embedded `youtubedl-android`
 * (Python + yt-dlp + FFmpeg bundled inside the APK). Works completely offline
 * from any PC — saves directly into `Downloads/Fetchly/`.
 */
class LocalAndroidEngine(
    private val context: Context,
) : DownloaderEngine {

    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.IO)
    private val prefs = context.getSharedPreferences("fetchly_local_jobs", Context.MODE_PRIVATE)
    private val jobs = ConcurrentHashMap<String, DownloadJob>()

    @Volatile
    private var settings = AppSettings()

    init {
        loadJobs()
    }

    private fun downloadsDir(): File {
        val publicDir = File(
            Environment.getExternalStoragePublicDirectory(Environment.DIRECTORY_DOWNLOADS),
            "Fetchly",
        )
        if (publicDir.exists() || publicDir.mkdirs()) return publicDir
        return File(context.getExternalFilesDir(Environment.DIRECTORY_DOWNLOADS), "Fetchly").apply { mkdirs() }
    }

    @OptIn(kotlinx.coroutines.ExperimentalCoroutinesApi::class)
    private fun ensureReady(): Boolean = runCatching {
        if (!FetchlyApp.ready.isCompleted) return false
        FetchlyApp.ready.getCompleted()
    }.getOrDefault(false)

    private suspend fun awaitReady() {
        val ok = FetchlyApp.ready.await()
        if (!ok) error(FetchlyApp.initError ?: "Embedded yt-dlp engine failed to initialize")
    }

    private fun saveJobs() {
        val arr = JSONArray()
        jobs.values.forEach { job ->
            val obj = JSONObject()
                .put("id", job.id)
                .put("url", job.url)
                .put("title", job.title)
                .put("category", job.category.wireName)
                .put("status", job.status.name)
                .put("downloadedBytes", job.downloadedBytes)
                .put("totalBytes", job.totalBytes ?: JSONObject.NULL)
                .put("speedBps", job.speedBps)
                .put("outputMode", job.outputMode.wireName)
                .put("subLangs", JSONArray(job.subLangs))
                .put("dualSubs", job.dualSubs)
                .put("error", job.error ?: JSONObject.NULL)
                .put("outputPaths", JSONArray(job.outputPaths))
            arr.put(obj)
        }
        prefs.edit().putString("jobs_json", arr.toString()).apply()
    }

    private fun loadJobs() {
        val raw = prefs.getString("jobs_json", null) ?: return
        runCatching {
            val arr = JSONArray(raw)
            for (i in 0 until arr.length()) {
                val o = arr.optJSONObject(i) ?: continue
                val id = o.optString("id").takeIf { it.isNotBlank() } ?: continue
                val rawStatus = runCatching { JobStatus.valueOf(o.optString("status", "COMPLETED")) }
                    .getOrDefault(JobStatus.COMPLETED)
                val status = if (rawStatus in setOf(JobStatus.QUEUED, JobStatus.RESOLVING, JobStatus.DOWNLOADING, JobStatus.MERGING)) {
                    JobStatus.PAUSED
                } else {
                    rawStatus
                }
                val cat = DownloadCategory.entries.firstOrNull { it.wireName == o.optString("category") }
                    ?: DownloadCategory.VIDEO
                val mode = OutputMode.entries.firstOrNull { it.wireName == o.optString("outputMode") }
                    ?: OutputMode.MERGE
                val subs = o.optJSONArray("subLangs")?.toStringList().orEmpty()
                val paths = o.optJSONArray("outputPaths")?.toStringList().orEmpty()
                jobs[id] = DownloadJob(
                    id = id,
                    url = o.optString("url"),
                    title = o.optString("title"),
                    category = cat,
                    status = status,
                    downloadedBytes = o.optLong("downloadedBytes", 0L),
                    totalBytes = if (o.isNull("totalBytes")) null else o.optLong("totalBytes"),
                    speedBps = 0.0,
                    backendName = "android-local",
                    outputMode = mode,
                    subLangs = subs,
                    dualSubs = o.optBoolean("dualSubs", false),
                    error = o.optString("error").takeIf { it.isNotBlank() && it != "null" },
                    outputPaths = paths,
                )
            }
        }
    }

    private fun JSONArray.toStringList(): List<String> =
        (0 until length()).mapNotNull { optString(it).takeIf(String::isNotBlank) }

    private fun applyProxy(req: YoutubeDLRequest) {
        val proxy = settings.proxyUrl.trim()
        if (proxy.isNotEmpty()) {
            req.addOption("--proxy", proxy)
        }
    }

    override suspend fun ping(): Boolean = withContext(Dispatchers.IO) {
        FetchlyApp.ready.await()
    }

    override suspend fun resolveUrl(url: String, profile: RankingProfile): ResolvedMedia =
        withContext(Dispatchers.IO) {
            awaitReady()
            val req = YoutubeDLRequest(url)
                .addOption("--dump-single-json")
                .addOption("--no-warnings")
            if (!isInstagramCarouselUrl(url)) {
                req.addOption("--no-playlist")
            }
            applyProxy(req)
            val resp = runCatching { YoutubeDL.getInstance().execute(req) }.getOrElse { err ->
                if (isInstagramStoryUrl(url)) {
                    error("Instagram Stories usually require sign-in cookies. Try a public Reel or Post link.")
                }
                throw err
            }
            val obj = JSONObject(resp.out)

            val videos = mutableListOf<VideoFormatOption>()
            val audios = mutableListOf<AudioFormatOption>()
            val formats = JSONArray().also { merged ->
                val top = obj.optJSONArray("formats")
                if (top != null && top.length() > 0) {
                    for (i in 0 until top.length()) merged.put(top.get(i))
                } else {
                    val entries = obj.optJSONArray("entries")
                    if (entries != null) {
                        for (i in 0 until entries.length()) {
                            val e = entries.optJSONObject(i) ?: continue
                            val ef = e.optJSONArray("formats")
                            if (ef != null && ef.length() > 0) {
                                for (j in 0 until ef.length()) merged.put(ef.get(j))
                            } else if (e.optString("url").isNotBlank()) {
                                merged.put(e)
                            }
                        }
                    }
                }
            }
            for (i in 0 until formats.length()) {
                val f = formats.optJSONObject(i) ?: continue
                val ext = f.optString("ext", "mp4").lowercase()
                if (ext == "mhtml" || f.optString("protocol") == "mhtml") continue
                val vcodec = f.optString("vcodec", "none").takeIf { it.isNotBlank() } ?: "none"
                val acodec = f.optString("acodec", "none").takeIf { it.isNotBlank() } ?: "none"
                val hasVideo = vcodec != "none"
                val hasAudio = acodec != "none"
                val filesize = when {
                    !f.isNull("filesize") -> f.optLong("filesize")
                    !f.isNull("filesize_approx") -> f.optLong("filesize_approx")
                    else -> null
                }
                if (hasVideo) {
                    val height = if (f.isNull("height")) null else f.optInt("height")
                    val fps = if (f.isNull("fps")) null else f.optDouble("fps")
                    val res = if (height != null && height > 0) {
                        if (fps != null && fps > 30) "${height}p${fps.toInt()}fps" else "${height}p"
                    } else {
                        "video"
                    }
                    val dr = f.optString("dynamic_range").takeIf { it.isNotBlank() && it != "null" }
                    videos += VideoFormatOption(
                        formatId = f.optString("format_id"),
                        ext = ext,
                        kind = if (hasAudio) "progressive" else "video",
                        resolution = res,
                        fps = fps,
                        tbrKbps = if (f.isNull("tbr")) null else f.optDouble("tbr"),
                        vcodecFamily = normalizeVcodec(vcodec),
                        dynamicRange = dr,
                        isHdr = dr != null && !dr.equals("SDR", ignoreCase = true),
                        filesize = filesize,
                        hasDrm = f.optBoolean("has_drm", false),
                    )
                } else if (hasAudio) {
                    audios += AudioFormatOption(
                        formatId = f.optString("format_id"),
                        ext = ext,
                        acodecFamily = normalizeAcodec(acodec),
                        abrKbps = if (f.isNull("abr")) null else f.optDouble("abr"),
                        sampleRateHz = if (f.isNull("asr")) null else f.optInt("asr"),
                        channels = if (f.isNull("audio_channels")) null else f.optInt("audio_channels"),
                        language = f.optString("language").takeIf { it.isNotBlank() && it != "null" },
                        isOriginalAudio = f.optString("format_note").lowercase().contains("original"),
                        isDrc = f.optString("format_id").lowercase().endsWith("-drc"),
                        filesize = filesize,
                    )
                }
            }

            val subtitles = mutableListOf<SubtitleOption>()
            fun readSubs(raw: JSONObject?, isAuto: Boolean) {
                if (raw == null) return
                val keys = raw.keys()
                while (keys.hasNext()) {
                    val lang = keys.next()
                    val first = raw.optJSONArray(lang)?.optJSONObject(0)
                    subtitles += SubtitleOption(
                        lang = lang,
                        name = first?.optString("name")?.takeIf { it.isNotBlank() },
                        isAuto = isAuto,
                    )
                }
            }
            readSubs(obj.optJSONObject("subtitles"), isAuto = false)
            readSubs(obj.optJSONObject("automatic_captions"), isAuto = true)

            ResolvedMedia(
                videoId = obj.optString("id"),
                title = obj.optString("title", url),
                url = obj.optString("webpage_url", url),
                uploader = obj.optString("uploader").takeIf { it.isNotBlank() && it != "null" },
                durationSeconds = if (obj.isNull("duration")) null else obj.optInt("duration"),
                thumbnailUrl = obj.optString("thumbnail").takeIf { it.isNotBlank() && it != "null" }
                    ?: deriveYouTubeThumbnail(url),
                chaptersCount = obj.optJSONArray("chapters")?.length() ?: 0,
                platform = detectPlatform(url),
                videos = videos,
                audios = audios,
                subtitles = subtitles,
            )
        }

    override suspend fun expandPlaylistDetails(url: String): PlaylistDetails =
        withContext(Dispatchers.IO) {
            awaitReady()
            val req = YoutubeDLRequest(url)
                .addOption("--flat-playlist")
                .addOption("--dump-single-json")
                .addOption("--no-warnings")
            applyProxy(req)
            val resp = YoutubeDL.getInstance().execute(req)
            val obj = JSONObject(resp.out)
            val entries = obj.optJSONArray("entries") ?: JSONArray()
            val items = mutableListOf<PlaylistItemDraft>()
            for (i in 0 until entries.length()) {
                val e = entries.optJSONObject(i) ?: continue
                val title = e.optString("title").ifBlank { "Video ${i + 1}" }
                if (title == "[Deleted video]" || title == "[Private video]") continue
                val rawUrl = e.optString("url").ifBlank { e.optString("webpage_url") }
                if (rawUrl.isBlank()) continue
                val itemUrl = if (rawUrl.startsWith("http")) rawUrl else "https://www.youtube.com/watch?v=$rawUrl"
                items += PlaylistItemDraft(
                    index = i,
                    url = itemUrl,
                    videoId = e.optString("id"),
                    title = title,
                    durationSeconds = if (e.isNull("duration")) null else e.optInt("duration"),
                    thumbnailUrl = e.optString("thumbnail").takeIf { it.isNotBlank() && it != "null" }
                        ?: deriveYouTubeThumbnail(itemUrl),
                )
            }
            PlaylistDetails(
                title = obj.optString("title"),
                thumbnailUrl = items.firstOrNull()?.thumbnailUrl,
                items = items,
            )
        }

    override suspend fun listJobs(): List<DownloadJob> =
        jobs.values.toList().reversed()

    override suspend fun addJob(draft: AddJobDraft): DownloadJob {
        awaitReady()
        val id = UUID.randomUUID().toString()
        val cat = if (draft.outputMode == OutputMode.AUDIO_ONLY) DownloadCategory.AUDIO else DownloadCategory.VIDEO
        val job = DownloadJob(
            id = id,
            url = draft.url,
            title = draft.title.ifBlank { draft.url },
            category = cat,
            status = JobStatus.QUEUED,
            backendName = "android-local",
            outputMode = draft.outputMode,
            subLangs = draft.subLangs.split(',').map { it.trim() }.filter { it.isNotEmpty() },
            dualSubs = draft.dualSubs,
        )
        jobs[id] = job
        saveJobs()
        startDownload(job, draft)
        return job
    }

    private fun startDownload(job: DownloadJob, draft: AddJobDraft) {
        scope.launch {
            runCatching {
                updateJob(job.id) { it.copy(status = JobStatus.DOWNLOADING, error = null) }
                val outDir = downloadsDir()
                val req = YoutubeDLRequest(job.url)
                    .addOption("-o", "${outDir.absolutePath}/%(title)s [%(id)s].%(ext)s")
                    .addOption("--no-mtime")
                    .addOption("--newline")
                    .addOption("--print", "after_move:filepath")
                if (!isInstagramCarouselUrl(job.url)) {
                    req.addOption("--no-playlist")
                }
                applyProxy(req)

                if (draft.outputMode == OutputMode.AUDIO_ONLY || draft.effectiveQualitySpec == "mp3") {
                    req.addOption("-x")
                    req.addOption("--audio-format", "mp3")
                    req.addOption("--audio-quality", "192K")
                } else {
                    val spec = buildFormatSpec(draft)
                    req.addOption("-f", spec)
                    req.addOption("--merge-output-format", "mp4")
                }

                if (draft.includeSubs && job.subLangs.isNotEmpty()) {
                    req.addOption("--write-subs")
                    req.addOption("--write-auto-subs")
                    req.addOption("--sub-langs", job.subLangs.joinToString(","))
                    req.addOption("--sub-format", "srt")
                    if (draft.embedSubs) req.addOption("--embed-subs")
                }
                if (draft.embedChapters) {
                    req.addOption("--embed-chapters")
                }

                val resp = YoutubeDL.getInstance().execute(req, processId = job.id) { progress, _, line ->
                    val pct = progress.toDouble().coerceIn(0.0, 100.0)
                    val total = 1000L
                    val done = (pct * 10.0).toLong()
                    val statusHint = if (line.contains("Merging", ignoreCase = true) || line.contains("ExtractAudio", ignoreCase = true)) {
                        JobStatus.MERGING
                    } else {
                        JobStatus.DOWNLOADING
                    }
                    updateJob(job.id) {
                        it.copy(
                            status = statusHint,
                            downloadedBytes = done,
                            totalBytes = total,
                        )
                    }
                }

                val outputPath = resp.out
                    .lineSequence()
                    .map { it.trim() }
                    .lastOrNull { it.startsWith("/") && File(it).exists() }
                if (outputPath != null) {
                    MediaScannerConnection.scanFile(context, arrayOf(outputPath), null, null)
                }
                val fileSize = outputPath?.let { File(it).length() } ?: 0L
                updateJob(job.id) {
                    it.copy(
                        status = JobStatus.COMPLETED,
                        downloadedBytes = fileSize,
                        totalBytes = fileSize.takeIf { s -> s > 0L },
                        speedBps = 0.0,
                        outputPaths = if (outputPath != null) listOf(outputPath) else emptyList(),
                    )
                }
            }.onFailure { err ->
                val cur = jobs[job.id]
                if (cur != null && cur.status != JobStatus.CANCELLED && cur.status != JobStatus.PAUSED) {
                    updateJob(job.id) {
                        it.copy(
                            status = JobStatus.FAILED,
                            speedBps = 0.0,
                            error = err.message ?: "Download failed",
                        )
                    }
                }
            }
        }
    }

    private fun buildFormatSpec(draft: AddJobDraft): String {
        val spec = draft.effectiveQualitySpec
        if (spec.startsWith("fmt:")) {
            return spec.removePrefix("fmt:")
        }
        val height = Regex("""(\d+)p""").find(spec)?.groupValues?.get(1)?.toIntOrNull()
        return if (height != null) {
            "bestvideo[height<=$height][vcodec^=avc1]+bestaudio[acodec^=mp4a]/bestvideo[height<=$height]+bestaudio/best[height<=$height]/best"
        } else {
            "bestvideo[height<=1080][vcodec^=avc1]+bestaudio[acodec^=mp4a]/bestvideo+bestaudio/best"
        }
    }

    private fun updateJob(id: String, transform: (DownloadJob) -> DownloadJob) {
        val prev = jobs[id] ?: return
        jobs[id] = transform(prev)
        saveJobs()
    }

    override suspend fun pauseJob(jobId: String) {
        runCatching { YoutubeDL.getInstance().destroyProcessById(jobId) }
        updateJob(jobId) { it.copy(status = JobStatus.PAUSED, speedBps = 0.0) }
    }

    override suspend fun resumeJob(jobId: String) {
        val job = jobs[jobId] ?: return
        val draft = AddJobDraft(
            url = job.url,
            title = job.title,
            outputMode = job.outputMode,
            subLangs = job.subLangs.joinToString(","),
            includeSubs = job.subLangs.isNotEmpty(),
            dualSubs = job.dualSubs,
        )
        updateJob(jobId) { it.copy(status = JobStatus.QUEUED, error = null) }
        startDownload(job, draft)
    }

    override suspend fun cancelJob(jobId: String) {
        runCatching { YoutubeDL.getInstance().destroyProcessById(jobId) }
        updateJob(jobId) { it.copy(status = JobStatus.CANCELLED, speedBps = 0.0) }
    }

    override suspend fun removeJob(jobId: String) {
        runCatching { YoutubeDL.getInstance().destroyProcessById(jobId) }
        jobs.remove(jobId)
        saveJobs()
    }

    override suspend fun getSettings(): AppSettings = settings

    override suspend fun updateSettings(settings: AppSettings) {
        this.settings = settings
    }

    override suspend fun getEngineInfo(): UpdateStatus = withContext(Dispatchers.IO) {
        val ver = if (ensureReady()) runCatching { YoutubeDL.getInstance().version(context) }.getOrNull() else null
        val pkgVer = runCatching {
            context.packageManager.getPackageInfo(context.packageName, 0).versionName
        }.getOrNull() ?: "1.3.2"
        UpdateStatus(
            appVersion = pkgVer,
            engineVersion = ver,
            appStatusText = "Standalone Android mode (runs on-device, no PC needed).",
            engineStatusText = if (ver != null) "Embedded yt-dlp $ver ready." else "Initializing embedded yt-dlp…",
            keyringBackend = "android-standalone",
        )
    }

    override suspend fun checkUpdates(): UpdateStatus = withContext(Dispatchers.IO) {
        val base = getEngineInfo()
        val rel = runCatching {
            AndroidAppUpdater.checkLatestRelease(proxyUrl = settings.proxyUrl.takeIf { it.isNotBlank() })
        }.getOrNull()
        val nowIso = java.time.Instant.now().toString()
        if (rel != null) {
            val available = AndroidAppUpdater.isNewerVersion(rel.latestVersion, base.appVersion)
            base.copy(
                appLatest = rel.latestVersion,
                appUpdateAvailable = available,
                appReleaseUrl = rel.releaseUrl,
                appDownloadUrl = rel.downloadUrl ?: rel.releaseUrl,
                appReleaseNotes = rel.releaseNotes,
                appStatusText = if (available && rel.latestVersion != null) {
                    "New version v${rel.latestVersion} available — tap Download update."
                } else {
                    "Fetchly v${base.appVersion} already up to date."
                },
                checkedAt = nowIso,
            )
        } else {
            base.copy(checkedAt = nowIso)
        }
    }

    override suspend fun runUpdates(prefs: UpdatePreferences, install: Boolean, proxyUrl: String): UpdateStatus =
        withContext(Dispatchers.IO) {
            val checked = if (prefs.checkApp) {
                val base = getEngineInfo()
                val rel = runCatching {
                    AndroidAppUpdater.checkLatestRelease(
                        includePrerelease = prefs.appPrerelease,
                        proxyUrl = if (prefs.useProxy) proxyUrl else null,
                    )
                }.getOrNull()
                val nowIso = java.time.Instant.now().toString()
                if (rel != null) {
                    val available = AndroidAppUpdater.isNewerVersion(rel.latestVersion, base.appVersion)
                    base.copy(
                        appLatest = rel.latestVersion,
                        appUpdateAvailable = available,
                        appReleaseUrl = rel.releaseUrl,
                        appDownloadUrl = rel.downloadUrl ?: rel.releaseUrl,
                        appReleaseNotes = rel.releaseNotes,
                        appStatusText = if (available && rel.latestVersion != null) {
                            "New version v${rel.latestVersion} available — tap Download update."
                        } else {
                            "Fetchly v${base.appVersion} already up to date."
                        },
                        checkedAt = nowIso,
                    )
                } else {
                    base.copy(checkedAt = nowIso)
                }
            } else {
                getEngineInfo()
            }
            if (install && prefs.checkEngine) {
                val receipt = updateEngine()
                return@withContext checked.copy(
                    lastReceipt = receipt,
                    engineStatusText = receipt.message,
                )
            }
            checked
        }

    override suspend fun updateEngine(): UpdateReceipt = withContext(Dispatchers.IO) {
        runCatching {
            awaitReady()
            val prev = YoutubeDL.getInstance().version(context)
            val status = YoutubeDL.getInstance().updateYoutubeDL(context, YoutubeDL.UpdateChannel.STABLE)
            val after = YoutubeDL.getInstance().version(context)
            UpdateReceipt(
                target = "yt-dlp",
                status = "verified",
                previousVersion = prev,
                newVersion = after,
                message = "Android yt-dlp update: ${status?.name ?: "DONE"} ($after)",
            )
        }.getOrElse { err ->
            UpdateReceipt(
                target = "yt-dlp",
                status = "failed",
                message = err.message ?: "yt-dlp update failed",
            )
        }
    }

    override suspend fun checkMediaEnv(): MediaEnvStatus = MediaEnvStatus(
        packageManager = "android-bundled",
        defaultPlayer = "Android Gallery",
        av1Supported = true,
        mpvInstalled = false,
        ffmpegInstalled = true,
    )

    private fun normalizeVcodec(raw: String): String {
        val c = raw.lowercase()
        return when {
            c.startsWith("av01") || c == "av1" -> "av1"
            c.startsWith("vp09") || c.startsWith("vp9") -> "vp9"
            c.startsWith("hev1") || c.startsWith("hvc1") || c.startsWith("hevc") -> "hevc"
            c.startsWith("avc1") || c.startsWith("h264") -> "h264"
            else -> c.substringBefore('.')
        }
    }

    private fun normalizeAcodec(raw: String): String {
        val c = raw.lowercase()
        return when {
            c.startsWith("opus") -> "opus"
            c.startsWith("mp4a") || c.startsWith("aac") -> "aac"
            c.startsWith("vorbis") -> "vorbis"
            c.startsWith("flac") -> "flac"
            c.startsWith("mp3") -> "mp3"
            else -> c.substringBefore('.')
        }
    }
}
