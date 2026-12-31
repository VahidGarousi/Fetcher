package dev.ytdl.android

import android.graphics.Color
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.SystemBarStyle
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import dev.ytdl.shared.model.AppUpdateProgress
import dev.ytdl.shared.model.ThemeMode
import dev.ytdl.shared.mvi.DownloaderIntent
import dev.ytdl.shared.mvi.DownloaderState
import dev.ytdl.shared.mvi.DownloaderStore
import dev.ytdl.shared.ui.DownloaderApp
import dev.ytdl.shared.ui.PlatformActions
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import java.util.Locale

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge(
            statusBarStyle = SystemBarStyle.dark(Color.TRANSPARENT),
            navigationBarStyle = SystemBarStyle.dark(Color.TRANSPARENT),
        )
        PlatformActions.init(this)
        val prefs = getSharedPreferences("fetchly_prefs", MODE_PRIVATE)
        val prevCrash = prefs.getString("last_crash", null)?.also {
            prefs.edit().remove("last_crash").apply()
        }
        val prevHandler = Thread.getDefaultUncaughtExceptionHandler()
        Thread.setDefaultUncaughtExceptionHandler { thread, throwable ->
            runCatching {
                val clean = dev.ytdl.shared.ui.IssueReporter.redact(
                    "${throwable::class.simpleName}: ${throwable.message}\n${throwable.stackTraceToString().take(1000)}"
                )
                prefs.edit().putString("last_crash", clean).commit()
            }
            prevHandler?.uncaughtException(thread, throwable)
        }
        val savedEndpoint = prefs.getString("daemon_endpoint", "10.0.2.2:47890") ?: "10.0.2.2:47890"
        setContent {
            val scope = rememberCoroutineScope()
            val updateJobRef = remember { arrayOfNulls<Job>(1) }
            // Standalone on-device engine (embedded Python + yt-dlp + FFmpeg — no PC required).
            val engine = remember { LocalAndroidEngine(applicationContext) }
            val store = remember {
                DownloaderStore(
                    engine = engine,
                    scope = scope,
                    initialState = DownloaderState(
                        settings = dev.ytdl.shared.model.AppSettings(daemonEndpoint = savedEndpoint),
                        pendingCrashBanner = prevCrash,
                    ),
                )
            }
            val state by store.state.collectAsState()

            LaunchedEffect(Unit) {
                store.dispatch(DownloaderIntent.Refresh)
            }

            // Keep Android status & navigation bar icon contrast matched to Dark / Light theme.
            LaunchedEffect(state.settings.themeMode) {
                val style = if (state.settings.themeMode == ThemeMode.LIGHT) {
                    SystemBarStyle.light(Color.TRANSPARENT, Color.TRANSPARENT)
                } else {
                    SystemBarStyle.dark(Color.TRANSPARENT)
                }
                enableEdgeToEdge(statusBarStyle = style, navigationBarStyle = style)
            }

            LaunchedEffect(state.settings.daemonEndpoint) {
                prefs.edit().putString("daemon_endpoint", state.settings.daemonEndpoint).apply()
            }

            LaunchedEffect(state.activeCount) {
                while (state.activeCount > 0) {
                    delay(1500)
                    store.dispatch(DownloaderIntent.Refresh)
                }
            }

            DownloaderApp(
                state = state,
                onIntent = { intent ->
                    when (intent) {
                        DownloaderIntent.StartAppUpdate -> {
                            if (updateJobRef[0]?.isActive != true) {
                                val prefs = state.updatePrefs
                                val proxy = if (prefs.useProxy) state.settings.proxyUrl else null
                                updateJobRef[0] = scope.launch {
                                    AndroidAppUpdater.downloadAndPrepareInstall(
                                        context = applicationContext,
                                        includePrerelease = prefs.appPrerelease,
                                        proxyUrl = proxy,
                                        onProgress = { progress ->
                                            store.dispatch(DownloaderIntent.AppUpdateProgressUpdated(progress))
                                        },
                                    )
                                }
                            }
                        }
                        DownloaderIntent.CancelAppUpdate -> {
                            AndroidAppUpdater.cancel()
                            updateJobRef[0]?.cancel()
                            updateJobRef[0] = null
                            store.dispatch(intent)
                        }
                        DownloaderIntent.RestartApp -> {
                            if (!AndroidAppUpdater.launchPendingInstall(this@MainActivity)) {
                                store.dispatch(
                                    DownloaderIntent.AppUpdateProgressUpdated(
                                        AppUpdateProgress(
                                            isActive = false,
                                            phase = "failed",
                                            error = "Could not open Android installer.",
                                            message = "Could not open Android installer.",
                                        )
                                    )
                                )
                            }
                        }
                        else -> store.dispatch(intent)
                    }
                },
                systemLanguageCode = Locale.getDefault().language,
            )
        }
    }

    private fun parseEndpoint(raw: String): Pair<String, Int> {
        val cleaned = raw.trim().ifBlank { "10.0.2.2:47890" }
        val host = cleaned.substringBefore(':').ifBlank { "10.0.2.2" }
        val port = cleaned.substringAfter(':', "47890").toIntOrNull()?.takeIf { it in 1..65535 } ?: 47890
        return host to port
    }
}
