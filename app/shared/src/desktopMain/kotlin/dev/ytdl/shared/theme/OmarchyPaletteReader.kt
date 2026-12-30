package dev.ytdl.shared.theme

import androidx.compose.ui.graphics.Color
import java.nio.file.Files
import java.nio.file.Path

/**
 * Reads Omarchy's active theme palette and desktop language on Linux,
 * falling back cleanly to the default dark palette on macOS or non-Omarchy desktops.
 */
object OmarchyPaletteReader {
    private val colorLineRegex = Regex("""^\s*([a-zA-Z0-9_]+)\s*=\s*"?#([0-9a-fA-F]{6})"?""")

    fun readPalette(): DownloaderPalette {
        val home = System.getProperty("user.home") ?: return DownloaderPalette()
        val path = Path.of(home, ".local", "state", "omarchy", "current", "theme", "colors.toml")
        if (!Files.exists(path)) return DownloaderPalette()
        val map = mutableMapOf<String, Color>()
        runCatching {
            Files.readAllLines(path).forEach { line ->
                val clean = line.substringBefore('#').trim().let {
                    if (line.contains("#") && !line.trimStart().startsWith("#")) line else it
                }
                val match = colorLineRegex.find(clean) ?: return@forEach
                val rgb = match.groupValues[2].toLong(16)
                map[match.groupValues[1].lowercase()] = Color(0xFF000000L or rgb)
            }
        }
        val bg = map["background"] ?: return DownloaderPalette()
        val lum = 0.299f * bg.red + 0.587f * bg.green + 0.114f * bg.blue
        return DownloaderPalette(
            isLight = lum > 0.5f,
            background = bg,
            surface = map["color0"] ?: map["surface"] ?: bg,
            foreground = map["foreground"] ?: Color(0xFFE6E9EF),
            accent = map["accent"] ?: map["color4"] ?: Color(0xFF3B82F6),
        )
    }

    fun readSystemLanguage(): String {
        val home = System.getProperty("user.home") ?: return "en"
        val path = Path.of(home, ".config", "omarchy", "language")
        if (Files.exists(path)) {
            val lang = runCatching { Files.readString(path).trim() }.getOrNull()
            if (!lang.isNullOrBlank()) return lang
        }
        return System.getProperty("user.language") ?: "en"
    }
}
