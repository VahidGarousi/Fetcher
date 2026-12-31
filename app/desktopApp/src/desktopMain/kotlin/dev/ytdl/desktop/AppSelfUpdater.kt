package dev.ytdl.desktop

import dev.ytdl.shared.engine.UnixSocketEngine
import dev.ytdl.shared.model.AppUpdateProgress
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.withContext
import java.io.File
import java.io.FileOutputStream
import java.io.InputStream
import java.net.HttpURLConnection
import java.net.InetSocketAddress
import java.net.Proxy
import java.net.URI
import java.nio.file.AtomicMoveNotSupportedException
import java.nio.file.Files
import java.nio.file.Path
import java.nio.file.StandardCopyOption
import java.security.MessageDigest
import java.time.Instant
import java.util.Properties
import java.util.concurrent.atomic.AtomicBoolean
import java.util.zip.ZipInputStream
import kotlin.io.path.exists

/**
 * Crash-safe, in-app self-updater for Fetchly Desktop.
 *
 * Guarantees:
 * - Never sends users out to a browser to download updates.
 * - Streams downloads into a resumable `.part` file with live byte/speed progress.
 * - Verifies size and SHA-256 digest before touching any installed file.
 * - Persists an atomic update journal so unexpected shutdown/power loss rolls back
 *   cleanly on the next launch instead of leaving a broken install.
 */
object AppSelfUpdater {
    private const val GITHUB_REPO = "VahidGarousi/Fetchly"
    private const val USER_AGENT = "Fetchly-Updater"

    private val cancelled = AtomicBoolean(false)

    @Volatile
    private var pendingRestartCommand: List<String>? = null

    private sealed class InstallMode {
        data class LinuxPortable(val appDir: File) : InstallMode()
        data object LinuxDeb : InstallMode()
        data class WindowsPortable(val appDir: File) : InstallMode()
        data object WindowsInstaller : InstallMode()
        data object MacDmg : InstallMode()
        data object DevOnly : InstallMode()
    }

    private data class ReleaseAsset(
        val version: String,
        val name: String,
        val url: String,
        val size: Long?,
        val sha256: String?,
    )

    fun stateDir(): File =
        if (UnixSocketEngine.isWindows()) {
            val base = System.getenv("LOCALAPPDATA")?.takeIf { it.isNotBlank() }
                ?: File(System.getProperty("user.home"), "AppData/Local").absolutePath
            File(base, "Fetchly/updater")
        } else {
            val xdg = System.getenv("XDG_STATE_HOME")?.takeIf { it.isNotBlank() }
                ?: File(System.getProperty("user.home"), ".local/state").absolutePath
            File(xdg, "fetchly/updater")
        }

    private fun journalFile(): File = File(stateDir(), "app-update-journal.properties")

    private fun loadJournal(): Properties {
        val props = Properties()
        val f = journalFile()
        if (f.isFile) {
            runCatching { f.inputStream().use { props.load(it) } }
        }
        return props
    }

    private fun saveJournal(values: Map<String, String>) {
        runCatching {
            val dir = stateDir()
            dir.mkdirs()
            val props = Properties()
            values.forEach { (k, v) -> props.setProperty(k, v) }
            props.setProperty("updatedAt", Instant.now().toString())
            val tmp = File(dir, "app-update-journal.properties.tmp")
            tmp.outputStream().use { props.store(it, "Fetchly atomic self-update journal") }
            atomicMove(tmp.toPath(), journalFile().toPath())
        }
    }

    private fun atomicMove(src: Path, dest: Path) {
        try {
            Files.move(src, dest, StandardCopyOption.REPLACE_EXISTING, StandardCopyOption.ATOMIC_MOVE)
        } catch (_: AtomicMoveNotSupportedException) {
            Files.move(src, dest, StandardCopyOption.REPLACE_EXISTING)
        }
    }

    private fun isValidAppDir(dir: File): Boolean {
        if (!dir.isDirectory) return false
        return if (UnixSocketEngine.isWindows()) {
            val exe = File(dir, "Fetchly.exe")
            exe.isFile && exe.length() > 1024L
        } else {
            val bin = File(dir, "bin/Fetchly")
            val lib = File(dir, "lib")
            bin.isFile && bin.length() > 1024L && lib.isDirectory
        }
    }

    /**
     * Runs at app startup to recover automatically if a previous update was
     * interrupted by power loss, crash, or forced termination.
     *
     * Returns an optional human-readable notice banner if recovery occurred.
     */
    fun recoverOnStartup(): String? {
        val journal = loadJournal()
        val state = journal.getProperty("state").orEmpty()
        if (state.isBlank()) return null

        val targetDir = journal.getProperty("targetDir")?.takeIf { it.isNotBlank() }?.let(::File)
        val backupDir = journal.getProperty("backupDir")?.takeIf { it.isNotBlank() }?.let(::File)
        val stagingDir = journal.getProperty("stagingDir")?.takeIf { it.isNotBlank() }?.let(::File)
        val version = journal.getProperty("version").orEmpty()

        // Clean up any leftover staging directory from an interrupted run.
        if (stagingDir != null && stagingDir.exists()) {
            runCatching { stagingDir.deleteRecursively() }
        }

        if (state == "swapping" && targetDir != null) {
            if (!isValidAppDir(targetDir) && backupDir != null && isValidAppDir(backupDir)) {
                return runCatching {
                    if (targetDir.exists()) targetDir.deleteRecursively()
                    atomicMove(backupDir.toPath(), targetDir.toPath())
                    saveJournal(mapOf("state" to "rolled_back", "version" to version))
                    "Previous update to v$version was interrupted and safely rolled back."
                }.getOrNull()
            }
            if (isValidAppDir(targetDir)) {
                saveJournal(mapOf("state" to "completed", "version" to version))
            }
        }

        // Remove backup only after the newly installed app boots cleanly.
        if (state == "completed" && backupDir != null && backupDir.exists() &&
            (targetDir == null || isValidAppDir(targetDir))
        ) {
            runCatching { backupDir.deleteRecursively() }
            saveJournal(mapOf("state" to "idle", "version" to version))
        }
        return null
    }

    fun cancel() {
        cancelled.set(true)
    }

    fun installedVersion(fallback: String = "1.3.4"): String {
        val prop = System.getProperty("jpackage.app-version")?.takeIf { it.isNotBlank() }
            ?: System.getProperty("fetchly.app.version")?.takeIf { it.isNotBlank() }
        if (prop != null) return prop.removePrefix("v").removePrefix("V")
        val journalVer = loadJournal().getProperty("version")?.takeIf { it.isNotBlank() }
        val state = loadJournal().getProperty("state").orEmpty()
        if (journalVer != null && state in setOf("completed", "idle")) return journalVer.removePrefix("v").removePrefix("V")
        return fallback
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

    fun launchPendingRestart(): Boolean {
        val cmd = pendingRestartCommand ?: return false
        val currentPid = ProcessHandle.current().pid()
        val restartLog = runCatching {
            stateDir().apply { mkdirs() }
            File(stateDir(), "restart.log")
        }.getOrNull()

        return runCatching {
            if (UnixSocketEngine.isWindows()) {
                val pb = ProcessBuilder(cmd)
                    .redirectOutput(ProcessBuilder.Redirect.DISCARD)
                    .redirectError(ProcessBuilder.Redirect.DISCARD)
                val nullDev = File("NUL")
                if (nullDev.exists()) pb.redirectInput(ProcessBuilder.Redirect.from(nullDev))
                pb.start()
                return@runCatching true
            }

            // Wait until the old JVM actually exits (max 3s) before exec'ing the updated binary,
            // and log any startup stderr to restart.log for diagnostics.
            val logTarget = restartLog?.absolutePath ?: "/dev/null"
            val waitAndExec =
                "OLD=\"\$1\"; LOG=\"\$2\"; shift 2; i=0; " +
                    "while kill -0 \"\$OLD\" 2>/dev/null && [ \"\$i\" -lt 30 ]; do sleep 0.1; i=\$((i+1)); done; " +
                    "sleep 0.2; exec \"\$@\" >>\"\$LOG\" 2>&1"
            val shellCmd = listOf(
                "/bin/sh", "-c", waitAndExec, "fetchly-restart", currentPid.toString(), logTarget,
            ) + cmd

            // Primary on Linux (Omarchy/uwsm, GNOME, KDE, etc.): launch inside its own transient
            // systemd user unit so systemd does NOT kill the restarted app when the parent
            // gtk-launch/app scope exits (setsid alone stays in the dying parent cgroup).
            val hasSystemdRun = runCatching {
                ProcessBuilder("which", "systemd-run")
                    .redirectOutput(ProcessBuilder.Redirect.DISCARD)
                    .redirectError(ProcessBuilder.Redirect.DISCARD)
                    .start()
                    .waitFor() == 0
            }.getOrDefault(false)

            if (hasSystemdRun) {
                val envKeys = listOf(
                    "DISPLAY", "WAYLAND_DISPLAY", "XDG_RUNTIME_DIR", "DBUS_SESSION_BUS_ADDRESS",
                    "XDG_CURRENT_DESKTOP", "XDG_SESSION_TYPE", "XDG_STATE_HOME", "XDG_CONFIG_HOME",
                    "XDG_DATA_HOME", "XDG_CACHE_HOME", "HOME", "PATH", "LANG", "LC_ALL",
                    "QT_QPA_PLATFORM", "GDK_BACKEND",
                )
                val unitArgs = buildList {
                    add("systemd-run")
                    add("--user")
                    add("--quiet")
                    add("--collect")
                    add("--unit=fetchly-restart-$currentPid-${System.currentTimeMillis()}")
                    for (key in envKeys) {
                        val value = System.getenv(key)
                        if (!value.isNullOrEmpty()) add("--setenv=$key=$value")
                    }
                    add("--")
                    addAll(shellCmd)
                }
                val pb = ProcessBuilder(unitArgs)
                    .redirectInput(ProcessBuilder.Redirect.from(File("/dev/null")))
                if (restartLog != null) {
                    pb.redirectOutput(ProcessBuilder.Redirect.to(restartLog))
                    pb.redirectError(ProcessBuilder.Redirect.to(restartLog))
                } else {
                    pb.redirectOutput(ProcessBuilder.Redirect.DISCARD)
                    pb.redirectError(ProcessBuilder.Redirect.DISCARD)
                }
                val proc = pb.start()
                if (proc.waitFor() == 0) {
                    return@runCatching true
                }
            }

            // Fallback for non-systemd Linux environments.
            val hasSetsid = runCatching {
                ProcessBuilder("which", "setsid")
                    .redirectOutput(ProcessBuilder.Redirect.DISCARD)
                    .redirectError(ProcessBuilder.Redirect.DISCARD)
                    .start()
                    .waitFor() == 0
            }.getOrDefault(false)
            val fallbackCmd = if (hasSetsid) listOf("setsid", "-f") + shellCmd else shellCmd
            val pb = ProcessBuilder(fallbackCmd)
                .redirectInput(ProcessBuilder.Redirect.from(File("/dev/null")))
                .redirectOutput(ProcessBuilder.Redirect.DISCARD)
                .redirectError(ProcessBuilder.Redirect.DISCARD)
            pb.start()
            true
        }.getOrDefault(false)
    }

    private fun detectInstallMode(): InstallMode {
        val isWindows = UnixSocketEngine.isWindows()
        val isMac = System.getProperty("os.name").orEmpty().lowercase().contains("mac")
        val cmd = runCatching { ProcessHandle.current().info().command().orElse(null) }.getOrNull()
        val exeFile = cmd?.let { runCatching { File(it).canonicalFile }.getOrNull() }

        if (isMac) return InstallMode.MacDmg
        if (isWindows) {
            if (exeFile != null && exeFile.name.equals("Fetchly.exe", ignoreCase = true)) {
                val appDir = exeFile.parentFile
                val hasUninstaller = appDir?.listFiles()?.any {
                    it.name.lowercase().startsWith("unins")
                } == true
                val isAppDataInstall = appDir?.absolutePath?.lowercase()?.contains("\\appdata\\local\\fetchly") == true
                if (!hasUninstaller && !isAppDataInstall && appDir != null && Files.isWritable(appDir.toPath())) {
                    return InstallMode.WindowsPortable(appDir)
                }
            }
            return InstallMode.WindowsInstaller
        }

        // Linux: portable bundle (<dir>/bin/Fetchly + <dir>/lib/)
        if (exeFile != null && exeFile.name == "Fetchly" && exeFile.parentFile?.name == "bin") {
            val appDir = exeFile.parentFile?.parentFile
            if (appDir != null && File(appDir, "lib").isDirectory) {
                val parent = appDir.parentFile
                val writable = Files.isWritable(appDir.toPath()) &&
                    parent != null && Files.isWritable(parent.toPath())
                if (writable) return InstallMode.LinuxPortable(appDir)
                return InstallMode.LinuxDeb
            }
        }
        return InstallMode.DevOnly
    }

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

    /**
     * Opens an HTTP(S) connection using `java.base`'s `HttpURLConnection` (always present
     * in Compose Desktop's jlink runtime image) and manually follows cross-host redirects
     * (e.g. GitHub Releases -> objects.githubusercontent.com).
     */
    private fun openConnectionFollowingRedirects(
        startUrl: String,
        proxy: Proxy?,
        headers: Map<String, String>,
        connectTimeoutMs: Int = 15_000,
        readTimeoutMs: Int = 60_000,
        maxRedirects: Int = 8,
    ): HttpURLConnection {
        var currentUrl = startUrl
        repeat(maxRedirects + 1) {
            val url = URI(currentUrl).toURL()
            val conn = (if (proxy != null) url.openConnection(proxy) else url.openConnection()) as HttpURLConnection
            conn.instanceFollowRedirects = false
            conn.connectTimeout = connectTimeoutMs
            conn.readTimeout = readTimeoutMs
            conn.requestMethod = "GET"
            headers.forEach { (k, v) -> conn.setRequestProperty(k, v) }
            val code = conn.responseCode
            if (code in setOf(301, 302, 303, 307, 308)) {
                val location = conn.getHeaderField("Location")
                conn.disconnect()
                if (location.isNullOrBlank()) {
                    throw IllegalStateException("Redirect (HTTP $code) missing Location header")
                }
                currentUrl = URI(currentUrl).resolve(location).toString()
            } else {
                return conn
            }
        }
        throw IllegalStateException("Too many redirects while fetching $startUrl")
    }

    suspend fun downloadAndInstall(
        includePrerelease: Boolean,
        proxyUrl: String?,
        onProgress: (AppUpdateProgress) -> Unit,
    ) = withContext(Dispatchers.IO) {
        cancelled.set(false)
        pendingRestartCommand = null
        val mode = detectInstallMode()
        val proxy = buildProxy(proxyUrl)
        val cacheDir = File(stateDir(), "downloads").apply { mkdirs() }

        try {
            onProgress(
                AppUpdateProgress(
                    isActive = true,
                    phase = "checking",
                    message = "Fetching release metadata from GitHub…",
                )
            )
            val asset = fetchReleaseAsset(proxy, includePrerelease, mode)
                ?: throw IllegalStateException("No matching installer found in the latest GitHub Release.")

            val targetFile = File(cacheDir, asset.name)
            val partFile = File(cacheDir, "${asset.name}.part")
            saveJournal(
                mapOf(
                    "state" to "downloading",
                    "version" to asset.version,
                    "assetName" to asset.name,
                    "partFile" to partFile.absolutePath,
                )
            )

            // Download with resume support into .part
            downloadWithResume(proxy, asset, partFile, onProgress)

            // Verify integrity before touching anything installed
            onProgress(
                AppUpdateProgress(
                    isActive = true,
                    phase = "verifying",
                    targetVersion = asset.version,
                    downloadedBytes = partFile.length(),
                    totalBytes = asset.size ?: partFile.length(),
                    message = "Verifying download integrity (SHA-256)…",
                )
            )
            saveJournal(
                mapOf(
                    "state" to "verifying",
                    "version" to asset.version,
                    "assetName" to asset.name,
                    "partFile" to partFile.absolutePath,
                )
            )
            val actualSize = partFile.length()
            if (actualSize < 64 * 1024L) {
                partFile.delete()
                throw IllegalStateException("Downloaded update is unexpectedly small ($actualSize bytes) — aborted.")
            }
            if (asset.size != null && asset.size > 0L && actualSize != asset.size) {
                partFile.delete()
                throw IllegalStateException("Downloaded size mismatch ($actualSize vs ${asset.size}) — aborted.")
            }
            val actualSha = computeSha256(partFile)
            if (!asset.sha256.isNullOrBlank() && !actualSha.equals(asset.sha256, ignoreCase = true)) {
                partFile.delete()
                throw IllegalStateException("SHA-256 verification failed — update aborted for safety.")
            }
            atomicMove(partFile.toPath(), targetFile.toPath())

            // Apply safely according to OS & install mode
            applyUpdate(mode, asset, targetFile, onProgress)
        } catch (ce: CancellationException) {
            onProgress(
                AppUpdateProgress(
                    isActive = false,
                    phase = "idle",
                    message = "Update cancelled — your current app is untouched.",
                )
            )
            throw ce
        } catch (e: Exception) {
            onProgress(
                AppUpdateProgress(
                    isActive = false,
                    phase = "failed",
                    message = e.message ?: "Update failed — your current app is untouched.",
                    error = e.message ?: "Update failed",
                )
            )
        }
    }

    private fun desiredSuffixes(mode: InstallMode): List<String> = when (mode) {
        is InstallMode.LinuxPortable -> listOf("-linux-x86_64.tar.gz", ".tar.gz")
        InstallMode.LinuxDeb -> listOf(".deb")
        is InstallMode.WindowsPortable -> listOf("-windows-x86_64.zip", ".zip")
        InstallMode.WindowsInstaller -> listOf(".exe", ".msi")
        InstallMode.MacDmg -> listOf(".dmg")
        InstallMode.DevOnly -> when {
            UnixSocketEngine.isWindows() -> listOf(".exe", ".msi", ".zip")
            System.getProperty("os.name").orEmpty().lowercase().contains("mac") -> listOf(".dmg")
            else -> listOf(".tar.gz", ".deb")
        }
    }

    private fun fetchReleaseAsset(
        proxy: Proxy?,
        includePrerelease: Boolean,
        mode: InstallMode,
    ): ReleaseAsset? {
        val url = if (includePrerelease) {
            "https://api.github.com/repos/$GITHUB_REPO/releases?per_page=10"
        } else {
            "https://api.github.com/repos/$GITHUB_REPO/releases/latest"
        }
        val conn = openConnectionFollowingRedirects(
            startUrl = url,
            proxy = proxy,
            headers = mapOf(
                "Accept" to "application/vnd.github+json",
                "User-Agent" to USER_AGENT,
            ),
            connectTimeoutMs = 15_000,
            readTimeoutMs = 20_000,
        )
        val body = try {
            val code = conn.responseCode
            if (code !in 200..299) {
                throw IllegalStateException("GitHub API returned HTTP $code")
            }
            conn.inputStream.bufferedReader(Charsets.UTF_8).use { it.readText() }
        } finally {
            conn.disconnect()
        }
        val releaseObj = if (includePrerelease) {
            UpdaterJson.parse(body).let { it as? List<*> }?.firstOrNull() as? Map<*, *>
        } else {
            UpdaterJson.parse(body) as? Map<*, *>
        } ?: return null

        val tag = (releaseObj["tag_name"] as? String)?.trim().orEmpty()
        val version = tag.removePrefix("v").removePrefix("V")
        val assets = (releaseObj["assets"] as? List<*>)?.mapNotNull { it as? Map<*, *> }.orEmpty()

        for (suffix in desiredSuffixes(mode)) {
            val match = assets.firstOrNull {
                (it["name"] as? String)?.lowercase()?.endsWith(suffix.lowercase()) == true
            } ?: continue
            val name = match["name"] as? String ?: continue
            val dlUrl = match["browser_download_url"] as? String ?: continue
            val size = (match["size"] as? Number)?.toLong()
            val rawDigest = (match["digest"] as? String)?.trim()
            val sha = rawDigest?.removePrefix("sha256:")?.takeIf { it.length == 64 }
            return ReleaseAsset(version = version, name = name, url = dlUrl, size = size, sha256 = sha)
        }
        return null
    }

    private suspend fun downloadWithResume(
        proxy: Proxy?,
        asset: ReleaseAsset,
        partFile: File,
        onProgress: (AppUpdateProgress) -> Unit,
    ) {
        var existing = if (partFile.isFile) partFile.length() else 0L
        if (asset.size != null && existing == asset.size) {
            onProgress(
                AppUpdateProgress(
                    isActive = true,
                    phase = "downloading",
                    targetVersion = asset.version,
                    downloadedBytes = existing,
                    totalBytes = asset.size,
                    message = "Resuming download v${asset.version}…",
                )
            )
            return
        }
        if (asset.size != null && existing > asset.size) {
            partFile.delete()
            existing = 0L
        }

        val headers = buildMap {
            put("User-Agent", USER_AGENT)
            if (existing > 0L) put("Range", "bytes=$existing-")
        }
        val conn = openConnectionFollowingRedirects(
            startUrl = asset.url,
            proxy = proxy,
            headers = headers,
            connectTimeoutMs = 15_000,
            readTimeoutMs = 120_000,
        )
        try {
            val code = conn.responseCode
            if (code == 416) return
            if (code !in setOf(200, 206)) {
                throw IllegalStateException("Download failed with HTTP $code")
            }

            val append = code == 206 && existing > 0L
            if (!append) existing = 0L

            val contentLength = conn.contentLengthLong
            val total = asset.size ?: if (contentLength > 0L) existing + contentLength else null
            var downloaded = existing
            val startNs = System.nanoTime()
            var lastEmitNs = 0L
            val buffer = ByteArray(64 * 1024)

            conn.inputStream.use { input: InputStream ->
                FileOutputStream(partFile, append).use { out ->
                    while (true) {
                        currentCoroutineContext().ensureActive()
                        if (cancelled.get()) throw CancellationException("Cancelled by user")
                        val read = input.read(buffer)
                        if (read <= 0) break
                        out.write(buffer, 0, read)
                        downloaded += read

                        val nowNs = System.nanoTime()
                        if (nowNs - lastEmitNs >= 120_000_000L || (total != null && downloaded >= total)) {
                            lastEmitNs = nowNs
                            val elapsedSec = ((nowNs - startNs) / 1_000_000_000.0).coerceAtLeast(0.05)
                            val speed = (downloaded - existing) / elapsedSec
                            val pct = if (total != null && total > 0L) {
                                ((downloaded * 100.0) / total).toInt().coerceIn(0, 100)
                            } else null
                            onProgress(
                                AppUpdateProgress(
                                    isActive = true,
                                    phase = "downloading",
                                    targetVersion = asset.version,
                                    downloadedBytes = downloaded,
                                    totalBytes = total,
                                    speedBps = speed,
                                    message = if (pct != null) {
                                        "Downloading Fetchly v${asset.version}… $pct%"
                                    } else {
                                        "Downloading Fetchly v${asset.version}…"
                                    },
                                )
                            )
                        }
                    }
                    out.flush()
                }
            }
        } finally {
            conn.disconnect()
        }
    }

    private fun computeSha256(file: File): String {
        val md = MessageDigest.getInstance("SHA-256")
        file.inputStream().use { input ->
            val buf = ByteArray(64 * 1024)
            while (true) {
                val read = input.read(buf)
                if (read <= 0) break
                md.update(buf, 0, read)
            }
        }
        return md.digest().joinToString("") { "%02x".format(it) }
    }

    private fun applyUpdate(
        mode: InstallMode,
        asset: ReleaseAsset,
        archiveFile: File,
        onProgress: (AppUpdateProgress) -> Unit,
    ) {
        onProgress(
            AppUpdateProgress(
                isActive = true,
                phase = "installing",
                targetVersion = asset.version,
                downloadedBytes = archiveFile.length(),
                totalBytes = archiveFile.length(),
                message = "Installing v${asset.version} safely…",
            )
        )

        when (mode) {
            is InstallMode.LinuxPortable -> applyLinuxPortable(mode.appDir, asset, archiveFile, onProgress)
            InstallMode.LinuxDeb -> applyLinuxDeb(asset, archiveFile, onProgress)
            is InstallMode.WindowsPortable -> applyWindowsPortable(mode.appDir, asset, archiveFile, onProgress)
            InstallMode.WindowsInstaller -> applyWindowsInstaller(asset, archiveFile, onProgress)
            InstallMode.MacDmg -> applyMacDmg(asset, archiveFile, onProgress)
            InstallMode.DevOnly -> {
                val dlDir = File(System.getProperty("user.home"), "Downloads").apply { mkdirs() }
                val out = File(dlDir, asset.name)
                Files.copy(archiveFile.toPath(), out.toPath(), StandardCopyOption.REPLACE_EXISTING)
                saveJournal(mapOf("state" to "idle", "version" to asset.version))
                onProgress(
                    AppUpdateProgress(
                        isActive = false,
                        phase = "completed",
                        targetVersion = asset.version,
                        downloadedBytes = out.length(),
                        totalBytes = out.length(),
                        downloadedFilePath = out.absolutePath,
                        message = "Verified v${asset.version} saved to ${out.absolutePath}",
                    )
                )
            }
        }
    }

    private fun applyLinuxPortable(
        appDir: File,
        asset: ReleaseAsset,
        archiveFile: File,
        onProgress: (AppUpdateProgress) -> Unit,
    ) {
        val parent = appDir.parentFile ?: error("Invalid install directory")
        val stagingRoot = File(parent, "Fetchly.staging-${asset.version}")
        val backupDir = File(parent, "Fetchly.bak-${System.currentTimeMillis()}")
        if (stagingRoot.exists()) stagingRoot.deleteRecursively()
        stagingRoot.mkdirs()

        saveJournal(
            mapOf(
                "state" to "staging",
                "version" to asset.version,
                "targetDir" to appDir.absolutePath,
                "backupDir" to backupDir.absolutePath,
                "stagingDir" to stagingRoot.absolutePath,
            )
        )

        val tarProc = ProcessBuilder("tar", "-xzf", archiveFile.absolutePath, "-C", stagingRoot.absolutePath)
            .redirectErrorStream(true)
            .start()
        val tarOut = tarProc.inputStream.bufferedReader().readText()
        if (tarProc.waitFor() != 0) {
            stagingRoot.deleteRecursively()
            throw IllegalStateException("Failed to extract update archive: ${tarOut.take(240)}")
        }

        val extractedDir = File(stagingRoot, "Fetchly").takeIf { isValidAppDir(it) }
            ?: stagingRoot.takeIf { isValidAppDir(it) }
            ?: run {
                stagingRoot.deleteRecursively()
                throw IllegalStateException("Extracted update archive is incomplete — aborted.")
            }

        val newBin = File(extractedDir, "bin/Fetchly")
        newBin.setExecutable(true)

        // Atomic swap with full rollback on failure
        saveJournal(
            mapOf(
                "state" to "swapping",
                "version" to asset.version,
                "targetDir" to appDir.absolutePath,
                "backupDir" to backupDir.absolutePath,
                "stagingDir" to stagingRoot.absolutePath,
            )
        )
        try {
            atomicMove(appDir.toPath(), backupDir.toPath())
            atomicMove(extractedDir.toPath(), appDir.toPath())
        } catch (exc: Exception) {
            if (!appDir.exists() && backupDir.exists()) {
                runCatching { atomicMove(backupDir.toPath(), appDir.toPath()) }
            }
            saveJournal(mapOf("state" to "rolled_back", "version" to asset.version))
            throw IllegalStateException("Atomic install failed and rolled back: ${exc.message}")
        } finally {
            if (stagingRoot.exists()) runCatching { stagingRoot.deleteRecursively() }
        }

        // Keep backupDir until the new version boots cleanly (recoverOnStartup deletes it).
        saveJournal(
            mapOf(
                "state" to "completed",
                "version" to asset.version,
                "targetDir" to appDir.absolutePath,
                "backupDir" to backupDir.absolutePath,
            )
        )
        archiveFile.delete()
        pendingRestartCommand = listOf(File(appDir, "bin/Fetchly").absolutePath)
        onProgress(
            AppUpdateProgress(
                isActive = false,
                phase = "ready_restart",
                targetVersion = asset.version,
                downloadedBytes = 100,
                totalBytes = 100,
                restartRequired = true,
                message = "Fetchly v${asset.version} installed safely. Click Restart now.",
            )
        )
    }

    private fun applyLinuxDeb(
        asset: ReleaseAsset,
        debFile: File,
        onProgress: (AppUpdateProgress) -> Unit,
    ) {
        val proc = runCatching {
            ProcessBuilder("pkexec", "dpkg", "-i", debFile.absolutePath)
                .redirectErrorStream(true)
                .start()
        }.getOrNull()
        if (proc != null && proc.waitFor() == 0) {
            saveJournal(mapOf("state" to "idle", "version" to asset.version))
            pendingRestartCommand = listOf("/opt/fetchly/bin/Fetchly")
            onProgress(
                AppUpdateProgress(
                    isActive = false,
                    phase = "ready_restart",
                    targetVersion = asset.version,
                    restartRequired = true,
                    downloadedFilePath = debFile.absolutePath,
                    message = "Fetchly v${asset.version} installed. Click Restart now.",
                )
            )
        } else {
            onProgress(
                AppUpdateProgress(
                    isActive = false,
                    phase = "completed",
                    targetVersion = asset.version,
                    downloadedFilePath = debFile.absolutePath,
                    message = "Verified v${asset.version} saved at ${debFile.absolutePath}. Run: sudo dpkg -i \"${debFile.absolutePath}\"",
                )
            )
        }
    }

    private fun unzipSafe(zipFile: File, destDir: File) {
        val destCanonical = destDir.canonicalPath + File.separator
        ZipInputStream(zipFile.inputStream()).use { zis ->
            while (true) {
                val entry = zis.nextEntry ?: break
                val outFile = File(destDir, entry.name)
                if (!outFile.canonicalPath.startsWith(destCanonical)) {
                    throw IllegalStateException("Blocked unsafe path in update archive: ${entry.name}")
                }
                if (entry.isDirectory) {
                    outFile.mkdirs()
                } else {
                    outFile.parentFile?.mkdirs()
                    outFile.outputStream().use { zis.copyTo(it) }
                }
                zis.closeEntry()
            }
        }
    }

    private fun applyWindowsPortable(
        appDir: File,
        asset: ReleaseAsset,
        zipFile: File,
        onProgress: (AppUpdateProgress) -> Unit,
    ) {
        val parent = appDir.parentFile ?: error("Invalid install directory")
        val stagingRoot = File(parent, "Fetchly.staging-${asset.version}")
        val backupDir = File(parent, "Fetchly.bak-${System.currentTimeMillis()}")
        if (stagingRoot.exists()) stagingRoot.deleteRecursively()
        stagingRoot.mkdirs()

        unzipSafe(zipFile, stagingRoot)
        val extractedDir = File(stagingRoot, "Fetchly").takeIf { isValidAppDir(it) }
            ?: stagingRoot.takeIf { isValidAppDir(it) }
            ?: run {
                stagingRoot.deleteRecursively()
                throw IllegalStateException("Extracted Windows archive is incomplete — aborted.")
            }

        val pid = ProcessHandle.current().pid()
        val script = File(stateDir(), "swap-update.ps1")
        val targetPath = appDir.absolutePath.replace("'", "''")
        val backupPath = backupDir.absolutePath.replace("'", "''")
        val newPath = extractedDir.absolutePath.replace("'", "''")
        val stagingPath = stagingRoot.absolutePath.replace("'", "''")
        val exePath = File(appDir, "Fetchly.exe").absolutePath.replace("'", "''")
        script.writeText(
            """
            Wait-Process -Id $pid -ErrorAction SilentlyContinue
            Start-Sleep -Milliseconds 600
            try {
              if (Test-Path '$backupPath') { Remove-Item -Recurse -Force '$backupPath' }
              Move-Item -Path '$targetPath' -Destination '$backupPath' -Force
              Move-Item -Path '$newPath' -Destination '$targetPath' -Force
              if (Test-Path '$stagingPath') { Remove-Item -Recurse -Force '$stagingPath' }
              Start-Process -FilePath '$exePath'
            } catch {
              if (-not (Test-Path '$targetPath') -and (Test-Path '$backupPath')) {
                Move-Item -Path '$backupPath' -Destination '$targetPath' -Force
              }
              Start-Process -FilePath '$exePath'
            }
            """.trimIndent()
        )
        saveJournal(
            mapOf(
                "state" to "swapping",
                "version" to asset.version,
                "targetDir" to appDir.absolutePath,
                "backupDir" to backupDir.absolutePath,
                "stagingDir" to stagingRoot.absolutePath,
            )
        )
        pendingRestartCommand = listOf(
            "powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-WindowStyle", "Hidden", "-File", script.absolutePath
        )
        onProgress(
            AppUpdateProgress(
                isActive = false,
                phase = "ready_restart",
                targetVersion = asset.version,
                restartRequired = true,
                message = "Fetchly v${asset.version} verified & ready. Click Restart now to finish.",
            )
        )
    }

    private fun applyWindowsInstaller(
        asset: ReleaseAsset,
        installerFile: File,
        onProgress: (AppUpdateProgress) -> Unit,
    ) {
        saveJournal(mapOf("state" to "idle", "version" to asset.version))
        pendingRestartCommand = if (installerFile.name.lowercase().endsWith(".msi")) {
            listOf("msiexec.exe", "/i", installerFile.absolutePath)
        } else {
            listOf(installerFile.absolutePath)
        }
        onProgress(
            AppUpdateProgress(
                isActive = false,
                phase = "ready_restart",
                targetVersion = asset.version,
                restartRequired = true,
                downloadedFilePath = installerFile.absolutePath,
                message = "Fetchly v${asset.version} downloaded & verified. Click Restart now to install.",
            )
        )
    }

    private fun applyMacDmg(
        asset: ReleaseAsset,
        dmgFile: File,
        onProgress: (AppUpdateProgress) -> Unit,
    ) {
        saveJournal(mapOf("state" to "idle", "version" to asset.version))
        runCatching { ProcessBuilder("open", dmgFile.absolutePath).start() }
        onProgress(
            AppUpdateProgress(
                isActive = false,
                phase = "completed",
                targetVersion = asset.version,
                downloadedFilePath = dmgFile.absolutePath,
                message = "Fetchly v${asset.version} verified & opened — drag Fetchly into Applications.",
            )
        )
    }
}

private class UpdaterJson(private val src: String) {
    private var idx = 0

    private fun skipWs() {
        while (idx < src.length && src[idx].isWhitespace()) idx++
    }

    private fun parseValue(): Any? {
        skipWs()
        if (idx >= src.length) error("Unexpected EOF")
        return when (src[idx]) {
            '{' -> parseObject()
            '[' -> parseArray()
            '"' -> parseString()
            't' -> { idx += 4; true }
            'f' -> { idx += 5; false }
            'n' -> { idx += 4; null }
            else -> parseNumber()
        }
    }

    private fun parseObject(): Map<String, Any?> {
        idx++
        val map = LinkedHashMap<String, Any?>()
        skipWs()
        if (idx < src.length && src[idx] == '}') { idx++; return map }
        while (idx < src.length) {
            skipWs()
            val key = parseString()
            skipWs()
            if (idx < src.length && src[idx] == ':') idx++
            map[key] = parseValue()
            skipWs()
            when (src.getOrNull(idx)) {
                ',' -> idx++
                '}' -> { idx++; return map }
                else -> error("Expected ',' or '}' at $idx")
            }
        }
        return map
    }

    private fun parseArray(): List<Any?> {
        idx++
        val list = mutableListOf<Any?>()
        skipWs()
        if (idx < src.length && src[idx] == ']') { idx++; return list }
        while (idx < src.length) {
            list.add(parseValue())
            skipWs()
            when (src.getOrNull(idx)) {
                ',' -> idx++
                ']' -> { idx++; return list }
                else -> error("Expected ',' or ']' at $idx")
            }
        }
        return list
    }

    private fun parseString(): String {
        idx++
        val sb = StringBuilder()
        while (idx < src.length) {
            val ch = src[idx++]
            if (ch == '"') return sb.toString()
            if (ch == '\\' && idx < src.length) {
                when (val esc = src[idx++]) {
                    '"', '\\', '/' -> sb.append(esc)
                    'b' -> sb.append('\b')
                    'f' -> sb.append('\u000C')
                    'n' -> sb.append('\n')
                    'r' -> sb.append('\r')
                    't' -> sb.append('\t')
                    'u' -> {
                        val hex = src.substring(idx, idx + 4)
                        idx += 4
                        sb.append(hex.toInt(16).toChar())
                    }
                    else -> sb.append(esc)
                }
            } else {
                sb.append(ch)
            }
        }
        error("Unterminated string")
    }

    private fun parseNumber(): Number {
        val start = idx
        if (src[idx] == '-') idx++
        while (idx < src.length && (src[idx].isDigit() || src[idx] in ".eE+-")) idx++
        val token = src.substring(start, idx)
        return if (token.contains('.') || token.contains('e') || token.contains('E')) {
            token.toDouble()
        } else {
            token.toLong()
        }
    }

    companion object {
        fun parse(raw: String): Any? = UpdaterJson(raw).parseValue()
    }
}
