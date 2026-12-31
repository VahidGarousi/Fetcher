package dev.ytdl.shared.ui

expect object PlatformActions {
    fun playFile(path: String): Boolean
    fun openFolder(path: String): Boolean
    fun openDownloadsFolder(): Boolean
    fun openUrl(url: String): Boolean
    fun readClipboardText(): String?
}
