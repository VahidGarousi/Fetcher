package dev.ytdl.android

import android.app.Application
import com.yausername.ffmpeg.FFmpeg
import com.yausername.youtubedl_android.YoutubeDL
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.launch

/**
 * Initializes the embedded Python + yt-dlp + FFmpeg runtime once on startup so
 * Fetchly Android runs completely standalone with no PC required.
 */
class FetchlyApp : Application() {
    private val appScope = CoroutineScope(SupervisorJob() + Dispatchers.IO)

    override fun onCreate() {
        super.onCreate()
        appScope.launch {
            runCatching {
                YoutubeDL.getInstance().init(this@FetchlyApp)
                FFmpeg.getInstance().init(this@FetchlyApp)
                initError = null
                ready.complete(true)
            }.onFailure { err ->
                initError = err.message ?: err::class.simpleName ?: "Engine init failed"
                ready.complete(false)
            }
        }
    }

    companion object {
        val ready = CompletableDeferred<Boolean>()

        @Volatile
        var initError: String? = null
    }
}
