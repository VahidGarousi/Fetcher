package dev.ytdl.shared

import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.ui.ImageComposeScene
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.Density
import dev.ytdl.shared.model.AddJobDraft
import dev.ytdl.shared.model.AppLanguage
import dev.ytdl.shared.model.AppSettings
import dev.ytdl.shared.model.AppUpdateProgress
import dev.ytdl.shared.model.AudioFormatOption
import dev.ytdl.shared.model.DownloadCategory
import dev.ytdl.shared.model.DownloadJob
import dev.ytdl.shared.model.ImageAssetOption
import dev.ytdl.shared.model.JobStatus
import dev.ytdl.shared.model.MediaComponentInfo
import dev.ytdl.shared.model.MediaEnvStatus
import dev.ytdl.shared.model.OutputMode
import dev.ytdl.shared.model.PlaylistDraft
import dev.ytdl.shared.model.PlaylistItemDraft
import dev.ytdl.shared.model.RankingProfile
import dev.ytdl.shared.model.ResolvedMedia
import dev.ytdl.shared.model.SubtitleOption
import dev.ytdl.shared.model.ThemeMode
import dev.ytdl.shared.model.UpdateStatus
import dev.ytdl.shared.model.VideoFormatOption
import dev.ytdl.shared.mvi.DownloaderState
import dev.ytdl.shared.ui.DownloaderApp
import org.jetbrains.skia.EncodedImageFormat
import java.io.File
import kotlin.test.Test

class GenerateScreenshots {
    private fun sampleJobs(): List<DownloadJob> = listOf(
        DownloadJob(
            id = "j1",
            url = "https://www.instagram.com/reel/C9xDemoReel/",
            title = "Tokyo Night Timelapse — Instagram Reel",
            category = DownloadCategory.VIDEO,
            status = JobStatus.DOWNLOADING,
            downloadedBytes = 14_800_000L,
            totalBytes = 28_400_000L,
            speedBps = 2_400_000.0,
            backendName = "yt-dlp",
            outputMode = OutputMode.MERGE,
        ),
        DownloadJob(
            id = "j2",
            url = "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
            title = "System Design Deep Dive: Caching & Queues",
            category = DownloadCategory.VIDEO,
            status = JobStatus.COMPLETED,
            downloadedBytes = 404_800_000L,
            totalBytes = 404_800_000L,
            backendName = "yt-dlp",
            outputMode = OutputMode.MERGE,
            subLangs = listOf("fa", "en"),
            outputPaths = listOf("/home/user/Downloads/System Design Deep Dive.mp4"),
        ),
        DownloadJob(
            id = "j3",
            url = "https://www.instagram.com/p/C8CarouselDemo/",
            title = "Minimal Desk Setup (4 photos)",
            category = DownloadCategory.IMAGES,
            status = JobStatus.COMPLETED,
            downloadedBytes = 6_400_000L,
            totalBytes = 6_400_000L,
            backendName = "gallery-dl",
            outputPaths = listOf("/home/user/Downloads/Minimal Desk Setup_01.jpg"),
        ),
        DownloadJob(
            id = "j4",
            url = "https://www.tiktok.com/@creator/video/7400001",
            title = "60-Second Espresso Dial-In Guide",
            category = DownloadCategory.AUDIO,
            status = JobStatus.COMPLETED,
            downloadedBytes = 4_200_000L,
            totalBytes = 4_200_000L,
            backendName = "yt-dlp",
            outputMode = OutputMode.AUDIO_ONLY,
            outputPaths = listOf("/home/user/Downloads/Espresso Dial-In.mp3"),
        ),
    )

    private fun sampleMedia(): ResolvedMedia = ResolvedMedia(
        videoId = "demo123",
        title = "Building Cross-Platform Apps with Kotlin & Compose",
        url = "https://www.youtube.com/watch?v=demo123",
        uploader = "Fetchly Studio",
        durationSeconds = 942,
        platform = "youtube",
        chaptersCount = 6,
        videos = listOf(
            VideoFormatOption("401", "mp4", "video", "2160p60fps", fps = 60.0, tbrKbps = 18000.0, vcodecFamily = "av1", dynamicRange = "HDR10", isHdr = true, filesize = 890_000_000),
            VideoFormatOption("137", "mp4", "video", "1080p", fps = 30.0, tbrKbps = 4200.0, vcodecFamily = "h264", dynamicRange = "SDR", filesize = 240_000_000),
            VideoFormatOption("136", "mp4", "video", "720p", fps = 30.0, tbrKbps = 2100.0, vcodecFamily = "h264", dynamicRange = "SDR", filesize = 128_000_000),
            VideoFormatOption("22", "mp4", "progressive", "720p", fps = 30.0, tbrKbps = 2400.0, vcodecFamily = "h264", dynamicRange = "SDR", filesize = 142_000_000),
        ),
        audios = listOf(
            AudioFormatOption("140", "m4a", acodecFamily = "aac", abrKbps = 128.0, language = "en", isOriginalAudio = true, filesize = 18_000_000),
            AudioFormatOption("251", "webm", acodecFamily = "opus", abrKbps = 160.0, language = "en", isOriginalAudio = true, filesize = 22_000_000),
        ),
        subtitles = listOf(
            SubtitleOption("en", "English", isAuto = false),
            SubtitleOption("fa", "Persian", isAuto = true),
        ),
    )

    private fun sampleUpdates(available: Boolean = false): UpdateStatus = UpdateStatus(
        appVersion = "1.3.1",
        appLatest = if (available) "1.4.0" else "1.3.1",
        appUpdateAvailable = available,
        appStatusText = if (available) "New version v1.4.0 ready to download in-app." else "Fetchly v1.3.1 already up to date.",
        engineVersion = "2026.12.12",
        engineLatest = "2026.12.12",
        engineUpdateAvailable = false,
        engineStatusText = "yt-dlp 2026.12.12 already up to date.",
        packsStatusText = "0 signed pack(s) · verified via ED25519+SHA256.",
        keyringBackend = "linux-secret-tool",
        checkedAt = "2026-12-31T21:00:00Z",
    )

    private fun sampleMediaEnv(): MediaEnvStatus = MediaEnvStatus(
        packageManager = "pacman",
        defaultPlayer = "mpv",
        av1Supported = true,
        mpvInstalled = true,
        ffmpegInstalled = true,
        components = listOf(
            MediaComponentInfo("ffmpeg", "FFmpeg (merging & audio)", installed = true, reason = "Needed to merge video + audio streams and convert MP3."),
            MediaComponentInfo("dav1d", "AV1 codec (dav1d)", installed = true, reason = "Decodes modern AV1 videos smoothly."),
            MediaComponentInfo("mpv", "mpv player", installed = true, reason = "Reliably plays AV1, VP9, Opus, MKV, and subtitles."),
            MediaComponentInfo("secretstorage", "Keyring cookies (secretstorage)", installed = true, reason = "Reads browser cookies from your Linux keyring."),
            MediaComponentInfo("gallery-dl", "Instagram images (gallery-dl)", installed = true, reason = "Optional helper for single-photo & mixed-carousel Instagram posts."),
        ),
    )

    private fun render(outFile: File, width: Int, height: Int, density: Float, state: DownloaderState) {
        outFile.parentFile?.mkdirs()
        val scene = ImageComposeScene(width = width, height = height, density = Density(density)) {
            DownloaderApp(
                state = state,
                onIntent = {},
                systemLanguageCode = if (state.settings.language == AppLanguage.FA) "fa" else "en",
            )
        }
        try {
            scene.render()
            val image = scene.render()
            val data = image.encodeToData(EncodedImageFormat.PNG) ?: error("Failed to encode ${outFile.name}")
            outFile.writeBytes(data.bytes)
        } finally {
            scene.close()
        }
    }

    @Test
    fun renderAllScreenshots() {
        if (System.getenv("GEN_SCREENSHOTS") != "1") return
        val outDir = File("docs/screenshots").let {
            if (File("settings.gradle.kts").isFile) it else File("../../docs/screenshots")
        }
        outDir.mkdirs()

        val base = DownloaderState(
            daemonConnected = true,
            jobs = sampleJobs(),
            updateStatus = sampleUpdates(available = false),
            mediaEnv = sampleMediaEnv(),
        )
        val smartFetchState = base.copy(
            addDialogOpen = true,
            draft = AddJobDraft(
                url = "https://www.youtube.com/watch?v=demo123",
                title = sampleMedia().title,
                mediaId = "demo123",
                rankingProfile = RankingProfile.COMPATIBILITY,
                selectedVideoId = "137",
                selectedAudioId = "140",
                subLangs = "fa,en",
                resolvedMedia = sampleMedia(),
            ),
        )
        val playlistState = base.copy(
            playlistDialogOpen = true,
            playlistDraft = PlaylistDraft(
                sourceUrl = "https://www.youtube.com/playlist?list=PLFetchlyDemo",
                title = "Kotlin Multiplatform Series",
                items = listOf(
                    PlaylistItemDraft(0, "https://youtu.be/1", "1", "01. Project Setup & Architecture", 785, isArchived = false),
                    PlaylistItemDraft(1, "https://youtu.be/2", "2", "02. Shared UI with Compose", 1120, isArchived = true, checked = false),
                    PlaylistItemDraft(2, "https://youtu.be/3", "3", "03. Packaging Windows, Linux & Android", 940, isArchived = false),
                ),
            ),
        )
        val updatesState = base.copy(
            updatesDialogOpen = true,
            updateStatus = sampleUpdates(available = true),
            appUpdateProgress = AppUpdateProgress(
                isActive = true,
                phase = "downloading",
                targetVersion = "1.4.0",
                downloadedBytes = 28_500_000L,
                totalBytes = 65_500_000L,
                speedBps = 3_100_000.0,
                message = "Downloading Fetchly v1.4.0… 43%",
            ),
        )
        val settingsState = base.copy(settingsOpen = true)
        val reportState = base.copy(
            reportDialogOpen = true,
            reportErrorDetails = "Sample redacted diagnostic log for preview.",
        )
        val faState = base.copy(
            settings = AppSettings(
                language = AppLanguage.FA,
                usePersianDigits = true,
                themeMode = ThemeMode.DARK,
            ),
        )
        val lightState = base.copy(settings = AppSettings(themeMode = ThemeMode.LIGHT))

        // Desktop (1160x780 @ 1x)
        render(File(outDir, "desktop-home-dark.png"), 1160, 780, 1f, base)
        render(File(outDir, "desktop-home-light.png"), 1160, 780, 1f, lightState)
        render(File(outDir, "desktop-persian-rtl.png"), 1160, 780, 1f, faState)

        // Android phone viewport (412x915 dp @ 1.5x -> 618x1372 px)
        render(File(outDir, "android-home-dark.png"), 618, 1372, 1.5f, base)
        render(File(outDir, "android-home-light.png"), 618, 1372, 1.5f, lightState)
        render(File(outDir, "android-persian-rtl.png"), 618, 1372, 1.5f, faState)
    }
}
