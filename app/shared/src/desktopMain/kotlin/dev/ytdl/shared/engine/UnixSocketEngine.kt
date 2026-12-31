package dev.ytdl.shared.engine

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
import java.net.InetSocketAddress
import java.net.Socket
import java.net.StandardProtocolFamily
import java.net.UnixDomainSocketAddress
import java.nio.ByteBuffer
import java.nio.channels.SocketChannel
import java.nio.charset.StandardCharsets
import java.nio.file.Path

/**
 * JVM/Desktop NDJSON client talking to ytdl-daemon over a Unix domain socket
 * (Linux/macOS) or loopback TCP socket (Windows).
 */
class UnixSocketEngine(
    private val socketPath: Path = defaultSocketPath(),
    private val tcpEndpoint: Pair<String, Int>? = null,
) : DownloaderEngine {

    private fun escapeJson(value: String): String =
        buildString(value.length + 2) {
            append('"')
            for (ch in value) {
                when (ch) {
                    '\\' -> append("\\\\")
                    '"' -> append("\\\"")
                    '\n' -> append("\\n")
                    '\r' -> append("\\r")
                    '\t' -> append("\\t")
                    else -> append(ch)
                }
            }
            append('"')
        }

    private fun sendUnixLine(line: String): String {
        val address = UnixDomainSocketAddress.of(socketPath)
        return SocketChannel.open(StandardProtocolFamily.UNIX).use { channel ->
            channel.connect(address)
            val outBuf = ByteBuffer.wrap(line.toByteArray(StandardCharsets.UTF_8))
            while (outBuf.hasRemaining()) channel.write(outBuf)

            val bytesOut = java.io.ByteArrayOutputStream()
            val inBuf = ByteBuffer.allocate(16384)
            while (true) {
                inBuf.clear()
                val read = channel.read(inBuf)
                if (read <= 0) break
                inBuf.flip()
                val arr = ByteArray(read)
                inBuf.get(arr)
                val nl = arr.indexOf('\n'.code.toByte())
                if (nl >= 0) {
                    bytesOut.write(arr, 0, nl)
                    break
                }
                bytesOut.write(arr)
            }
            bytesOut.toString(StandardCharsets.UTF_8)
        }
    }

    private fun sendTcpLine(host: String, port: Int, line: String): String {
        return Socket().use { socket ->
            socket.connect(InetSocketAddress(host, port), TCP_CONNECT_TIMEOUT_MS)
            socket.soTimeout = TCP_READ_TIMEOUT_MS
            val out = socket.getOutputStream()
            out.write(line.toByteArray(StandardCharsets.UTF_8))
            out.flush()
            val input = socket.getInputStream().bufferedReader(StandardCharsets.UTF_8)
            input.readLine() ?: error("Empty response from daemon at $host:$port")
        }
    }

    private suspend fun rpc(method: String, paramsJson: String = "{}"): Map<String, Any?> =
        withContext(Dispatchers.IO) {
            val line = """{"id":1,"method":${escapeJson(method)},"params":$paramsJson}""" + "\n"
            val raw = if (tcpEndpoint != null) {
                sendTcpLine(tcpEndpoint.first, tcpEndpoint.second, line)
            } else {
                sendUnixLine(line)
            }
            val parsed = MiniJson.parse(raw)
            @Suppress("UNCHECKED_CAST")
            (parsed as? Map<String, Any?>) ?: error("Invalid JSON response from daemon")
        }

    @Suppress("UNCHECKED_CAST")
    private fun requireOkResult(resp: Map<String, Any?>): Any? {
        if (resp["ok"] != true) {
            throw DaemonRpcException(
                message = (resp["error"] as? String) ?: "Daemon error",
                errorKind = resp["error_kind"] as? String,
                errorHint = resp["error_hint"] as? String,
                suggestEngineUpdate = (resp["suggest_engine_update"] as? Boolean) ?: false,
                suggestCookies = (resp["suggest_cookies"] as? Boolean) ?: false,
            )
        }
        return resp["result"]
    }

    @Suppress("UNCHECKED_CAST")
    private fun parseReceipt(raw: Any?): UpdateReceipt? {
        val m = raw as? Map<String, Any?> ?: return null
        return UpdateReceipt(
            operationId = m["operation_id"]?.toString().orEmpty(),
            target = m["target"]?.toString().orEmpty(),
            status = m["status"]?.toString().orEmpty(),
            previousVersion = m["previous_version"] as? String,
            newVersion = m["new_version"] as? String,
            sha256 = m["sha256"] as? String,
            message = m["message"]?.toString().orEmpty(),
            completedAt = m["completed_at"]?.toString().orEmpty(),
        )
    }

    @Suppress("UNCHECKED_CAST")
    private fun parseUpdateStatus(map: Map<String, Any?>): UpdateStatus {
        val packs = (map["installed_packs"] as? List<Any?>).orEmpty()
        return UpdateStatus(
            appVersion = (map["app_version"] as? String) ?: "1.3.4",
            appLatest = map["app_latest"] as? String,
            appUpdateAvailable = (map["app_update_available"] as? Boolean) ?: false,
            appReleaseUrl = (map["app_release_url"] as? String) ?: "https://github.com/VahidGarousi/Fetchly/releases",
            appDownloadUrl = (map["app_download_url"] as? String) ?: "https://github.com/VahidGarousi/Fetchly/releases",
            appReleaseNotes = (map["app_release_notes"] as? String).orEmpty(),
            appStatusText = (map["app_status_text"] as? String).orEmpty(),
            engineVersion = map["engine_version"] as? String,
            engineLatest = map["engine_latest"] as? String,
            engineUpdateAvailable = (map["engine_update_available"] as? Boolean) ?: false,
            engineReleaseUrl = (map["engine_release_url"] as? String) ?: "https://github.com/yt-dlp/yt-dlp/releases",
            engineDownloadUrl = (map["engine_download_url"] as? String) ?: "https://github.com/yt-dlp/yt-dlp/releases",
            engineStatusText = (map["engine_status_text"] as? String).orEmpty(),
            packsStatusText = (map["packs_status_text"] as? String).orEmpty(),
            cookiesFromBrowser = (map["cookies_from_browser"] as? String).orEmpty(),
            keyringBackend = (map["keyring_backend"] as? String) ?: "unavailable",
            packVerification = (map["pack_verification"] as? String) ?: "ed25519+sha256",
            installedPacksCount = packs.size,
            lastReceipt = parseReceipt(map["last_receipt"]),
            checkedAt = map["checked_at"] as? String,
            checkError = map["check_error"] as? String,
        )
    }

    private fun parseJob(map: Map<String, Any?>): DownloadJob {
        val statusStr = (map["status"] as? String)?.uppercase() ?: "QUEUED"
        val status = JobStatus.entries.firstOrNull { it.name == statusStr } ?: JobStatus.QUEUED
        val catStr = (map["category"] as? String)?.lowercase() ?: "video"
        val cat = DownloadCategory.entries.firstOrNull { it.wireName == catStr } ?: DownloadCategory.VIDEO
        val modeStr = (map["output_mode"] as? String)?.lowercase() ?: "merge"
        val mode = OutputMode.entries.firstOrNull { it.wireName == modeStr } ?: OutputMode.MERGE
        @Suppress("UNCHECKED_CAST")
        val paths = (map["output_paths"] as? List<Any?>)?.mapNotNull { it as? String } ?: emptyList()
        @Suppress("UNCHECKED_CAST")
        val subs = (map["sub_langs"] as? List<Any?>)?.mapNotNull { it as? String } ?: emptyList()
        return DownloadJob(
            id = map["job_id"]?.toString().orEmpty(),
            url = map["url"]?.toString().orEmpty(),
            title = map["title"]?.toString().orEmpty(),
            category = cat,
            status = status,
            downloadedBytes = (map["downloaded_bytes"] as? Number)?.toLong() ?: 0L,
            totalBytes = (map["total_bytes"] as? Number)?.toLong(),
            speedBps = (map["speed_bps"] as? Number)?.toDouble() ?: 0.0,
            backendName = map["backend_name"] as? String,
            outputMode = mode,
            subLangs = subs,
            dualSubs = (map["dual_subs"] as? Boolean) ?: false,
            error = map["error"] as? String,
            outputPaths = paths,
        )
    }

    override suspend fun ping(): Boolean =
        runCatching { rpc("ping")["ok"] == true }.getOrDefault(false)

    @Suppress("UNCHECKED_CAST")
    override suspend fun resolveUrl(url: String, profile: RankingProfile): ResolvedMedia {
        val params = """{"url":${escapeJson(url)},"ranking_profile":${escapeJson(profile.wireName)}}"""
        val map = requireOkResult(rpc("resolve_url", params)) as Map<String, Any?>
        val videos = ((map["videos"] as? List<Any?>) ?: emptyList()).mapNotNull { raw ->
            val v = raw as? Map<String, Any?> ?: return@mapNotNull null
            VideoFormatOption(
                formatId = v["format_id"]?.toString().orEmpty(),
                ext = v["ext"]?.toString().orEmpty(),
                kind = v["kind"]?.toString() ?: "video",
                resolution = v["resolution"]?.toString() ?: "?",
                fps = (v["fps"] as? Number)?.toDouble(),
                tbrKbps = (v["tbr_kbps"] as? Number)?.toDouble(),
                vcodecFamily = v["vcodec_family"] as? String,
                dynamicRange = v["dynamic_range"] as? String,
                isHdr = (v["is_hdr"] as? Boolean) ?: false,
                filesize = (v["filesize"] as? Number)?.toLong(),
                hasDrm = (v["has_drm"] as? Boolean) ?: false,
            )
        }
        val audios = ((map["audios"] as? List<Any?>) ?: emptyList()).mapNotNull { raw ->
            val a = raw as? Map<String, Any?> ?: return@mapNotNull null
            AudioFormatOption(
                formatId = a["format_id"]?.toString().orEmpty(),
                ext = a["ext"]?.toString().orEmpty(),
                acodecFamily = a["acodec_family"] as? String,
                abrKbps = (a["abr_kbps"] as? Number)?.toDouble(),
                sampleRateHz = (a["sample_rate_hz"] as? Number)?.toInt(),
                channels = (a["channels"] as? Number)?.toInt(),
                language = a["language"] as? String,
                isOriginalAudio = (a["is_original_audio"] as? Boolean) ?: false,
                isDrc = (a["is_drc"] as? Boolean) ?: false,
                filesize = (a["filesize"] as? Number)?.toLong(),
            )
        }
        val subtitles = ((map["subtitles"] as? List<Any?>) ?: emptyList()).mapNotNull { raw ->
            val s = raw as? Map<String, Any?> ?: return@mapNotNull null
            SubtitleOption(
                lang = s["lang"]?.toString().orEmpty(),
                name = s["name"] as? String,
                isAuto = (s["is_auto"] as? Boolean) ?: false,
            )
        }
        val images = ((map["images"] as? List<Any?>) ?: emptyList()).mapNotNull { raw ->
            val im = raw as? Map<String, Any?> ?: return@mapNotNull null
            val imUrl = im["url"]?.toString()?.takeIf { it.isNotBlank() } ?: return@mapNotNull null
            ImageAssetOption(
                url = imUrl,
                ext = im["ext"]?.toString() ?: "jpg",
                width = (im["width"] as? Number)?.toInt(),
                height = (im["height"] as? Number)?.toInt(),
                index = (im["index"] as? Number)?.toInt() ?: 1,
            )
        }
        val chapters = (map["chapters"] as? List<Any?>) ?: emptyList()
        return ResolvedMedia(
            videoId = map["video_id"]?.toString().orEmpty(),
            title = map["title"]?.toString() ?: url,
            url = map["url"]?.toString() ?: url,
            uploader = map["uploader"] as? String,
            durationSeconds = (map["duration_seconds"] as? Number)?.toInt(),
            thumbnailUrl = (map["thumbnail_url"] as? String)?.takeIf { it.isNotBlank() } ?: deriveYouTubeThumbnail(url),
            chaptersCount = chapters.size,
            platform = (map["platform"] as? String)?.takeIf { it.isNotBlank() } ?: detectPlatform(url),
            videos = videos,
            audios = audios,
            images = images,
            subtitles = subtitles,
        )
    }

    @Suppress("UNCHECKED_CAST")
    override suspend fun expandPlaylist(url: String): List<String> {
        val map = requireOkResult(rpc("expand_playlist", """{"url":${escapeJson(url)}}""")) as? Map<String, Any?>
        val list = map?.get("urls") as? List<Any?> ?: return listOf(url)
        return list.mapNotNull { it?.toString()?.takeIf(String::isNotBlank) }.ifEmpty { listOf(url) }
    }

    @Suppress("UNCHECKED_CAST")
    override suspend fun expandPlaylistDetails(url: String): PlaylistDetails {
        val map = requireOkResult(rpc("expand_playlist", """{"url":${escapeJson(url)}}""")) as? Map<String, Any?>
        val rawItems = (map?.get("items") as? List<Any?>).orEmpty()
        val items = if (rawItems.isNotEmpty()) {
            rawItems.mapIndexedNotNull { idx, raw ->
                val it = raw as? Map<String, Any?> ?: return@mapIndexedNotNull null
                val itemUrl = it["url"]?.toString()?.takeIf(String::isNotBlank) ?: return@mapIndexedNotNull null
                PlaylistItemDraft(
                    index = idx,
                    url = itemUrl,
                    videoId = it["video_id"]?.toString().orEmpty(),
                    title = it["title"]?.toString()?.ifBlank { itemUrl } ?: itemUrl,
                    durationSeconds = (it["duration_seconds"] as? Number)?.toInt(),
                    thumbnailUrl = (it["thumbnail_url"] as? String)?.takeIf(String::isNotBlank)
                        ?: deriveYouTubeThumbnail(itemUrl),
                )
            }
        } else {
            val urls = (map?.get("urls") as? List<Any?>).orEmpty().mapNotNull { it?.toString()?.takeIf(String::isNotBlank) }
            urls.mapIndexed { idx, u ->
                PlaylistItemDraft(index = idx, url = u, title = "Video ${idx + 1}", thumbnailUrl = deriveYouTubeThumbnail(u))
            }
        }
        val cover = (map?.get("thumbnail_url") as? String)?.takeIf(String::isNotBlank)
            ?: items.firstOrNull()?.thumbnailUrl
        return PlaylistDetails(
            title = map?.get("title")?.toString().orEmpty(),
            thumbnailUrl = cover,
            items = items,
        )
    }

    @Suppress("UNCHECKED_CAST")
    override suspend fun listJobs(): List<DownloadJob> {
        val list = (requireOkResult(rpc("list_jobs")) as? List<Any?>) ?: emptyList()
        return list.mapNotNull { (it as? Map<String, Any?>)?.let(::parseJob) }
    }

    @Suppress("UNCHECKED_CAST")
    override suspend fun addJob(draft: AddJobDraft): DownloadJob {
        val langs = draft.subLangs
            .split(',')
            .map { it.trim() }
            .filter { it.isNotEmpty() }
            .joinToString(",") { escapeJson(it) }
        val mediaIdJson = draft.mediaId?.let(::escapeJson) ?: "null"
        val isImageJob = draft.resolvedMedia?.let { it.images.isNotEmpty() && it.videos.isEmpty() } == true
        val effectiveQuality = if (isImageJob) "images" else draft.effectiveQualitySpec
        val categoryPart = if (isImageJob) ""","category":"images"""" else ""
        val params = """{"url":${escapeJson(draft.url)},"title":${escapeJson(draft.title)},"media_id":$mediaIdJson,"quality":${escapeJson(effectiveQuality)}$categoryPart,"ranking_profile":${escapeJson(draft.rankingProfile.wireName)},"output_mode":${escapeJson(draft.outputMode.wireName)},"sub_langs":[$langs],"dual_subs":${draft.dualSubs},"embed_subs":${draft.embedSubs},"embed_chapters":${draft.embedChapters},"sub_bom":${draft.subBom}}"""
        val map = requireOkResult(rpc("add_job", params)) as Map<String, Any?>
        return parseJob(map)
    }

    override suspend fun pauseJob(jobId: String) {
        rpc("pause_job", """{"job_id":${escapeJson(jobId)}}""")
    }

    override suspend fun resumeJob(jobId: String) {
        rpc("resume_job", """{"job_id":${escapeJson(jobId)}}""")
    }

    override suspend fun cancelJob(jobId: String) {
        rpc("cancel_job", """{"job_id":${escapeJson(jobId)}}""")
    }

    override suspend fun removeJob(jobId: String) {
        rpc("remove_job", """{"job_id":${escapeJson(jobId)}}""")
    }

    override suspend fun getSettings(): AppSettings = AppSettings()

    override suspend fun updateSettings(settings: AppSettings) {
        val speedBps = settings.speedLimitKbps * 1024L
        val params = """{"settings":{"language":${escapeJson(settings.language.code)},"ranking_profile":${escapeJson(settings.rankingProfile.wireName)},"speed_limit_bps":$speedBps,"proxy_url":${escapeJson(settings.proxyUrl)},"post_action":${escapeJson(settings.postAction.wireName)}}}"""
        rpc("update_settings", params)
    }

    @Suppress("UNCHECKED_CAST")
    override suspend fun getEngineInfo(): UpdateStatus =
        parseUpdateStatus(requireOkResult(rpc("get_engine_info")) as Map<String, Any?>)

    @Suppress("UNCHECKED_CAST")
    override suspend fun checkUpdates(): UpdateStatus =
        parseUpdateStatus(requireOkResult(rpc("check_updates")) as Map<String, Any?>)

    @Suppress("UNCHECKED_CAST")
    override suspend fun runUpdates(prefs: UpdatePreferences, install: Boolean, proxyUrl: String): UpdateStatus {
        val params = """{"check_app":${prefs.checkApp},"app_prerelease":${prefs.appPrerelease},"check_engine":${prefs.checkEngine},"engine_prerelease":${prefs.enginePrerelease},"check_packs":${prefs.checkPacks},"use_proxy":${prefs.useProxy},"proxy_url":${escapeJson(proxyUrl)},"install":$install}"""
        return parseUpdateStatus(requireOkResult(rpc("run_updates", params)) as Map<String, Any?>)
    }

    override suspend fun updateEngine(): UpdateReceipt =
        parseReceipt(requireOkResult(rpc("update_engine")))
            ?: UpdateReceipt(status = "failed", message = "Empty receipt from daemon")

    @Suppress("UNCHECKED_CAST")
    override suspend fun setBrowserCookies(browser: String): MediaComponentInfo? {
        val map = requireOkResult(rpc("set_browser_cookies", """{"browser":${escapeJson(browser)}}""")) as? Map<String, Any?>
        val need = map?.get("needs_install") as? Map<String, Any?> ?: return null
        return MediaComponentInfo(
            id = need["id"]?.toString().orEmpty(),
            label = need["label"]?.toString().orEmpty(),
            installed = (need["installed"] as? Boolean) ?: false,
            reason = need["reason"]?.toString().orEmpty(),
            packageName = need["package_name"]?.toString().orEmpty(),
            installCommand = need["install_command"]?.toString().orEmpty(),
            canInstall = (need["can_install"] as? Boolean) ?: false,
        )
    }

    @Suppress("UNCHECKED_CAST")
    override suspend fun checkMediaEnv(): MediaEnvStatus {
        val map = requireOkResult(rpc("check_media_env")) as Map<String, Any?>
        val comps = (map["components"] as? List<Any?>).orEmpty().mapNotNull { raw ->
            val m = raw as? Map<String, Any?> ?: return@mapNotNull null
            MediaComponentInfo(
                id = m["id"]?.toString().orEmpty(),
                label = m["label"]?.toString().orEmpty(),
                installed = (m["installed"] as? Boolean) ?: false,
                reason = m["reason"]?.toString().orEmpty(),
                packageName = m["package_name"]?.toString().orEmpty(),
                installCommand = m["install_command"]?.toString().orEmpty(),
                canInstall = (m["can_install"] as? Boolean) ?: false,
            )
        }
        return MediaEnvStatus(
            packageManager = (map["package_manager"] as? String) ?: "unknown",
            defaultPlayer = (map["default_player"] as? String).orEmpty(),
            av1Supported = (map["av1_supported"] as? Boolean) ?: true,
            mpvInstalled = (map["mpv_installed"] as? Boolean) ?: false,
            ffmpegInstalled = (map["ffmpeg_installed"] as? Boolean) ?: true,
            components = comps,
        )
    }

    override suspend fun installMediaComponent(id: String, confirmed: Boolean): UpdateReceipt {
        val raw = requireOkResult(rpc("install_media_component", """{"id":${escapeJson(id)},"confirmed":$confirmed}"""))
        return parseReceipt(raw) ?: UpdateReceipt(status = "failed", message = "Empty receipt from daemon")
    }

    companion object {
        const val DEFAULT_TCP_HOST = "127.0.0.1"
        const val DEFAULT_TCP_PORT = 47890
        private const val TCP_CONNECT_TIMEOUT_MS = 3000
        private const val TCP_READ_TIMEOUT_MS = 15000

        fun isWindows(): Boolean =
            System.getProperty("os.name").orEmpty().lowercase().contains("win")

        fun forCurrentOs(): UnixSocketEngine =
            if (isWindows()) {
                UnixSocketEngine(tcpEndpoint = DEFAULT_TCP_HOST to DEFAULT_TCP_PORT)
            } else {
                UnixSocketEngine()
            }

        fun defaultSocketPath(): Path {
            val runtime = System.getenv("XDG_RUNTIME_DIR")
            if (!runtime.isNullOrBlank()) return Path.of(runtime, "ytdl.sock")
            val home = System.getProperty("user.home")
            return Path.of(home, ".local", "state", "ytdl", "ytdl.sock")
        }
    }
}

private class MiniJson(private val src: String) {
    private var idx = 0

    private fun skipWs() {
        while (idx < src.length && src[idx].isWhitespace()) idx++
    }

    private fun parseValue(): Any? {
        skipWs()
        if (idx >= src.length) error("Unexpected EOF in JSON")
        return when (src[idx]) {
            '{' -> parseObject()
            '[' -> parseArray()
            '"' -> parseString()
            't' -> { idx += 4; true }
            'f' -> { idx += 5; false }
            'n' -> { idx += 4; null }
            else -> parseNumber()
        }
    }

    private fun parseObject(): Map<String, Any?> {
        idx++ // '{'
        val map = LinkedHashMap<String, Any?>()
        skipWs()
        if (idx < src.length && src[idx] == '}') { idx++; return map }
        while (idx < src.length) {
            skipWs()
            val key = parseString()
            skipWs()
            if (idx < src.length && src[idx] == ':') idx++
            map[key] = parseValue()
            skipWs()
            when (src.getOrNull(idx)) {
                ',' -> idx++
                '}' -> { idx++; return map }
                else -> error("Expected ',' or '}' at $idx")
            }
        }
        return map
    }

    private fun parseArray(): List<Any?> {
        idx++ // '['
        val list = mutableListOf<Any?>()
        skipWs()
        if (idx < src.length && src[idx] == ']') { idx++; return list }
        while (idx < src.length) {
            list.add(parseValue())
            skipWs()
            when (src.getOrNull(idx)) {
                ',' -> idx++
                ']' -> { idx++; return list }
                else -> error("Expected ',' or ']' at $idx")
            }
        }
        return list
    }

    private fun parseString(): String {
        idx++ // '"'
        val sb = StringBuilder()
        while (idx < src.length) {
            val ch = src[idx++]
            if (ch == '"') return sb.toString()
            if (ch == '\\' && idx < src.length) {
                when (val esc = src[idx++]) {
                    '"', '\\', '/' -> sb.append(esc)
                    'b' -> sb.append('\b')
                    'f' -> sb.append('\u000C')
                    'n' -> sb.append('\n')
                    'r' -> sb.append('\r')
                    't' -> sb.append('\t')
                    'u' -> {
                        val hex = src.substring(idx, idx + 4)
                        idx += 4
                        sb.append(hex.toInt(16).toChar())
                    }
                    else -> sb.append(esc)
                }
            } else {
                sb.append(ch)
            }
        }
        error("Unterminated string")
    }

    private fun parseNumber(): Number {
        val start = idx
        if (src[idx] == '-') idx++
        while (idx < src.length && (src[idx].isDigit() || src[idx] in ".eE+-")) idx++
        val token = src.substring(start, idx)
        return if (token.contains('.') || token.contains('e') || token.contains('E')) {
            token.toDouble()
        } else {
            token.toLong()
        }
    }

    companion object {
        fun parse(raw: String): Any? = MiniJson(raw).parseValue()
    }
}
