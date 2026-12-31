package dev.ytdl.shared.ui

import java.awt.Desktop
import java.io.File

actual object PlatformActions {
    actual fun playFile(path: String): Boolean = runCatching {
        val file = File(path)
        if (!file.exists()) return false
        if (openWithOsCommand(file.absolutePath)) return true
        if (Desktop.isDesktopSupported() && Desktop.getDesktop().isSupported(Desktop.Action.OPEN)) {
            Desktop.getDesktop().open(file)
            return true
        }
        false
    }.getOrDefault(false)

    actual fun openFolder(path: String): Boolean = runCatching {
        val file = File(path)
        val dir = if (file.isDirectory) file else file.parentFile ?: return false
        if (!dir.exists()) return false
        if (openWithOsCommand(dir.absolutePath)) return true
        if (Desktop.isDesktopSupported() && Desktop.getDesktop().isSupported(Desktop.Action.OPEN)) {
            Desktop.getDesktop().open(dir)
            return true
        }
        false
    }.getOrDefault(false)

    private fun openWithOsCommand(target: String): Boolean {
        val os = System.getProperty("os.name").orEmpty().lowercase()
        val cmd = when {
            os.contains("mac") -> listOf("open", target)
            os.contains("win") -> listOf("cmd", "/c", "start", "", target)
            else -> listOf("xdg-open", target)
        }
        return runCatching {
            ProcessBuilder(cmd)
                .redirectOutput(ProcessBuilder.Redirect.DISCARD)
                .redirectError(ProcessBuilder.Redirect.DISCARD)
                .start()
            true
        }.getOrDefault(false)
    }
}
