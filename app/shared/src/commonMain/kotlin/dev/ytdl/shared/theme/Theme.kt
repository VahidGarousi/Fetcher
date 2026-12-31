package dev.ytdl.shared.theme

import androidx.compose.material3.LocalTextStyle
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Typography
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.sp
import dev.ytdl.shared.model.ThemeMode
import fetchly.shared.generated.resources.Res
import fetchly.shared.generated.resources.vazirmatn_bold
import fetchly.shared.generated.resources.vazirmatn_medium
import fetchly.shared.generated.resources.vazirmatn_regular
import org.jetbrains.compose.resources.Font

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

@Composable
fun vazirmatnFontFamily(): FontFamily = FontFamily(
    Font(Res.font.vazirmatn_regular, FontWeight.Normal),
    Font(Res.font.vazirmatn_medium, FontWeight.Medium),
    Font(Res.font.vazirmatn_bold, FontWeight.SemiBold),
    Font(Res.font.vazirmatn_bold, FontWeight.Bold),
)

private fun appTypography(fontFamily: FontFamily?): Typography {
    val family = fontFamily ?: FontFamily.Default
    return Typography(
        headlineSmall = TextStyle(
            fontFamily = family,
            fontSize = 22.sp,
            lineHeight = 28.sp,
            fontWeight = FontWeight.Bold,
            letterSpacing = if (fontFamily != null) 0.sp else (-0.4).sp,
        ),
        titleMedium = TextStyle(
            fontFamily = family,
            fontSize = 15.sp,
            lineHeight = 20.sp,
            fontWeight = FontWeight.SemiBold,
            letterSpacing = if (fontFamily != null) 0.sp else (-0.1).sp,
        ),
        bodyMedium = TextStyle(
            fontFamily = family,
            fontSize = 13.5.sp,
            lineHeight = 19.sp,
            fontWeight = FontWeight.Normal,
        ),
        bodySmall = TextStyle(
            fontFamily = family,
            fontSize = 12.sp,
            lineHeight = 16.sp,
            fontWeight = FontWeight.Normal,
        ),
        labelMedium = TextStyle(
            fontFamily = family,
            fontSize = 12.sp,
            lineHeight = 16.sp,
            fontWeight = FontWeight.SemiBold,
            letterSpacing = if (fontFamily != null) 0.sp else 0.1.sp,
        ),
        labelSmall = TextStyle(
            fontFamily = family,
            fontSize = 10.5.sp,
            lineHeight = 14.sp,
            fontWeight = FontWeight.SemiBold,
            letterSpacing = if (fontFamily != null) 0.sp else 0.2.sp,
        ),
    )
}

@Composable
fun DownloaderTheme(
    palette: DownloaderPalette = DownloaderPalette(),
    usePersianFont: Boolean = false,
    content: @Composable () -> Unit,
) {
    val fontFamily = if (usePersianFont) vazirmatnFontFamily() else null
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
    MaterialTheme(colorScheme = scheme, typography = appTypography(fontFamily)) {
        if (fontFamily != null) {
            CompositionLocalProvider(
                LocalTextStyle provides LocalTextStyle.current.copy(fontFamily = fontFamily),
                content = content,
            )
        } else {
            content()
        }
    }
}
