package dev.ytdl.shared.engine

import dev.ytdl.shared.model.AddJobDraft
import dev.ytdl.shared.model.AppSettings
import dev.ytdl.shared.model.DownloadCategory
import dev.ytdl.shared.model.DownloadJob
import dev.ytdl.shared.model.JobStatus
import dev.ytdl.shared.model.OutputMode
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

    private suspend fun rpc(method: String, paramsJson: String = "{}"): String =
        withContext(Dispatchers.IO) {
            val address = UnixDomainSocketAddress.of(socketPath)
            SocketChannel.open(StandardProtocolFamily.UNIX).use { channel ->
                channel.connect(address)
                val line = """{"id":1,"method":${escapeJson(method)},"params":$paramsJson}""" + "\n"
                val outBuf = ByteBuffer.wrap(line.toByteArray(StandardCharsets.UTF_8))
                while (outBuf.hasRemaining()) channel.write(outBuf)

                val sb = StringBuilder()
                val inBuf = ByteBuffer.allocate(8192)
                while (true) {
                    inBuf.clear()
                    val read = channel.read(inBuf)
                    if (read <= 0) break
                    inBuf.flip()
                    val chunk = StandardCharsets.UTF_8.decode(inBuf).toString()
                    sb.append(chunk)
                    if (chunk.contains('\n')) break
                }
                sb.toString().lineSequence().firstOrNull().orEmpty()
            }
        }

    private fun extractString(obj: String, key: String): String? {
        val pattern = Regex(""""$key"\s*:\s*"((?:\\.|[^"\\])*)"""")
        return pattern.find(obj)?.groupValues?.get(1)?.replace("\\\"", "\"")?.replace("\\\\", "\\")
    }

    private fun extractLong(obj: String, key: String): Long? {
        val pattern = Regex(""""$key"\s*:\s*(\d+)""")
        return pattern.find(obj)?.groupValues?.get(1)?.toLongOrNull()
    }

    private fun parseJobs(response: String): List<DownloadJob> {
        val jobRegex = Regex("""\{[^{}]*"job_id"\s*:[^{}]*\}""")
        return jobRegex.findAll(response).mapNotNull { match ->
            val raw = match.value
            val id = extractString(raw, "job_id") ?: return@mapNotNull null
            val url = extractString(raw, "url") ?: return@mapNotNull null
            val title = extractString(raw, "title") ?: url
            val statusStr = extractString(raw, "status")?.uppercase() ?: "QUEUED"
            val status = JobStatus.entries.firstOrNull { it.name == statusStr } ?: JobStatus.QUEUED
            val catStr = extractString(raw, "category")?.lowercase() ?: "video"
            val cat = DownloadCategory.entries.firstOrNull { it.wireName == catStr } ?: DownloadCategory.VIDEO
            val modeStr = extractString(raw, "output_mode")?.lowercase() ?: "merge"
            val mode = OutputMode.entries.firstOrNull { it.wireName == modeStr } ?: OutputMode.MERGE
            DownloadJob(
                id = id,
                url = url,
                title = title,
                category = cat,
                status = status,
                downloadedBytes = extractLong(raw, "downloaded_bytes") ?: 0L,
                totalBytes = extractLong(raw, "total_bytes"),
                backendName = extractString(raw, "backend_name"),
                outputMode = mode,
                error = extractString(raw, "error"),
            )
        }.toList()
    }

    override suspend fun ping(): Boolean =
        runCatching { rpc("ping").contains(""""ok": true""") || rpc("ping").contains(""""ok":true""") }
            .getOrDefault(false)

    override suspend fun listJobs(): List<DownloadJob> = parseJobs(rpc("list_jobs"))

    override suspend fun addJob(draft: AddJobDraft): DownloadJob {
        val langs = draft.subLangs
            .split(',')
            .map { it.trim() }
            .filter { it.isNotEmpty() }
            .joinToString(",") { escapeJson(it) }
        val params = """{"url":${escapeJson(draft.url)},"quality":${escapeJson(draft.quality)},"ranking_profile":${escapeJson(draft.rankingProfile.wireName)},"output_mode":${escapeJson(draft.outputMode.wireName)},"sub_langs":[$langs],"dual_subs":${draft.dualSubs},"embed_subs":${draft.embedSubs},"embed_chapters":${draft.embedChapters},"sub_bom":${draft.subBom}}"""
        val resp = rpc("add_job", params)
        return parseJobs(resp).firstOrNull()
            ?: error("Daemon rejected add_job: $resp")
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
