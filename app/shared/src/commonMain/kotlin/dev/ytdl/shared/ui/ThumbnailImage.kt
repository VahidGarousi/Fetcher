package dev.ytdl.shared.ui

import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

internal expect fun decodeThumbnailBitmap(url: String): ImageBitmap?

private object ThumbnailCache {
    private const val MAX_ENTRIES = 64
    private val map = LinkedHashMap<String, ImageBitmap>()

    fun get(url: String): ImageBitmap? = map[url]

    fun put(url: String, bitmap: ImageBitmap) {
        map[url] = bitmap
        if (map.size > MAX_ENTRIES) {
            val eldest = map.keys.firstOrNull()
            if (eldest != null) map.remove(eldest)
        }
    }
}

@Composable
fun ThumbnailImage(
    url: String?,
    fallbackGlyph: String,
    accentColor: Color,
    bgColor: Color,
    modifier: Modifier = Modifier,
) {
    var bitmap by remember(url) { mutableStateOf(url?.let { ThumbnailCache.get(it) }) }

    LaunchedEffect(url) {
        if (url.isNullOrBlank() || bitmap != null) return@LaunchedEffect
        val loaded = withContext(Dispatchers.IO) {
            runCatching { decodeThumbnailBitmap(url) }.getOrNull()
        }
        if (loaded != null) {
            ThumbnailCache.put(url, loaded)
            bitmap = loaded
        }
    }

    Box(
        modifier = modifier.background(bgColor),
        contentAlignment = Alignment.Center,
    ) {
        val img = bitmap
        if (img != null) {
            Image(
                bitmap = img,
                contentDescription = null,
                contentScale = ContentScale.Crop,
                modifier = Modifier.fillMaxSize(),
            )
        } else {
            Text(
                text = fallbackGlyph,
                color = accentColor,
                fontSize = 18.sp,
            )
        }
    }
}
