package dev.ytdl.android

import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.Build
import android.provider.Settings
import androidx.core.content.FileProvider
import dev.ytdl.shared.model.AppUpdateProgress
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.withContext
import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.io.FileOutputStream
import java.net.HttpURLConnection
import java.net.InetSocketAddress
import java.net.Proxy
import java.net.URI
import java.security.MessageDigest
import java.util.concurrent.atomic.AtomicBoolean

/**
 * In-app APK self-updater for Fetchly Android.
 *
 * Mirrors the desktop updater flow:
 * - Queries GitHub Releases API (`VahidGarousi/Fetchly`).
 * - Streams the `.apk` into a resumable `.part` file with live progress & speed.
 * - Verifies byte size and SHA-256 digest before touching anything.
 * - Hands the verified APK to Android's system package installer via `FileProvider`.
 */
object AndroidAppUpdater {
    const val GITHUB_REPO = "VahidGarousi/Fetchly"
    private const val USER_AGENT = "Fetchly-Android-Updater"

    private val cancelled = AtomicBoolean(false)

    @Volatile
    private var pendingApkFile: File? = null

    data class ReleaseCheck(
        val latestVersion: String?,
        val releaseUrl: String,
        val downloadUrl: String?,
        val assetName: String?,
        val size: Long?,
        val sha256: String?,
        val releaseNotes: String,
    )

    private fun buildProxy(proxyUrl: String?): Proxy? {
        val cleaned = proxyUrl?.trim().orEmpty()
        if (cleaned.isEmpty()) return null
        return runCatching {
            val uri = URI(if (cleaned.contains("://")) cleaned else "http://$cleaned")
            val host = uri.host
            val port = if (uri.port > 0) uri.port else 80
            if (host.isNullOrBlank()) null else Proxy(Proxy.Type.HTTP, InetSocketAddress(host, port))
        }.getOrNull()
    }

    private fun openFollowingRedirects(
        startUrl: String,
        proxy: Proxy?,
        headers: Map<String, String>,
        connectTimeoutMs: Int = 15_000,
        readTimeoutMs: Int = 60_000,
        maxRedirects: Int = 8,
    ): HttpURLConnection {
        var current = startUrl
        repeat(maxRedirects + 1) {
            val url = URI(current).toURL()
            val conn = (if (proxy != null) url.openConnection(proxy) else url.openConnection()) as HttpURLConnection
            conn.instanceFollowRedirects = false
            conn.connectTimeout = connectTimeoutMs
            conn.readTimeout = readTimeoutMs
            conn.requestMethod = "GET"
            headers.forEach { (k, v) -> conn.setRequestProperty(k, v) }
            val code = conn.responseCode
            if (code in setOf(301, 302, 303, 307, 308)) {
                val loc = conn.getHeaderField("Location")
                conn.disconnect()
                if (loc.isNullOrBlank()) error("Redirect (HTTP $code) missing Location header")
                current = URI(current).resolve(loc).toString()
            } else {
                return conn
            }
        }
        error("Too many redirects fetching $startUrl")
    }

    fun isNewerVersion(latest: String?, current: String): Boolean {
        if (latest.isNullOrBlank()) return false
        val a = Regex("""\d+""").findAll(latest.substringBefore('-')).map { it.value.toIntOrNull() ?: 0 }.toList()
        val b = Regex("""\d+""").findAll(current.substringBefore('-')).map { it.value.toIntOrNull() ?: 0 }.toList()
        if (a.isEmpty() || b.isEmpty()) return false
        val maxLen = maxOf(a.size, b.size)
        for (i in 0 until maxLen) {
            val av = a.getOrElse(i) { 0 }
            val bv = b.getOrElse(i) { 0 }
            if (av != bv) return av > bv
        }
        return false
    }

    fun checkLatestRelease(
        includePrerelease: Boolean = false,
        proxyUrl: String? = null,
    ): ReleaseCheck {
        val url = if (includePrerelease) {
            "https://api.github.com/repos/$GITHUB_REPO/releases?per_page=10"
        } else {
            "https://api.github.com/repos/$GITHUB_REPO/releases/latest"
        }
        val conn = openFollowingRedirects(
            startUrl = url,
            proxy = buildProxy(proxyUrl),
            headers = mapOf(
                "Accept" to "application/vnd.github+json",
                "User-Agent" to USER_AGENT,
            ),
            readTimeoutMs = 20_000,
        )
        val body = try {
            val code = conn.responseCode
            if (code !in 200..299) error("GitHub API returned HTTP $code")
            conn.inputStream.bufferedReader(Charsets.UTF_8).use { it.readText() }
        } finally {
            conn.disconnect()
        }
        val rel = if (includePrerelease) {
            val arr = JSONArray(body)
            if (arr.length() == 0) error("No releases found")
            arr.getJSONObject(0)
        } else {
            JSONObject(body)
        }
        val tag = rel.optString("tag_name").trim()
        val latest = tag.removePrefix("v").removePrefix("V").takeIf { it.isNotBlank() }
        val htmlUrl = rel.optString("html_url", "https://github.com/$GITHUB_REPO/releases")
        val notes = rel.optString("body").take(600)
        val assets = rel.optJSONArray("assets") ?: JSONArray()
        var dlUrl: String? = null
        var assetName: String? = null
        var size: Long? = null
        var sha: String? = null
        for (i in 0 until assets.length()) {
            val a = assets.optJSONObject(i) ?: continue
            val name = a.optString("name")
            if (name.lowercase().endsWith(".apk")) {
                assetName = name
                dlUrl = a.optString("browser_download_url").takeIf { it.isNotBlank() }
                size = if (a.isNull("size")) null else a.optLong("size")
                val rawDigest = a.optString("digest").trim()
                sha = rawDigest.removePrefix("sha256:").takeIf { it.length == 64 }
                break
            }
        }
        return ReleaseCheck(
            latestVersion = latest,
            releaseUrl = htmlUrl,
            downloadUrl = dlUrl,
            assetName = assetName,
            size = size,
            sha256 = sha,
            releaseNotes = notes,
        )
    }

    fun cancel() {
        cancelled.set(true)
    }

    suspend fun downloadAndPrepareInstall(
        context: Context,
        includePrerelease: Boolean,
        proxyUrl: String?,
        onProgress: (AppUpdateProgress) -> Unit,
    ) = withContext(Dispatchers.IO) {
        cancelled.set(false)
        pendingApkFile = null
        val updatesDir = File(context.cacheDir, "updates").apply { mkdirs() }
        try {
            onProgress(
                AppUpdateProgress(
                    isActive = true,
                    phase = "checking",
                    message = "Fetching release metadata from GitHub…",
                )
            )
            val check = checkLatestRelease(includePrerelease = includePrerelease, proxyUrl = proxyUrl)
            val dlUrl = check.downloadUrl ?: error("No Android APK asset found in latest release.")
            val fileName = check.assetName ?: "androidApp-release.apk"
            val version = check.latestVersion ?: "latest"
            val partFile = File(updatesDir, "$fileName.part")
            val apkFile = File(updatesDir, fileName)

            val proxy = buildProxy(proxyUrl)
            var existing = if (partFile.isFile) partFile.length() else 0L
            if (check.size != null && existing > check.size) {
                partFile.delete()
                existing = 0L
            }
            if (check.size == null || existing != check.size) {
                val headers = buildMap {
                    put("User-Agent", USER_AGENT)
                    if (existing > 0L) put("Range", "bytes=$existing-")
                }
                val conn = openFollowingRedirects(
                    startUrl = dlUrl,
                    proxy = proxy,
                    headers = headers,
                    readTimeoutMs = 120_000,
                )
                try {
                    val code = conn.responseCode
                    if (code != 416) {
                        if (code !in setOf(200, 206)) error("Download failed with HTTP $code")
                        val append = code == 206 && existing > 0L
                        if (!append) existing = 0L
                        val contentLen = conn.contentLengthLong
                        val total = check.size ?: if (contentLen > 0L) existing + contentLen else null
                        var downloaded = existing
                        val startNs = System.nanoTime()
                        var lastEmitNs = 0L
                        val buf = ByteArray(64 * 1024)
                        conn.inputStream.use { input ->
                            FileOutputStream(partFile, append).use { out ->
                                while (true) {
                                    currentCoroutineContext().ensureActive()
                                    if (cancelled.get()) throw CancellationException("Cancelled")
                                    val n = input.read(buf)
                                    if (n <= 0) break
                                    out.write(buf, 0, n)
                                    downloaded += n
                                    val nowNs = System.nanoTime()
                                    if (nowNs - lastEmitNs >= 150_000_000L || (total != null && downloaded >= total)) {
                                        lastEmitNs = nowNs
                                        val elapsed = ((nowNs - startNs) / 1_000_000_000.0).coerceAtLeast(0.05)
                                        val speed = (downloaded - existing) / elapsed
                                        val pct = if (total != null && total > 0L) {
                                            ((downloaded * 100.0) / total).toInt().coerceIn(0, 100)
                                        } else null
                                        onProgress(
                                            AppUpdateProgress(
                                                isActive = true,
                                                phase = "downloading",
                                                targetVersion = version,
                                                downloadedBytes = downloaded,
                                                totalBytes = total,
                                                speedBps = speed,
                                                message = if (pct != null) "Downloading Fetchly v$version… $pct%" else "Downloading Fetchly v$version…",
                                            )
                                        )
                                    }
                                }
                                out.flush()
                            }
                        }
                    }
                } finally {
                    conn.disconnect()
                }
            }

            onProgress(
                AppUpdateProgress(
                    isActive = true,
                    phase = "verifying",
                    targetVersion = version,
                    downloadedBytes = partFile.length(),
                    totalBytes = check.size ?: partFile.length(),
                    message = "Verifying APK integrity (SHA-256)…",
                )
            )
            val actualSize = partFile.length()
            if (actualSize < 1_000_000L) {
                partFile.delete()
                error("Downloaded APK is unexpectedly small — aborted.")
            }
            if (check.size != null && check.size > 0L && actualSize != check.size) {
                partFile.delete()
                error("APK size mismatch ($actualSize vs ${check.size}) — aborted.")
            }
            if (!check.sha256.isNullOrBlank()) {
                val actualSha = sha256(partFile)
                if (!actualSha.equals(check.sha256, ignoreCase = true)) {
                    partFile.delete()
                    error("SHA-256 mismatch — APK aborted for safety.")
                }
            }
            if (apkFile.exists()) apkFile.delete()
            if (!partFile.renameTo(apkFile)) {
                partFile.copyTo(apkFile, overwrite = true)
                partFile.delete()
            }
            pendingApkFile = apkFile

            onProgress(
                AppUpdateProgress(
                    isActive = false,
                    phase = "ready_restart",
                    targetVersion = version,
                    downloadedBytes = apkFile.length(),
                    totalBytes = apkFile.length(),
                    restartRequired = true,
                    downloadedFilePath = apkFile.absolutePath,
                    message = "Fetchly v$version verified! Tap Restart now to install.",
                )
            )
        } catch (ce: CancellationException) {
            onProgress(
                AppUpdateProgress(
                    isActive = false,
                    phase = "idle",
                    message = "Update cancelled — current app untouched.",
                )
            )
            throw ce
        } catch (e: Exception) {
            onProgress(
                AppUpdateProgress(
                    isActive = false,
                    phase = "failed",
                    error = e.message ?: "Android update failed",
                    message = e.message ?: "Android update failed",
                )
            )
        }
    }

    fun launchPendingInstall(context: Context): Boolean {
        val apk = pendingApkFile?.takeIf { it.isFile } ?: return false
        return runCatching {
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O &&
                !context.packageManager.canRequestPackageInstalls()
            ) {
                val permIntent = Intent(
                    Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES,
                    Uri.parse("package:${context.packageName}"),
                ).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
                context.startActivity(permIntent)
                return@runCatching true
            }
            val uri = FileProvider.getUriForFile(context, "${context.packageName}.fileprovider", apk)
            val installIntent = Intent(Intent.ACTION_VIEW).apply {
                setDataAndType(uri, "application/vnd.android.package-archive")
                addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION or Intent.FLAG_ACTIVITY_NEW_TASK)
            }
            context.startActivity(installIntent)
            true
        }.getOrDefault(false)
    }

    private fun sha256(file: File): String {
        val md = MessageDigest.getInstance("SHA-256")
        file.inputStream().use { input ->
            val buf = ByteArray(64 * 1024)
            while (true) {
                val n = input.read(buf)
                if (n <= 0) break
                md.update(buf, 0, n)
            }
        }
        return md.digest().joinToString("") { "%02x".format(it) }
    }
}
