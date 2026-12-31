package dev.ytdl.shared.ui

actual object PlatformActions {
    actual fun playFile(path: String): Boolean = false
    actual fun openFolder(path: String): Boolean = false
    actual fun openDownloadsFolder(): Boolean = false
    actual fun openUrl(url: String): Boolean = false
    actual fun readClipboardText(): String? = null
}
