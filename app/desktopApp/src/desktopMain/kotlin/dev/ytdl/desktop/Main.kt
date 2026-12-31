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
import dev.ytdl.shared.model.AppUpdateProgress
import dev.ytdl.shared.model.ThemeMode
import dev.ytdl.shared.ui.DownloaderApp
import dev.ytdl.shared.ui.IssueReporter
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import java.io.File
import java.io.RandomAccessFile
import java.nio.channels.FileLock

private var singleInstanceLock: FileLock? = null
private var singleInstanceFile: RandomAccessFile? = null

private fun stateBaseDir(): File {
    if (UnixSocketEngine.isWindows()) {
        val localAppData = System.getenv("LOCALAPPDATA")?.takeIf { it.isNotBlank() }
            ?: File(System.getProperty("user.home"), "AppData/Local").absolutePath
        return File(localAppData, "Fetchly")
    }
    val xdg = System.getenv("XDG_STATE_HOME")?.takeIf { it.isNotBlank() }
        ?: File(System.getProperty("user.home"), ".local/state").absolutePath
    return File(xdg, "fetchly")
}

private fun acquireSingleInstanceLock(): Boolean = runCatching {
    val lockFile = File(stateBaseDir().apply { mkdirs() }, "app.lock")
    val raf = RandomAccessFile(lockFile, "rw")
    val lock = raf.channel.tryLock()
    if (lock == null) {
        raf.close()
        false
    } else {
        singleInstanceFile = raf
        singleInstanceLock = lock
        Runtime.getRuntime().addShutdownHook(Thread {
            runCatching { singleInstanceLock?.release() }
            runCatching { singleInstanceFile?.close() }
        })
        true
    }
}.getOrDefault(true)

private fun focusExistingWindow() {
    if (UnixSocketEngine.isWindows()) return
    runCatching {
        val hasHyprctl = ProcessBuilder("which", "hyprctl")
            .redirectOutput(ProcessBuilder.Redirect.DISCARD)
            .redirectError(ProcessBuilder.Redirect.DISCARD)
            .start()
            .waitFor() == 0
        if (hasHyprctl) {
            val ok = ProcessBuilder(
                "hyprctl", "dispatch", "hl.dsp.focus({ window = \"class:dev-ytdl-desktop-MainKt\" })",
            )
                .redirectOutput(ProcessBuilder.Redirect.DISCARD)
                .redirectError(ProcessBuilder.Redirect.DISCARD)
                .start()
                .waitFor() == 0
            if (!ok) {
                ProcessBuilder("hyprctl", "dispatch", "focuswindow", "class:dev-ytdl-desktop-MainKt")
                    .redirectOutput(ProcessBuilder.Redirect.DISCARD)
                    .redirectError(ProcessBuilder.Redirect.DISCARD)
                    .start()
                    .waitFor()
            }
        }
    }
}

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
    // Single-instance guard: focus the existing window instead of opening duplicate apps.
    if (!acquireSingleInstanceLock()) {
        focusExistingWindow()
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

    // Recover cleanly if a previous self-update was interrupted by shutdown or crash.
    val recoveryNotice = AppSelfUpdater.recoverOnStartup()

    application {
        val scope = rememberCoroutineScope()
        val engine = remember { UnixSocketEngine.forCurrentOs() }
        val initialSettings = remember { UiPrefs.load() }
        val updateJobRef = remember { arrayOfNulls<Job>(1) }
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
                    errorMessage = recoveryNotice,
                ),
            )
        }
        val state by store.state.collectAsState()
        val sysLang = remember { java.util.Locale.getDefault().language.ifBlank { "en" } }
        val localAppVersion = remember { AppSelfUpdater.installedVersion() }

        // Never trust an older running daemon's app_version over this desktop binary's own version.
        LaunchedEffect(state.updateStatus.appVersion, state.updateStatus.appLatest, state.updateStatus.appUpdateAvailable) {
            val status = state.updateStatus
            val actualUpdateAvailable = AppSelfUpdater.isNewerVersion(status.appLatest, localAppVersion)
            if (status.appVersion != localAppVersion || status.appUpdateAvailable != actualUpdateAvailable) {
                store.dispatch(
                    DownloaderIntent.UpdatesLoaded(
                        status.copy(
                            appVersion = localAppVersion,
                            appUpdateAvailable = actualUpdateAvailable,
                            appStatusText = if (!actualUpdateAvailable && status.appLatest != null) {
                                "Fetchly v$localAppVersion already up to date."
                            } else {
                                status.appStatusText
                            },
                        )
                    )
                )
            }
        }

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
                    when {
                        intent == DownloaderIntent.Refresh && !state.daemonConnected -> {
                            scope.launch {
                                DaemonLauncher.ensureRunning(engine)
                                store.dispatch(DownloaderIntent.Refresh)
                            }
                        }
                        intent == DownloaderIntent.StartAppUpdate -> {
                            if (updateJobRef[0]?.isActive != true) {
                                val prefs = state.updatePrefs
                                val proxy = if (prefs.useProxy) state.settings.proxyUrl else null
                                updateJobRef[0] = scope.launch {
                                    AppSelfUpdater.downloadAndInstall(
                                        includePrerelease = prefs.appPrerelease,
                                        proxyUrl = proxy,
                                        onProgress = { progress ->
                                            store.dispatch(DownloaderIntent.AppUpdateProgressUpdated(progress))
                                        },
                                    )
                                }
                            }
                        }
                        intent == DownloaderIntent.CancelAppUpdate -> {
                            AppSelfUpdater.cancel()
                            updateJobRef[0]?.cancel()
                            updateJobRef[0] = null
                            store.dispatch(intent)
                        }
                        intent == DownloaderIntent.RestartApp -> {
                            if (AppSelfUpdater.launchPendingRestart()) {
                                // Ensure non-daemon JVM threads cannot leave a zombie process behind
                                // after Compose closes the window (which also delays the relaunch).
                                Thread({
                                    runCatching { Thread.sleep(1500) }
                                    kotlin.system.exitProcess(0)
                                }, "fetchly-exit-watchdog").apply {
                                    isDaemon = true
                                    start()
                                }
                                exitApplication()
                            } else {
                                store.dispatch(
                                    DownloaderIntent.AppUpdateProgressUpdated(
                                        AppUpdateProgress(
                                            isActive = false,
                                            phase = "failed",
                                            error = "Could not restart automatically — please reopen Fetchly.",
                                            message = "Could not restart automatically — please reopen Fetchly.",
                                        )
                                    )
                                )
                            }
                        }
                        else -> store.dispatch(intent)
                    }
                },
                systemLanguageCode = sysLang,
            )
        }
    }
}
