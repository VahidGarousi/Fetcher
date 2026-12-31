package dev.ytdl.desktop

import dev.ytdl.shared.engine.UnixSocketEngine
import dev.ytdl.shared.model.AppLanguage
import dev.ytdl.shared.model.AppSettings
import dev.ytdl.shared.model.PostAction
import dev.ytdl.shared.model.ThemeMode
import java.io.File
import java.util.Properties

/**
 * Lightweight local UI preference store (`~/.config/fetchly/ui.properties` on Unix,
 * `%APPDATA%\Fetchly\ui.properties` on Windows) so theme, mode, language, speed limit,
 * and post-action choices survive restarts.
 */
object UiPrefs {
    private val file: File by lazy {
        if (UnixSocketEngine.isWindows()) {
            val appData = System.getenv("APPDATA")?.takeIf { it.isNotBlank() }
                ?: File(System.getProperty("user.home"), "AppData/Roaming").absolutePath
            File(appData, "Fetchly/ui.properties")
        } else {
            val xdg = System.getenv("XDG_CONFIG_HOME")?.takeIf { it.isNotBlank() }
            val base = xdg ?: File(System.getProperty("user.home"), ".config").absolutePath
            File(base, "fetchly/ui.properties")
        }
    }

    fun load(): AppSettings {
        if (!file.isFile) return AppSettings()
        return runCatching {
            val props = Properties()
            file.inputStream().use { props.load(it) }
            AppSettings(
                language = AppLanguage.entries.firstOrNull { it.code == props.getProperty("language") } ?: AppLanguage.SYSTEM,
                usePersianDigits = props.getProperty("usePersianDigits")?.toBoolean() ?: false,
                themeMode = ThemeMode.entries.firstOrNull { it.wireName == props.getProperty("themeMode") } ?: ThemeMode.DARK,
                speedLimitKbps = props.getProperty("speedLimitKbps")?.toIntOrNull()?.coerceAtLeast(0) ?: 0,
                postAction = PostAction.entries.firstOrNull { it.wireName == props.getProperty("postAction") } ?: PostAction.NOTIFY,
                proxyUrl = props.getProperty("proxyUrl").orEmpty(),
                showTrayIcon = props.getProperty("showTrayIcon")?.toBoolean() ?: true,
            )
        }.getOrDefault(AppSettings())
    }

    fun save(settings: AppSettings) {
        runCatching {
            file.parentFile?.mkdirs()
            val props = Properties().apply {
                setProperty("language", settings.language.code)
                setProperty("usePersianDigits", settings.usePersianDigits.toString())
                setProperty("themeMode", settings.themeMode.wireName)
                setProperty("speedLimitKbps", settings.speedLimitKbps.toString())
                setProperty("postAction", settings.postAction.wireName)
                setProperty("proxyUrl", settings.proxyUrl)
                setProperty("showTrayIcon", settings.showTrayIcon.toString())
            }
            file.outputStream().use { props.store(it, "Fetchly UI preferences") }
        }
    }
}
