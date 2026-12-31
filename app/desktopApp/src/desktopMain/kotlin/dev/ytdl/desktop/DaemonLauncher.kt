package dev.ytdl.desktop

import dev.ytdl.shared.engine.DownloaderEngine
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.withContext
import java.io.File
import java.util.concurrent.atomic.AtomicBoolean

/**
 * Ensures the local `ytdl daemon` backend is running and reachable over its Unix socket.
 */
object DaemonLauncher {
    private val starting = AtomicBoolean(false)

    suspend fun ensureRunning(engine: DownloaderEngine): Boolean = withContext(Dispatchers.IO) {
        if (pingSafe(engine)) return@withContext true
        if (starting.compareAndSet(false, true)) {
            try {
                spawnDaemon()
            } finally {
                starting.set(false)
            }
        }
        repeat(25) {
            delay(200)
            if (pingSafe(engine)) return@withContext true
        }
        false
    }

    private suspend fun pingSafe(engine: DownloaderEngine): Boolean =
        runCatching { engine.ping() }.getOrDefault(false)

    private fun spawnDaemon(): Boolean {
        val candidates = buildCandidates()
        for (command in candidates) {
            val started = runCatching {
                val proc = ProcessBuilder(command)
                    .redirectInput(ProcessBuilder.Redirect.PIPE)
                    .redirectOutput(ProcessBuilder.Redirect.DISCARD)
                    .redirectError(ProcessBuilder.Redirect.DISCARD)
                    .start()
                proc.outputStream.close()
                true
            }.getOrDefault(false)
            if (started) return true
        }
        return false
    }

    private fun buildCandidates(): List<List<String>> {
        val candidates = mutableListOf<List<String>>()
        val home = System.getProperty("user.home").orEmpty()
        val localBin = File(home, ".local/bin/ytdl")
        if (localBin.isFile && localBin.canExecute()) {
            candidates += listOf(localBin.absolutePath, "daemon")
        }
        candidates += listOf("ytdl", "daemon")
        if (File("pyproject.toml").isFile) {
            candidates += listOf("uv", "run", "ytdl", "daemon")
        }
        return candidates
    }
}
