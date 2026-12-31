package dev.ytdl.desktop

import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.ui.unit.dp
import androidx.compose.ui.window.Window
import androidx.compose.ui.window.application
import androidx.compose.ui.window.rememberWindowState
import dev.ytdl.shared.engine.UnixSocketEngine
import dev.ytdl.shared.mvi.DownloaderIntent
import dev.ytdl.shared.mvi.DownloaderState
import dev.ytdl.shared.mvi.DownloaderStore
import dev.ytdl.shared.model.ThemeMode
import dev.ytdl.shared.ui.DownloaderApp
import dev.ytdl.shared.ui.IssueReporter
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import java.io.File

private fun crashFile(): File {
    if (UnixSocketEngine.isWindows()) {
        val localAppData = System.getenv("LOCALAPPDATA")?.takeIf { it.isNotBlank() }
            ?: File(System.getProperty("user.home"), "AppData/Local").absolutePath
        return File(localAppData, "Fetchly/last-crash.txt")
    }
    val home = System.getProperty("user.home").orEmpty()
    return File(home, ".local/state/ytdl/last-crash.txt")
}

fun main(args: Array<String>) {
    // Safety guard: never open a GUI window if accidentally invoked with daemon CLI args.
    if (args.any { it == "daemon" || it == "--tcp" }) {
        System.err.println("Fetchly GUI cannot be started as a daemon. Install the Python CLI (`ytdl`) instead.")
        return
    }
    val prevHandler = Thread.getDefaultUncaughtExceptionHandler()
    Thread.setDefaultUncaughtExceptionHandler { thread, throwable ->
        runCatching {
            val file = crashFile()
            file.parentFile?.mkdirs()
            val trace = throwable.stackTraceToString().take(1200)
            file.writeText(IssueReporter.redact("${throwable::class.simpleName}: ${throwable.message}\n$trace"))
        }
        prevHandler?.uncaughtException(thread, throwable)
    }

    application {
        val scope = rememberCoroutineScope()
        val engine = remember { UnixSocketEngine.forCurrentOs() }
        val initialSettings = remember { UiPrefs.load() }
        val previousCrash = remember {
            val f = crashFile()
            if (f.isFile) {
                runCatching { f.readText().also { f.delete() } }.getOrNull()?.takeIf { it.isNotBlank() }
            } else {
                null
            }
        }
        val store = remember {
            DownloaderStore(
                engine = engine,
                scope = scope,
                initialState = DownloaderState(
                    settings = initialSettings,
                    pendingCrashBanner = previousCrash,
                ),
            )
        }
        val state by store.state.collectAsState()
        val sysLang = remember { java.util.Locale.getDefault().language.ifBlank { "en" } }

        LaunchedEffect(Unit) {
            DaemonLauncher.ensureRunning(engine)
            store.dispatch(DownloaderIntent.Refresh)
        }

        LaunchedEffect(state.settings) {
            UiPrefs.save(state.settings)
        }

        LaunchedEffect(state.activeCount) {
            while (state.activeCount > 0) {
                delay(1500)
                store.dispatch(DownloaderIntent.Refresh)
            }
        }

        Window(
            onCloseRequest = ::exitApplication,
            title = "Fetchly",
            state = rememberWindowState(width = 1080.dp, height = 720.dp),
        ) {
            DownloaderApp(
                state = state,
                onIntent = { intent ->
                    if (intent == DownloaderIntent.Refresh && !state.daemonConnected) {
                        scope.launch {
                            DaemonLauncher.ensureRunning(engine)
                            store.dispatch(DownloaderIntent.Refresh)
                        }
                    } else {
                        store.dispatch(intent)
                    }
                },
                systemLanguageCode = sysLang,
            )
        }
    }
}
