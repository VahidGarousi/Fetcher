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
import dev.ytdl.shared.theme.OmarchyPaletteReader
import dev.ytdl.shared.ui.DownloaderApp
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch

fun main() = application {
    val scope = rememberCoroutineScope()
    val engine = remember { UnixSocketEngine() }
    val initialSettings = remember { UiPrefs.load() }
    val store = remember {
        DownloaderStore(
            engine = engine,
            scope = scope,
            initialState = DownloaderState(settings = initialSettings),
        )
    }
    val state by store.state.collectAsState()
    val palette = remember { OmarchyPaletteReader.readPalette() }
    val sysLang = remember { OmarchyPaletteReader.readSystemLanguage() }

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
            palette = palette,
            systemLanguageCode = sysLang,
        )
    }
}
