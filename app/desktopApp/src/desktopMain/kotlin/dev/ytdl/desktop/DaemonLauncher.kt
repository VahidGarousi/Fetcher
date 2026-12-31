package dev.ytdl.desktop

import dev.ytdl.shared.engine.DownloaderEngine
import dev.ytdl.shared.engine.UnixSocketEngine
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.withContext
import java.io.File
import java.util.concurrent.atomic.AtomicBoolean

/**
 * Ensures the local `ytdl daemon` backend is running and reachable over its Unix socket
 * (Linux/macOS) or loopback TCP endpoint (Windows).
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
        val isWindows = UnixSocketEngine.isWindows()
        val daemonArgs = if (isWindows) {
            listOf("daemon", "--tcp", "${UnixSocketEngine.DEFAULT_TCP_HOST}:${UnixSocketEngine.DEFAULT_TCP_PORT}")
        } else {
            listOf("daemon")
        }
        val candidates = mutableListOf<List<String>>()
        val home = System.getProperty("user.home").orEmpty()
        if (isWindows) {
            val appData = System.getenv("APPDATA").orEmpty()
            val localBins = buildList {
                if (home.isNotBlank()) {
                    add(File(home, ".local\\bin\\ytdl.exe"))
                    add(File(home, ".local\\bin\\fetchly.exe"))
                }
                if (appData.isNotBlank()) {
                    add(File(appData, "uv\\tools\\ytdl\\Scripts\\ytdl.exe"))
                    add(File(appData, "uv\\tools\\ytdl\\Scripts\\fetchly.exe"))
                }
            }
            for (bin in localBins) {
                if (bin.isFile) candidates += listOf(bin.absolutePath) + daemonArgs
            }
            candidates += listOf("ytdl") + daemonArgs
            candidates += listOf("fetchly") + daemonArgs
        } else {
            val localBin = File(home, ".local/bin/ytdl")
            if (localBin.isFile && localBin.canExecute()) {
                candidates += listOf(localBin.absolutePath) + daemonArgs
            }
            candidates += listOf("ytdl") + daemonArgs
        }
        if (File("pyproject.toml").isFile) {
            candidates += listOf("uv", "run", "ytdl") + daemonArgs
        }
        return candidates
    }
}
