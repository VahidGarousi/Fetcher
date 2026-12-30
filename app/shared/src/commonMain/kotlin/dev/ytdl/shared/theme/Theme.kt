package dev.ytdl.shared.theme

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color

data class DownloaderPalette(
    val isLight: Boolean = false,
    val background: Color = Color(0xFF111318),
    val surface: Color = Color(0xFF1A1D24),
    val foreground: Color = Color(0xFFE6E9EF),
    val muted: Color = Color(0xFF94A3B8),
    val accent: Color = Color(0xFF3B82F6),
    val onAccent: Color = Color(0xFFFFFFFF),
    val border: Color = Color(0xFF2B303C),
    val success: Color = Color(0xFF22C55E),
    val warning: Color = Color(0xFFF59E0B),
    val danger: Color = Color(0xFFEF4444),
    val cornerRadiusDp: Int = 8,
)

@Composable
fun DownloaderTheme(
    palette: DownloaderPalette = DownloaderPalette(),
    content: @Composable () -> Unit,
) {
    val scheme = if (palette.isLight) {
        lightColorScheme(
            primary = palette.accent,
            onPrimary = palette.onAccent,
            background = palette.background,
            onBackground = palette.foreground,
            surface = palette.surface,
            onSurface = palette.foreground,
            outline = palette.border,
            error = palette.danger,
        )
    } else {
        darkColorScheme(
            primary = palette.accent,
            onPrimary = palette.onAccent,
            background = palette.background,
            onBackground = palette.foreground,
            surface = palette.surface,
            onSurface = palette.foreground,
            outline = palette.border,
            error = palette.danger,
        )
    }
    MaterialTheme(colorScheme = scheme, content = content)
}
