package dev.ytdl.shared.ui

import android.graphics.BitmapFactory
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.asImageBitmap
import java.net.URI

internal actual fun decodeThumbnailBitmap(url: String): ImageBitmap? {
    val conn = URI(url).toURL().openConnection().apply {
        connectTimeout = 4000
        readTimeout = 6000
        setRequestProperty("User-Agent", "Fetchly/0.3")
    }
    val bytes = conn.getInputStream().use { it.readBytes() }
    if (bytes.isEmpty()) return null
    return BitmapFactory.decodeByteArray(bytes, 0, bytes.size)?.asImageBitmap()
}
