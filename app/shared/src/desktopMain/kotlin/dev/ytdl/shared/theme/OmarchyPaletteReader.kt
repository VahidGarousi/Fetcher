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
        val isLight = lum > 0.5f
        val fg = map["foreground"] ?: if (isLight) Color(0xFF0F172A) else Color(0xFFF1F5F9)
        val accent = map["accent"] ?: map["color4"] ?: Color(0xFF6366F1)
        val surface = if (isLight) {
            Color(
                red = (bg.red * 0.96f).coerceIn(0f, 1f),
                green = (bg.green * 0.96f).coerceIn(0f, 1f),
                blue = (bg.blue * 0.96f).coerceIn(0f, 1f),
                alpha = 1f,
            )
        } else {
            Color(
                red = (bg.red + 0.045f).coerceIn(0f, 1f),
                green = (bg.green + 0.045f).coerceIn(0f, 1f),
                blue = (bg.blue + 0.055f).coerceIn(0f, 1f),
                alpha = 1f,
            )
        }
        val elevated = if (isLight) {
            Color(
                red = (bg.red * 0.92f).coerceIn(0f, 1f),
                green = (bg.green * 0.92f).coerceIn(0f, 1f),
                blue = (bg.blue * 0.92f).coerceIn(0f, 1f),
                alpha = 1f,
            )
        } else {
            Color(
                red = (bg.red + 0.085f).coerceIn(0f, 1f),
                green = (bg.green + 0.085f).coerceIn(0f, 1f),
                blue = (bg.blue + 0.105f).coerceIn(0f, 1f),
                alpha = 1f,
            )
        }
        val border = if (isLight) fg.copy(alpha = 0.14f) else fg.copy(alpha = 0.12f)
        val muted = fg.copy(alpha = 0.62f)
        return DownloaderPalette(
            isLight = isLight,
            background = bg,
            surface = surface,
            surfaceElevated = elevated,
            foreground = fg,
            muted = muted,
            accent = accent,
            accentSoft = accent.copy(alpha = 0.16f),
            border = border,
            cornerRadiusDp = 10,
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
