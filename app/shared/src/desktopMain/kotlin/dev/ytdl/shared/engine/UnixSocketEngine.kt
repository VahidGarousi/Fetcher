package dev.ytdl.shared.engine

import dev.ytdl.shared.model.AddJobDraft
import dev.ytdl.shared.model.AppSettings
import dev.ytdl.shared.model.AudioFormatOption
import dev.ytdl.shared.model.DownloadCategory
import dev.ytdl.shared.model.DownloadJob
import dev.ytdl.shared.model.JobStatus
import dev.ytdl.shared.model.OutputMode
import dev.ytdl.shared.model.PlaylistDetails
import dev.ytdl.shared.model.PlaylistItemDraft
import dev.ytdl.shared.model.RankingProfile
import dev.ytdl.shared.model.ResolvedMedia
import dev.ytdl.shared.model.SubtitleOption
import dev.ytdl.shared.model.VideoFormatOption
import dev.ytdl.shared.model.deriveYouTubeThumbnail
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.net.StandardProtocolFamily
import java.net.UnixDomainSocketAddress
import java.nio.ByteBuffer
import java.nio.channels.SocketChannel
import java.nio.charset.StandardCharsets
import java.nio.file.Path

/**
 * JVM/Desktop NDJSON client talking directly to ytdl-daemon's Unix domain socket.
 */
class UnixSocketEngine(
    private val socketPath: Path = defaultSocketPath(),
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

    private suspend fun rpc(method: String, paramsJson: String = "{}"): Map<String, Any?> =
        withContext(Dispatchers.IO) {
            val address = UnixDomainSocketAddress.of(socketPath)
            val raw = SocketChannel.open(StandardProtocolFamily.UNIX).use { channel ->
                channel.connect(address)
                val line = """{"id":1,"method":${escapeJson(method)},"params":$paramsJson}""" + "\n"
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
            val parsed = MiniJson.parse(raw)
            @Suppress("UNCHECKED_CAST")
            (parsed as? Map<String, Any?>) ?: error("Invalid JSON response from daemon")
        }

    @Suppress("UNCHECKED_CAST")
    private fun requireOkResult(resp: Map<String, Any?>): Any? {
        if (resp["ok"] != true) {
            error((resp["error"] as? String) ?: "Daemon error")
        }
        return resp["result"]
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
        val chapters = (map["chapters"] as? List<Any?>) ?: emptyList()
        return ResolvedMedia(
            videoId = map["video_id"]?.toString().orEmpty(),
            title = map["title"]?.toString() ?: url,
            url = map["url"]?.toString() ?: url,
            uploader = map["uploader"] as? String,
            durationSeconds = (map["duration_seconds"] as? Number)?.toInt(),
            thumbnailUrl = (map["thumbnail_url"] as? String)?.takeIf { it.isNotBlank() } ?: deriveYouTubeThumbnail(url),
            chaptersCount = chapters.size,
            videos = videos,
            audios = audios,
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
        val params = """{"url":${escapeJson(draft.url)},"title":${escapeJson(draft.title)},"media_id":$mediaIdJson,"quality":${escapeJson(draft.effectiveQualitySpec)},"ranking_profile":${escapeJson(draft.rankingProfile.wireName)},"output_mode":${escapeJson(draft.outputMode.wireName)},"sub_langs":[$langs],"dual_subs":${draft.dualSubs},"embed_subs":${draft.embedSubs},"embed_chapters":${draft.embedChapters},"sub_bom":${draft.subBom}}"""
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

    companion object {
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
