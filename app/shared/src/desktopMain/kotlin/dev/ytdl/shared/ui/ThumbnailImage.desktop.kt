package dev.ytdl.shared.ui

import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.toComposeImageBitmap
import org.jetbrains.skia.Image
import java.net.URI

internal actual fun decodeThumbnailBitmap(url: String): ImageBitmap? {
    val conn = URI(url).toURL().openConnection().apply {
        connectTimeout = 4000
        readTimeout = 6000
        setRequestProperty("User-Agent", "Fetchly/0.4")
    }
    val bytes = conn.getInputStream().use { it.readBytes() }
    if (bytes.isEmpty()) return null
    return Image.makeFromEncoded(bytes).toComposeImageBitmap()
}
