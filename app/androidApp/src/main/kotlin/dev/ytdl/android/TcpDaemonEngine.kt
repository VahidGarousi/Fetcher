package dev.ytdl.android

import dev.ytdl.shared.engine.DownloaderEngine
import dev.ytdl.shared.model.AddJobDraft
import dev.ytdl.shared.model.AppSettings
import dev.ytdl.shared.model.AudioFormatOption
import dev.ytdl.shared.model.DaemonRpcException
import dev.ytdl.shared.model.DownloadCategory
import dev.ytdl.shared.model.DownloadJob
import dev.ytdl.shared.model.ImageAssetOption
import dev.ytdl.shared.model.JobStatus
import dev.ytdl.shared.model.MediaComponentInfo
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
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import org.json.JSONArray
import org.json.JSONObject
import java.io.BufferedReader
import java.io.BufferedWriter
import java.io.InputStreamReader
import java.io.OutputStreamWriter
import java.net.InetSocketAddress
import java.net.Socket
import java.nio.charset.StandardCharsets

/**
 * Android companion NDJSON TCP client talking to `ytdl daemon --tcp <host:port>`.
 * Defaults to `10.0.2.2:47890`, which maps to the host machine loopback from Android Emulator.
 */
class TcpDaemonEngine(
    private val defaultHost: String = "10.0.2.2",
    private val defaultPort: Int = 47890,
    private val connectTimeoutMs: Int = 3000,
    private val readTimeoutMs: Int = 15000,
) : DownloaderEngine {

    private fun rpc(method: String, params: JSONObject = JSONObject()): JSONObject {
        val req = JSONObject()
            .put("id", 1)
            .put("method", method)
            .put("params", params)
        val raw = Socket().use { socket ->
            socket.connect(InetSocketAddress(defaultHost, defaultPort), connectTimeoutMs)
            socket.soTimeout = readTimeoutMs
            val writer = BufferedWriter(OutputStreamWriter(socket.getOutputStream(), StandardCharsets.UTF_8))
            writer.write(req.toString())
            writer.newLine()
            writer.flush()
            val reader = BufferedReader(InputStreamReader(socket.getInputStream(), StandardCharsets.UTF_8))
            reader.readLine() ?: error("Empty response from daemon at $defaultHost:$defaultPort")
        }
        return JSONObject(raw)
    }

    private fun requireOk(resp: JSONObject): Any? {
        if (!resp.optBoolean("ok", false)) {
            throw DaemonRpcException(
                message = resp.optString("error", "Daemon error"),
                errorKind = resp.optString("error_kind").takeIf { it.isNotBlank() },
                errorHint = resp.optString("error_hint").takeIf { it.isNotBlank() },
                suggestEngineUpdate = resp.optBoolean("suggest_engine_update", false),
                suggestCookies = resp.optBoolean("suggest_cookies", false),
            )
        }
        return resp.opt("result")
    }

    private fun parseReceipt(obj: JSONObject?): UpdateReceipt? {
        if (obj == null) return null
        return UpdateReceipt(
            operationId = obj.optString("operation_id"),
            target = obj.optString("target"),
            status = obj.optString("status"),
            previousVersion = obj.optString("previous_version").takeIf { it.isNotBlank() },
            newVersion = obj.optString("new_version").takeIf { it.isNotBlank() },
            sha256 = obj.optString("sha256").takeIf { it.isNotBlank() },
            message = obj.optString("message"),
            completedAt = obj.optString("completed_at"),
        )
    }

    private fun parseUpdateStatus(obj: JSONObject): UpdateStatus = UpdateStatus(
        appVersion = obj.optString("app_version", "1.3.1"),
        appLatest = obj.optString("app_latest").takeIf { it.isNotBlank() && it != "null" },
        appUpdateAvailable = obj.optBoolean("app_update_available", false),
        appReleaseUrl = obj.optString("app_release_url", "https://github.com/VahidGarousi/Fetchly/releases"),
        appDownloadUrl = obj.optString("app_download_url", "https://github.com/VahidGarousi/Fetchly/releases"),
        appReleaseNotes = obj.optString("app_release_notes"),
        appStatusText = obj.optString("app_status_text"),
        engineVersion = obj.optString("engine_version").takeIf { it.isNotBlank() && it != "null" },
        engineLatest = obj.optString("engine_latest").takeIf { it.isNotBlank() && it != "null" },
        engineUpdateAvailable = obj.optBoolean("engine_update_available", false),
        engineReleaseUrl = obj.optString("engine_release_url", "https://github.com/yt-dlp/yt-dlp/releases"),
        engineDownloadUrl = obj.optString("engine_download_url", "https://github.com/yt-dlp/yt-dlp/releases"),
        engineStatusText = obj.optString("engine_status_text"),
        packsStatusText = obj.optString("packs_status_text"),
        cookiesFromBrowser = obj.optString("cookies_from_browser"),
        keyringBackend = obj.optString("keyring_backend", "unavailable"),
        packVerification = obj.optString("pack_verification", "ed25519+sha256"),
        installedPacksCount = obj.optJSONArray("installed_packs")?.length() ?: 0,
        lastReceipt = parseReceipt(obj.optJSONObject("last_receipt")),
        checkedAt = obj.optString("checked_at").takeIf { it.isNotBlank() && it != "null" },
        checkError = obj.optString("check_error").takeIf { it.isNotBlank() && it != "null" },
    )

    private fun parseJob(obj: JSONObject): DownloadJob {
        val status = runCatching { JobStatus.valueOf(obj.optString("status", "queued").uppercase()) }
            .getOrDefault(JobStatus.QUEUED)
        val cat = DownloadCategory.entries.firstOrNull { it.wireName == obj.optString("category") }
            ?: DownloadCategory.VIDEO
        val mode = OutputMode.entries.firstOrNull { it.wireName == obj.optString("output_mode") }
            ?: OutputMode.MERGE
        val subs = obj.optJSONArray("sub_langs")?.toStringList().orEmpty()
        val paths = obj.optJSONArray("output_paths")?.toStringList().orEmpty()
        return DownloadJob(
            id = obj.optString("job_id"),
            url = obj.optString("url"),
            title = obj.optString("title").ifBlank { obj.optString("url") },
            category = cat,
            status = status,
            downloadedBytes = obj.optLong("downloaded_bytes", 0L),
            totalBytes = if (obj.isNull("total_bytes")) null else obj.optLong("total_bytes"),
            speedBps = obj.optDouble("speed_bps", 0.0),
            backendName = obj.optString("backend_name").takeIf { it.isNotBlank() },
            outputMode = mode,
            subLangs = subs,
            dualSubs = obj.optBoolean("dual_subs", false),
            error = obj.optString("error").takeIf { it.isNotBlank() },
            outputPaths = paths,
        )
    }

    private fun JSONArray.toStringList(): List<String> =
        (0 until length()).mapNotNull { optString(it).takeIf(String::isNotBlank) }

    override suspend fun ping(): Boolean = withContext(Dispatchers.IO) {
        runCatching { rpc("ping").optBoolean("ok", false) }.getOrDefault(false)
    }

    override suspend fun resolveUrl(url: String, profile: RankingProfile): ResolvedMedia =
        withContext(Dispatchers.IO) {
            val obj = requireOk(
                rpc("resolve_url", JSONObject().put("url", url).put("ranking_profile", profile.wireName))
            ) as JSONObject
            val videos = buildList {
                val arr = obj.optJSONArray("videos") ?: return@buildList
                for (i in 0 until arr.length()) {
                    val v = arr.optJSONObject(i) ?: continue
                    add(
                        VideoFormatOption(
                            formatId = v.optString("format_id"),
                            ext = v.optString("ext", "mp4"),
                            kind = v.optString("kind", "video"),
                            resolution = v.optString("resolution", "?"),
                            fps = if (v.isNull("fps")) null else v.optDouble("fps"),
                            tbrKbps = if (v.isNull("tbr_kbps")) null else v.optDouble("tbr_kbps"),
                            vcodecFamily = v.optString("vcodec_family").takeIf { it.isNotBlank() },
                            dynamicRange = v.optString("dynamic_range").takeIf { it.isNotBlank() },
                            isHdr = v.optBoolean("is_hdr", false),
                            filesize = if (v.isNull("filesize")) null else v.optLong("filesize"),
                            hasDrm = v.optBoolean("has_drm", false),
                        )
                    )
                }
            }
            val audios = buildList {
                val arr = obj.optJSONArray("audios") ?: return@buildList
                for (i in 0 until arr.length()) {
                    val a = arr.optJSONObject(i) ?: continue
                    add(
                        AudioFormatOption(
                            formatId = a.optString("format_id"),
                            ext = a.optString("ext", "m4a"),
                            acodecFamily = a.optString("acodec_family").takeIf { it.isNotBlank() },
                            abrKbps = if (a.isNull("abr_kbps")) null else a.optDouble("abr_kbps"),
                            sampleRateHz = if (a.isNull("sample_rate_hz")) null else a.optInt("sample_rate_hz"),
                            channels = if (a.isNull("channels")) null else a.optInt("channels"),
                            language = a.optString("language").takeIf { it.isNotBlank() },
                            isOriginalAudio = a.optBoolean("is_original_audio", false),
                            isDrc = a.optBoolean("is_drc", false),
                            filesize = if (a.isNull("filesize")) null else a.optLong("filesize"),
                        )
                    )
                }
            }
            val subtitles = buildList {
                val arr = obj.optJSONArray("subtitles") ?: return@buildList
                for (i in 0 until arr.length()) {
                    val s = arr.optJSONObject(i) ?: continue
                    add(
                        SubtitleOption(
                            lang = s.optString("lang"),
                            name = s.optString("name").takeIf { it.isNotBlank() },
                            isAuto = s.optBoolean("is_auto", false),
                        )
                    )
                }
            }
            val images = buildList {
                val arr = obj.optJSONArray("images") ?: return@buildList
                for (i in 0 until arr.length()) {
                    val im = arr.optJSONObject(i) ?: continue
                    val imUrl = im.optString("url").takeIf { it.isNotBlank() } ?: continue
                    add(
                        ImageAssetOption(
                            url = imUrl,
                            ext = im.optString("ext", "jpg"),
                            width = if (im.isNull("width")) null else im.optInt("width"),
                            height = if (im.isNull("height")) null else im.optInt("height"),
                            index = im.optInt("index", i + 1),
                        )
                    )
                }
            }
            ResolvedMedia(
                videoId = obj.optString("video_id"),
                title = obj.optString("title", url),
                url = obj.optString("url", url),
                uploader = obj.optString("uploader").takeIf { it.isNotBlank() },
                durationSeconds = if (obj.isNull("duration_seconds")) null else obj.optInt("duration_seconds"),
                thumbnailUrl = obj.optString("thumbnail_url").takeIf { it.isNotBlank() } ?: deriveYouTubeThumbnail(url),
                chaptersCount = obj.optJSONArray("chapters")?.length() ?: obj.optInt("chapters_count", 0),
                platform = obj.optString("platform").takeIf { it.isNotBlank() } ?: detectPlatform(url),
                videos = videos,
                audios = audios,
                images = images,
                subtitles = subtitles,
            )
        }

    override suspend fun expandPlaylist(url: String): List<String> = withContext(Dispatchers.IO) {
        val obj = requireOk(rpc("expand_playlist", JSONObject().put("url", url))) as? JSONObject
        obj?.optJSONArray("urls")?.toStringList().orEmpty().ifEmpty { listOf(url) }
    }

    override suspend fun expandPlaylistDetails(url: String): PlaylistDetails = withContext(Dispatchers.IO) {
        val obj = requireOk(rpc("expand_playlist", JSONObject().put("url", url))) as? JSONObject
        val arr = obj?.optJSONArray("items")
        val items = if (arr != null && arr.length() > 0) {
            buildList {
                for (i in 0 until arr.length()) {
                    val it = arr.optJSONObject(i) ?: continue
                    val itemUrl = it.optString("url").takeIf(String::isNotBlank) ?: continue
                    add(
                        PlaylistItemDraft(
                            index = i,
                            url = itemUrl,
                            videoId = it.optString("video_id"),
                            title = it.optString("title").ifBlank { itemUrl },
                            durationSeconds = if (it.isNull("duration_seconds")) null else it.optInt("duration_seconds"),
                            thumbnailUrl = it.optString("thumbnail_url").takeIf(String::isNotBlank)
                                ?: deriveYouTubeThumbnail(itemUrl),
                        )
                    )
                }
            }
        } else {
            val urls = obj?.optJSONArray("urls")?.toStringList().orEmpty()
            urls.mapIndexed { idx, u ->
                PlaylistItemDraft(index = idx, url = u, title = "Video ${idx + 1}", thumbnailUrl = deriveYouTubeThumbnail(u))
            }
        }
        val cover = obj?.optString("thumbnail_url")?.takeIf(String::isNotBlank)
            ?: items.firstOrNull()?.thumbnailUrl
        PlaylistDetails(
            title = obj?.optString("title").orEmpty(),
            thumbnailUrl = cover,
            items = items,
        )
    }

    override suspend fun listJobs(): List<DownloadJob> = withContext(Dispatchers.IO) {
        val arr = requireOk(rpc("list_jobs")) as? JSONArray ?: return@withContext emptyList()
        (0 until arr.length()).mapNotNull { arr.optJSONObject(it)?.let(::parseJob) }
    }

    override suspend fun addJob(draft: AddJobDraft): DownloadJob = withContext(Dispatchers.IO) {
        val langs = JSONArray(
            draft.subLangs.split(',').map { it.trim() }.filter { it.isNotEmpty() }
        )
        val params = JSONObject()
            .put("url", draft.url)
            .put("title", draft.title)
            .put("media_id", draft.mediaId ?: JSONObject.NULL)
            .put("quality", draft.effectiveQualitySpec)
            .put("ranking_profile", draft.rankingProfile.wireName)
            .put("output_mode", draft.outputMode.wireName)
            .put("sub_langs", langs)
            .put("dual_subs", draft.dualSubs)
            .put("embed_subs", draft.embedSubs)
            .put("embed_chapters", draft.embedChapters)
            .put("sub_bom", draft.subBom)
        val obj = requireOk(rpc("add_job", params)) as JSONObject
        parseJob(obj)
    }

    override suspend fun pauseJob(jobId: String) = withContext(Dispatchers.IO) {
        requireOk(rpc("pause_job", JSONObject().put("job_id", jobId)))
        Unit
    }

    override suspend fun resumeJob(jobId: String) = withContext(Dispatchers.IO) {
        requireOk(rpc("resume_job", JSONObject().put("job_id", jobId)))
        Unit
    }

    override suspend fun cancelJob(jobId: String) = withContext(Dispatchers.IO) {
        requireOk(rpc("cancel_job", JSONObject().put("job_id", jobId)))
        Unit
    }

    override suspend fun removeJob(jobId: String) = withContext(Dispatchers.IO) {
        requireOk(rpc("remove_job", JSONObject().put("job_id", jobId)))
        Unit
    }

    override suspend fun getSettings(): AppSettings = AppSettings(daemonEndpoint = "$defaultHost:$defaultPort")

    override suspend fun updateSettings(settings: AppSettings) = withContext(Dispatchers.IO) {
        val payload = JSONObject()
            .put("language", settings.language.code)
            .put("ranking_profile", settings.rankingProfile.wireName)
            .put("speed_limit_bps", settings.speedLimitKbps * 1024L)
            .put("proxy_url", settings.proxyUrl)
            .put("post_action", settings.postAction.wireName)
        requireOk(rpc("update_settings", JSONObject().put("settings", payload)))
        Unit
    }

    override suspend fun getEngineInfo(): UpdateStatus = withContext(Dispatchers.IO) {
        parseUpdateStatus(requireOk(rpc("get_engine_info")) as JSONObject)
    }

    override suspend fun checkUpdates(): UpdateStatus = withContext(Dispatchers.IO) {
        parseUpdateStatus(requireOk(rpc("check_updates")) as JSONObject)
    }

    override suspend fun runUpdates(prefs: UpdatePreferences, install: Boolean, proxyUrl: String): UpdateStatus = withContext(Dispatchers.IO) {
        val params = JSONObject()
            .put("check_app", prefs.checkApp)
            .put("app_prerelease", prefs.appPrerelease)
            .put("check_engine", prefs.checkEngine)
            .put("engine_prerelease", prefs.enginePrerelease)
            .put("check_packs", prefs.checkPacks)
            .put("use_proxy", prefs.useProxy)
            .put("proxy_url", proxyUrl)
            .put("install", install)
        parseUpdateStatus(requireOk(rpc("run_updates", params)) as JSONObject)
    }

    override suspend fun updateEngine(): UpdateReceipt = withContext(Dispatchers.IO) {
        parseReceipt(requireOk(rpc("update_engine")) as? JSONObject)
            ?: UpdateReceipt(status = "failed", message = "Empty receipt from daemon")
    }

    override suspend fun setBrowserCookies(browser: String): MediaComponentInfo? = withContext(Dispatchers.IO) {
        val obj = requireOk(rpc("set_browser_cookies", JSONObject().put("browser", browser))) as? JSONObject
        val need = obj?.optJSONObject("needs_install") ?: return@withContext null
        MediaComponentInfo(
            id = need.optString("id"),
            label = need.optString("label"),
            installed = need.optBoolean("installed", false),
            reason = need.optString("reason"),
            packageName = need.optString("package_name"),
            installCommand = need.optString("install_command"),
            canInstall = need.optBoolean("can_install", false),
        )
    }

    override suspend fun checkMediaEnv(): MediaEnvStatus = withContext(Dispatchers.IO) {
        val obj = requireOk(rpc("check_media_env")) as JSONObject
        val arr = obj.optJSONArray("components")
        val comps = buildList {
            if (arr != null) {
                for (i in 0 until arr.length()) {
                    val m = arr.optJSONObject(i) ?: continue
                    add(
                        MediaComponentInfo(
                            id = m.optString("id"),
                            label = m.optString("label"),
                            installed = m.optBoolean("installed", false),
                            reason = m.optString("reason"),
                            packageName = m.optString("package_name"),
                            installCommand = m.optString("install_command"),
                            canInstall = m.optBoolean("can_install", false),
                        )
                    )
                }
            }
        }
        MediaEnvStatus(
            packageManager = obj.optString("package_manager", "unknown"),
            defaultPlayer = obj.optString("default_player"),
            av1Supported = obj.optBoolean("av1_supported", true),
            mpvInstalled = obj.optBoolean("mpv_installed", false),
            ffmpegInstalled = obj.optBoolean("ffmpeg_installed", true),
            components = comps,
        )
    }

    override suspend fun installMediaComponent(id: String, confirmed: Boolean): UpdateReceipt = withContext(Dispatchers.IO) {
        val params = JSONObject().put("id", id).put("confirmed", confirmed)
        parseReceipt(requireOk(rpc("install_media_component", params)) as? JSONObject)
            ?: UpdateReceipt(status = "failed", message = "Empty receipt from daemon")
    }
}
