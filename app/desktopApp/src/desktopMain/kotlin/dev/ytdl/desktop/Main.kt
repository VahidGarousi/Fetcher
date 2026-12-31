package dev.ytdl.desktop

import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.painter.BitmapPainter
import androidx.compose.ui.graphics.painter.Painter
import androidx.compose.ui.graphics.toComposeImageBitmap
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.unit.dp
import androidx.compose.ui.window.Tray
import androidx.compose.ui.window.Window
import androidx.compose.ui.window.application
import androidx.compose.ui.window.rememberWindowState
import dev.ytdl.shared.engine.UnixSocketEngine
import dev.ytdl.shared.i18n.stringsFor
import dev.ytdl.shared.model.AppUpdateProgress
import dev.ytdl.shared.mvi.DownloaderIntent
import dev.ytdl.shared.mvi.DownloaderState
import dev.ytdl.shared.mvi.DownloaderStore
import dev.ytdl.shared.ui.DownloaderApp
import dev.ytdl.shared.ui.IssueReporter
import dev.ytdl.shared.ui.PlatformActions
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import java.awt.SystemTray
import java.io.File
import java.io.RandomAccessFile
import java.nio.channels.FileLock
import javax.imageio.ImageIO
import kotlin.system.exitProcess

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

private fun showSignalFile(): File = File(stateBaseDir(), "show.signal")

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

private fun signalExistingInstanceToShow() {
    runCatching {
        val sig = showSignalFile()
        sig.parentFile?.mkdirs()
        sig.writeText(System.currentTimeMillis().toString())
    }
}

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

private fun loadTrayPainter(): Painter {
    for (res in listOf("fetchly-tray.png", "fetchly.png")) {
        val bundled = runCatching {
            val stream = LinuxTrayBridge::class.java.classLoader?.getResourceAsStream(res)
                ?: Thread.currentThread().contextClassLoader?.getResourceAsStream(res)
                ?: return@runCatching null
            stream.use { ImageIO.read(it) }?.toComposeImageBitmap()?.let(::BitmapPainter)
        }.getOrNull()
        if (bundled != null) return bundled
    }
    return object : Painter() {
        override val intrinsicSize: Size = Size(64f, 64f)
        override fun DrawScope.onDraw() {
            drawRoundRect(
                color = Color(0xFF6C63FF),
                cornerRadius = CornerRadius(size.width * 0.24f, size.height * 0.24f),
            )
            val cx = size.width * 0.5f
            val stroke = size.width * 0.1f
            drawLine(
                color = Color.White,
                start = Offset(cx, size.height * 0.22f),
                end = Offset(cx, size.height * 0.64f),
                strokeWidth = stroke,
                cap = StrokeCap.Round,
            )
            drawLine(
                color = Color.White,
                start = Offset(size.width * 0.30f, size.height * 0.50f),
                end = Offset(cx, size.height * 0.68f),
                strokeWidth = stroke,
                cap = StrokeCap.Round,
            )
            drawLine(
                color = Color.White,
                start = Offset(size.width * 0.70f, size.height * 0.50f),
                end = Offset(cx, size.height * 0.68f),
                strokeWidth = stroke,
                cap = StrokeCap.Round,
            )
            drawLine(
                color = Color.White,
                start = Offset(size.width * 0.26f, size.height * 0.80f),
                end = Offset(size.width * 0.74f, size.height * 0.80f),
                strokeWidth = stroke,
                cap = StrokeCap.Round,
            )
        }
    }
}

private fun quitCleanly(exitApplication: () -> Unit) {
    LinuxTrayBridge.stop()
    Thread({
        runCatching { Thread.sleep(1500) }
        exitProcess(0)
    }, "fetchly-exit-watchdog").apply {
        isDaemon = true
        start()
    }
    exitApplication()
}

fun main(args: Array<String>) {
    // Safety guard: never open a GUI window if accidentally invoked with daemon CLI args.
    if (args.any { it == "daemon" || it == "--tcp" }) {
        System.err.println("Fetchly GUI cannot be started as a daemon. Install the Python CLI (`ytdl`) instead.")
        return
    }
    // Single-instance guard: wake/focus the existing window instead of opening duplicates.
    if (!acquireSingleInstanceLock()) {
        signalExistingInstanceToShow()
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
    val awtTraySupported = runCatching { SystemTray.isSupported() }.getOrDefault(false)
    val linuxTraySupported = if (awtTraySupported) false else LinuxTrayBridge.isSupported()
    val traySupported = awtTraySupported || linuxTraySupported

    application {
        val scope = rememberCoroutineScope()
        val engine = remember { UnixSocketEngine.forCurrentOs() }
        val initialSettings = remember { UiPrefs.load() }
        val updateJobRef = remember { arrayOfNulls<Job>(1) }
        val trayPainter = remember { loadTrayPainter() }
        val windowState = rememberWindowState(width = 1080.dp, height = 720.dp)
        var isWindowVisible by remember { mutableStateOf(true) }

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
        val strings = remember(state.settings.language, sysLang) { stringsFor(state.settings.language, sysLang) }
        val localAppVersion = remember { AppSelfUpdater.installedVersion() }
        val showTray = traySupported && state.settings.showTrayIcon
        val useAwtTray = awtTraySupported && state.settings.showTrayIcon
        val useLinuxTray = !awtTraySupported && linuxTraySupported && state.settings.showTrayIcon

        fun showWindow() {
            windowState.isMinimized = false
            isWindowVisible = true
            focusExistingWindow()
        }

        // Manage Linux StatusNotifierItem tray helper lifecycle (Omarchy/Hyprland/KDE/GNOME).
        DisposableEffect(useLinuxTray, strings.trayOpenApp, strings.trayOpenDownloads, strings.trayQuit) {
            if (useLinuxTray) {
                LinuxTrayBridge.start(
                    stateDir = stateBaseDir(),
                    openLabel = strings.trayOpenApp,
                    downloadsLabel = strings.trayOpenDownloads,
                    quitLabel = strings.trayQuit,
                    onOpen = { javax.swing.SwingUtilities.invokeLater { showWindow() } },
                    onOpenDownloads = { PlatformActions.openDownloadsFolder() },
                    onQuit = { javax.swing.SwingUtilities.invokeLater { quitCleanly(::exitApplication) } },
                )
            } else {
                LinuxTrayBridge.stop()
            }
            onDispose {
                LinuxTrayBridge.stop()
            }
        }

        LaunchedEffect(useLinuxTray, state.activeCount, state.doneCount) {
            if (useLinuxTray) {
                LinuxTrayBridge.updateStatus(state.activeCount, state.doneCount)
            }
        }

        // Watch wake signal file so re-launching Fetchly while hidden in tray restores the window.
        LaunchedEffect(Unit) {
            val sig = showSignalFile()
            while (true) {
                delay(400)
                if (sig.isFile) {
                    runCatching { sig.delete() }
                    showWindow()
                }
            }
        }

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

        if (useAwtTray) {
            val active = state.activeCount
            val done = state.doneCount
            val tooltip = if (active > 0) "Fetchly — $active downloading" else "Fetchly"
            Tray(
                icon = trayPainter,
                tooltip = tooltip,
                onAction = { showWindow() },
                menu = {
                    Item(strings.trayOpenApp, onClick = { showWindow() })
                    Item(
                        text = "$active downloading · $done done",
                        onClick = {
                            store.dispatch(DownloaderIntent.Refresh)
                            showWindow()
                        },
                    )
                    Item(strings.trayOpenDownloads, onClick = { PlatformActions.openDownloadsFolder() })
                    Separator()
                    Item(strings.trayQuit, onClick = { quitCleanly(::exitApplication) })
                },
            )
        }

        Window(
            visible = isWindowVisible,
            icon = trayPainter,
            onCloseRequest = {
                if (showTray) {
                    isWindowVisible = false
                } else {
                    quitCleanly(::exitApplication)
                }
            },
            title = "Fetchly",
            state = windowState,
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
                                quitCleanly(::exitApplication)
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
                showTraySettings = traySupported,
            )
        }
    }
}
