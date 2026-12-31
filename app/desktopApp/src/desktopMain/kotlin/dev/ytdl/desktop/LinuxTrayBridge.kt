package dev.ytdl.desktop

import dev.ytdl.shared.engine.UnixSocketEngine
import java.io.BufferedWriter
import java.io.File
import java.io.OutputStreamWriter
import java.util.concurrent.atomic.AtomicBoolean

/**
 * Bridges Fetchly Desktop to Linux's StatusNotifierItem tray via `fetchly_tray.py`
 * (`gi` + `AyatanaAppIndicator3`), so the tray icon works natively on Wayland
 * compositors like Omarchy/Hyprland (quickshell), KDE, Waybar, and GNOME.
 */
object LinuxTrayBridge {
    private val supportedCache: Boolean by lazy {
        if (UnixSocketEngine.isWindows()) return@lazy false
        val isMac = System.getProperty("os.name").orEmpty().lowercase().contains("mac")
        if (isMac) return@lazy false
        val py = systemPython() ?: return@lazy false
        runCatching {
            val probe = ProcessBuilder(
                py, "-c",
                "import gi\ngi.require_version('Gtk','3.0')\n" +
                    "try:\n gi.require_version('AyatanaAppIndicator3','0.1')\n" +
                    "except ValueError:\n gi.require_version('AppIndicator3','0.1')",
            )
                .redirectOutput(ProcessBuilder.Redirect.DISCARD)
                .redirectError(ProcessBuilder.Redirect.DISCARD)
                .start()
            probe.waitFor() == 0
        }.getOrDefault(false)
    }

    private var process: Process? = null
    private var writer: BufferedWriter? = null
    private val running = AtomicBoolean(false)

    fun isSupported(): Boolean = supportedCache

    private fun systemPython(): String? {
        for (candidate in listOf("/usr/bin/python3", "python3")) {
            val f = File(candidate)
            if (candidate.startsWith("/") && !f.canExecute()) continue
            val ok = runCatching {
                ProcessBuilder(candidate, "--version")
                    .redirectOutput(ProcessBuilder.Redirect.DISCARD)
                    .redirectError(ProcessBuilder.Redirect.DISCARD)
                    .start()
                    .waitFor() == 0
            }.getOrDefault(false)
            if (ok) return candidate
        }
        return null
    }

    private fun extractResource(name: String, destDir: File): File? = runCatching {
        val stream = LinuxTrayBridge::class.java.classLoader?.getResourceAsStream(name)
            ?: Thread.currentThread().contextClassLoader?.getResourceAsStream(name)
            ?: return@runCatching null
        destDir.mkdirs()
        val out = File(destDir, name)
        stream.use { input -> out.outputStream().use { input.copyTo(it) } }
        out
    }.getOrNull()

    @Synchronized
    fun start(
        stateDir: File,
        openLabel: String,
        downloadsLabel: String,
        quitLabel: String,
        onOpen: () -> Unit,
        onOpenDownloads: () -> Unit,
        onQuit: () -> Unit,
    ): Boolean {
        if (running.get() && process?.isAlive == true) return true
        val py = systemPython() ?: return false
        val script = extractResource("fetchly_tray.py", stateDir) ?: return false
        val icon = extractResource("fetchly-tray.png", stateDir)
        script.setExecutable(true)
        return runCatching {
            val proc = ProcessBuilder(
                py,
                script.absolutePath,
                icon?.absolutePath.orEmpty(),
                openLabel,
                downloadsLabel,
                quitLabel,
            )
                .redirectError(ProcessBuilder.Redirect.DISCARD)
                .start()
            process = proc
            writer = BufferedWriter(OutputStreamWriter(proc.outputStream, Charsets.UTF_8))
            running.set(true)
            Thread({
                try {
                    proc.inputStream.bufferedReader(Charsets.UTF_8).useLines { lines ->
                        for (line in lines) {
                            when (line.trim()) {
                                "open" -> onOpen()
                                "downloads" -> onOpenDownloads()
                                "quit" -> onQuit()
                            }
                        }
                    }
                } catch (_: Exception) {
                } finally {
                    running.set(false)
                }
            }, "fetchly-tray-reader").apply {
                isDaemon = true
                start()
            }
            true
        }.getOrDefault(false)
    }

    @Synchronized
    fun updateStatus(active: Int, done: Int) {
        val w = writer ?: return
        if (!running.get()) return
        runCatching {
            w.write("status $active $done\n")
            w.flush()
        }
    }

    @Synchronized
    fun stop() {
        running.set(false)
        val w = writer
        writer = null
        runCatching {
            w?.write("quit\n")
            w?.flush()
            w?.close()
        }
        val p = process
        process = null
        runCatching {
            p?.destroy()
        }
    }
}
