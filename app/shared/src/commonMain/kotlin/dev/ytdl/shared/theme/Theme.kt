package dev.ytdl.shared.theme

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Typography
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.sp
import dev.ytdl.shared.model.ThemeMode
import dev.ytdl.shared.model.ThemePreset

data class DownloaderPalette(
    val isLight: Boolean = false,
    val background: Color = Color(0xFF0C0F16),
    val surface: Color = Color(0xFF141923),
    val surfaceElevated: Color = Color(0xFF1C2331),
    val foreground: Color = Color(0xFFF1F5F9),
    val muted: Color = Color(0xFF94A3B8),
    val dim: Color = Color(0xFF64748B),
    val accent: Color = Color(0xFF6366F1),
    val accentSoft: Color = Color(0x286366F1),
    val onAccent: Color = Color(0xFFFFFFFF),
    val border: Color = Color(0xFF262F42),
    val success: Color = Color(0xFF10B981),
    val successSoft: Color = Color(0xFF102B24),
    val warning: Color = Color(0xFFF59E0B),
    val warningSoft: Color = Color(0xFF2E2311),
    val danger: Color = Color(0xFFEF4444),
    val dangerSoft: Color = Color(0xFF2D171A),
    val playlist: Color = Color(0xFFA855F7),
    val playlistSoft: Color = Color(0xFF271A38),
    val track: Color = Color(0xFF252E40),
    val cornerRadiusDp: Int = 12,
    val dialogRadiusDp: Int = 18,
    val progressHeightDp: Int = 6,
) {
    val elevated: Color get() = surfaceElevated
}

/** Crisp slate & indigo Fetchly palette. */
fun fetchlyPalette(mode: ThemeMode): DownloaderPalette = if (mode == ThemeMode.LIGHT) {
    DownloaderPalette(
        isLight = true,
        background = Color(0xFFF4F6FA),
        surface = Color(0xFFFFFFFF),
        surfaceElevated = Color(0xFFF1F5F9),
        foreground = Color(0xFF0F172A),
        muted = Color(0xFF475569),
        dim = Color(0xFF64748B),
        accent = Color(0xFF4F46E5),
        accentSoft = Color(0xFFEEF2FF),
        onAccent = Color(0xFFFFFFFF),
        border = Color(0xFFE2E8F0),
        success = Color(0xFF059669),
        successSoft = Color(0xFFECFDF5),
        warning = Color(0xFFD97706),
        warningSoft = Color(0xFFFFFBEB),
        danger = Color(0xFFDC2626),
        dangerSoft = Color(0xFFFEF2F2),
        playlist = Color(0xFF9333EA),
        playlistSoft = Color(0xFFFAF5FF),
        track = Color(0xFFE2E8F0),
        cornerRadiusDp = 12,
        dialogRadiusDp = 18,
        progressHeightDp = 6,
    )
} else {
    DownloaderPalette()
}

/** Warm paper & terracotta palette imported 1:1 from DocBox v1.0 tokens.json. */
fun docBoxPalette(mode: ThemeMode): DownloaderPalette = if (mode == ThemeMode.LIGHT) {
    DownloaderPalette(
        isLight = true,
        background = Color(0xFFF5EAD8),
        surface = Color(0xFFFBF6EE),
        surfaceElevated = Color(0xFFEBDDC5),
        foreground = Color(0xFF201E1D),
        muted = Color(0xFF5E564A),
        dim = Color(0xFF6A6155),
        accent = Color(0xFF8C491A),
        accentSoft = Color(0xFFFFDCC4),
        onAccent = Color(0xFFFFF8F1),
        border = Color(0xFFD4C6AE),
        success = Color(0xFF56633F),
        successSoft = Color(0xFFDBE7C4),
        warning = Color(0xFF7A570B),
        warningSoft = Color(0xFFF6E2B0),
        danger = Color(0xFFA33627),
        dangerSoft = Color(0xFFFFDAD3),
        playlist = Color(0xFF4A5D84),
        playlistSoft = Color(0xFFDBE3F5),
        track = Color(0xFFDAC8A9),
        cornerRadiusDp = 18,
        dialogRadiusDp = 26,
        progressHeightDp = 8,
    )
} else {
    DownloaderPalette(
        isLight = false,
        background = Color(0xFF191714),
        surface = Color(0xFF28241F),
        surfaceElevated = Color(0xFF312C27),
        foreground = Color(0xFFF2EADF),
        muted = Color(0xFFC2B8A8),
        dim = Color(0xFF9E9485),
        accent = Color(0xFFF6A06B),
        accentSoft = Color(0xFF5C2F12),
        onAccent = Color(0xFF3B1F0C),
        border = Color(0xFF433C35),
        success = Color(0xFFB4C597),
        successSoft = Color(0xFF3A4529),
        warning = Color(0xFFE8BB5A),
        warningSoft = Color(0xFF4A3810),
        danger = Color(0xFFFF8F7A),
        dangerSoft = Color(0xFF5C1F15),
        playlist = Color(0xFFA9B8D8),
        playlistSoft = Color(0xFF2F3A52),
        track = Color(0xFF3B352F),
        cornerRadiusDp = 18,
        dialogRadiusDp = 26,
        progressHeightDp = 8,
    )
}

fun resolvePalette(
    preset: ThemePreset,
    mode: ThemeMode,
    omarchyPalette: DownloaderPalette? = null,
): DownloaderPalette = when (preset) {
    ThemePreset.FETCHLY -> fetchlyPalette(mode)
    ThemePreset.DOCBOX -> docBoxPalette(mode)
    ThemePreset.OMARCHY -> omarchyPalette ?: fetchlyPalette(mode)
}

private val AppTypography = Typography(
    headlineSmall = TextStyle(
        fontSize = 22.sp,
        lineHeight = 28.sp,
        fontWeight = FontWeight.Bold,
        letterSpacing = (-0.4).sp,
    ),
    titleMedium = TextStyle(
        fontSize = 15.sp,
        lineHeight = 20.sp,
        fontWeight = FontWeight.SemiBold,
        letterSpacing = (-0.1).sp,
    ),
    bodyMedium = TextStyle(
        fontSize = 13.5.sp,
        lineHeight = 19.sp,
        fontWeight = FontWeight.Normal,
    ),
    bodySmall = TextStyle(
        fontSize = 12.sp,
        lineHeight = 16.sp,
        fontWeight = FontWeight.Normal,
    ),
    labelMedium = TextStyle(
        fontSize = 12.sp,
        lineHeight = 16.sp,
        fontWeight = FontWeight.SemiBold,
        letterSpacing = 0.1.sp,
    ),
    labelSmall = TextStyle(
        fontSize = 10.5.sp,
        lineHeight = 14.sp,
        fontWeight = FontWeight.SemiBold,
        letterSpacing = 0.2.sp,
    ),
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
            surfaceVariant = palette.elevated,
            onSurfaceVariant = palette.muted,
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
            surfaceVariant = palette.elevated,
            onSurfaceVariant = palette.muted,
            outline = palette.border,
            error = palette.danger,
        )
    }
    MaterialTheme(colorScheme = scheme, typography = AppTypography, content = content)
}
