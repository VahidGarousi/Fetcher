package dev.ytdl.android

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import dev.ytdl.shared.mvi.DownloaderIntent
import dev.ytdl.shared.mvi.DownloaderStore
import dev.ytdl.shared.ui.DownloaderApp
import kotlinx.coroutines.delay
import java.util.Locale

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            val scope = rememberCoroutineScope()
            val engine = remember { TcpDaemonEngine() }
            val store = remember { DownloaderStore(engine = engine, scope = scope) }
            val state by store.state.collectAsState()

            LaunchedEffect(Unit) {
                store.dispatch(DownloaderIntent.Refresh)
            }

            LaunchedEffect(state.activeCount) {
                while (state.activeCount > 0) {
                    delay(1500)
                    store.dispatch(DownloaderIntent.Refresh)
                }
            }

            DownloaderApp(
                state = state,
                onIntent = store::dispatch,
                systemLanguageCode = Locale.getDefault().language,
            )
        }
    }
}
