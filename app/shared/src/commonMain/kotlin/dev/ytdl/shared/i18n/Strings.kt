package dev.ytdl.shared.i18n

import dev.ytdl.shared.model.AppLanguage
import dev.ytdl.shared.model.DownloadCategory
import dev.ytdl.shared.model.JobStatus
import dev.ytdl.shared.model.PostAction

data class AppStrings(
    val isRtl: Boolean,
    val appTitle: String,
    val addUrl: String,
    val settings: String,
    val refresh: String,
    val searchPlaceholder: String,
    val emptyTitle: String,
    val emptySubtitle: String,
    val daemonOffline: String,
    val daemonConnected: String,
    val urlLabel: String,
    val qualityLabel: String,
    val profileQuality: String,
    val profileCompat: String,
    val outputMerge: String,
    val outputBoth: String,
    val outputAudioCopy: String,
    val outputMp3: String,
    val subtitlesLabel: String,
    val dualSubs: String,
    val embedSubs: String,
    val embedChapters: String,
    val utf8Bom: String,
    val cancel: String,
    val queueDownload: String,
    val pause: String,
    val resume: String,
    val remove: String,
    val languageLabel: String,
    val persianDigits: String,
    val speedLimitLabel: String,
    val proxyLabel: String,
    val postActionLabel: String,
    val done: String,
    val categoryNames: Map<DownloadCategory, String>,
    val statusNames: Map<JobStatus, String>,
    val postActionNames: Map<PostAction, String>,
)

val EnglishStrings = AppStrings(
    isRtl = false,
    appTitle = "ytdl",
    addUrl = "Add URL",
    settings = "Settings",
    refresh = "Refresh",
    searchPlaceholder = "Search downloads...",
    emptyTitle = "No downloads yet",
    emptySubtitle = "Paste a video, playlist, or direct file URL to start.",
    daemonOffline = "Daemon offline — start with: ytdl daemon",
    daemonConnected = "Connected",
    urlLabel = "Media or file URL",
    qualityLabel = "Quality preset",
    profileQuality = "Best quality (AV1/VP9 + Opus)",
    profileCompat = "Max compatibility (H.264 + AAC)",
    outputMerge = "Merge video + audio",
    outputBoth = "Merge + standalone MP3",
    outputAudioCopy = "Original audio (lossless copy)",
    outputMp3 = "MP3 transcode",
    subtitlesLabel = "Subtitle languages (e.g. fa,en)",
    dualSubs = "Dual-language SRT",
    embedSubs = "Embed subtitles (MKV)",
    embedChapters = "Embed chapters",
    utf8Bom = "UTF-8 BOM (legacy players)",
    cancel = "Cancel",
    queueDownload = "Queue",
    pause = "Pause",
    resume = "Resume",
    remove = "Remove",
    languageLabel = "Language",
    persianDigits = "Persian digits",
    speedLimitLabel = "Speed limit (KB/s, 0 = unlimited)",
    proxyLabel = "Proxy URL (HTTP / SOCKS5)",
    postActionLabel = "When queue finishes",
    done = "Done",
    categoryNames = mapOf(
        DownloadCategory.ALL to "All",
        DownloadCategory.VIDEO to "Video",
        DownloadCategory.AUDIO to "Audio",
        DownloadCategory.SUBTITLES to "Subtitles",
        DownloadCategory.ARCHIVES to "Archives",
        DownloadCategory.DOCUMENTS to "Documents",
        DownloadCategory.PROGRAMS to "Programs",
        DownloadCategory.OTHER to "Other",
    ),
    statusNames = mapOf(
        JobStatus.QUEUED to "Queued",
        JobStatus.RESOLVING to "Resolving",
        JobStatus.DOWNLOADING to "Downloading",
        JobStatus.WAITING_NETWORK to "Waiting for network",
        JobStatus.MERGING to "Merging",
        JobStatus.VERIFYING to "Verifying",
        JobStatus.COMPLETED to "Completed",
        JobStatus.PAUSED to "Paused",
        JobStatus.FAILED to "Failed",
        JobStatus.CANCELLED to "Cancelled",
    ),
    postActionNames = mapOf(
        PostAction.NONE to "Do nothing",
        PostAction.NOTIFY to "Notify",
        PostAction.SUSPEND to "Suspend",
        PostAction.HIBERNATE to "Hibernate",
        PostAction.SHUTDOWN to "Shut down",
    ),
)

val PersianStrings = AppStrings(
    isRtl = true,
    appTitle = "ytdl",
    addUrl = "افزودن لینک",
    settings = "تنظیمات",
    refresh = "بروزرسانی",
    searchPlaceholder = "جستجو در دانلودها...",
    emptyTitle = "هنوز دانلودی نیست",
    emptySubtitle = "لینک ویدیو، پلی‌لیست یا فایل مستقیم را وارد کنید.",
    daemonOffline = "سرویس پس‌زمینه خاموش است — اجرا کنید: ytdl daemon",
    daemonConnected = "متصل",
    urlLabel = "لینک رسانه یا فایل",
    qualityLabel = "کیفیت",
    profileQuality = "بهترین کیفیت (AV1/VP9 + Opus)",
    profileCompat = "بیشترین سازگاری (H.264 + AAC)",
    outputMerge = "ترکیب ویدیو و صدا",
    outputBoth = "ترکیب + فایل MP3 جداگانه",
    outputAudioCopy = "صدای اصلی (کپی بدون افت)",
    outputMp3 = "تبدیل به MP3",
    subtitlesLabel = "زبان زیرنویس (مثلاً fa,en)",
    dualSubs = "زیرنویس دوزبانه SRT",
    embedSubs = "درج زیرنویس در ویدیو (MKV)",
    embedChapters = "درج فصل‌بندی",
    utf8Bom = "UTF-8 BOM (پخش‌کننده‌های قدیمی)",
    cancel = "انصراف",
    queueDownload = "افزودن به صف",
    pause = "توقف",
    resume = "ادامه",
    remove = "حذف",
    languageLabel = "زبان برنامه",
    persianDigits = "ارقام فارسی",
    speedLimitLabel = "محدودیت سرعت (KB/s، صفر = نامحدود)",
    proxyLabel = "پراکسی (HTTP / SOCKS5)",
    postActionLabel = "پس از پایان صف",
    done = "بستن",
    categoryNames = mapOf(
        DownloadCategory.ALL to "همه",
        DownloadCategory.VIDEO to "ویدیو",
        DownloadCategory.AUDIO to "صدا",
        DownloadCategory.SUBTITLES to "زیرنویس",
        DownloadCategory.ARCHIVES to "فشرده",
        DownloadCategory.DOCUMENTS to "اسناد",
        DownloadCategory.PROGRAMS to "برنامه‌ها",
        DownloadCategory.OTHER to "سایر",
    ),
    statusNames = mapOf(
        JobStatus.QUEUED to "در صف",
        JobStatus.RESOLVING to "در حال بررسی",
        JobStatus.DOWNLOADING to "در حال دانلود",
        JobStatus.WAITING_NETWORK to "در انتظار اینترنت",
        JobStatus.MERGING to "در حال ترکیب",
        JobStatus.VERIFYING to "در حال بررسی فایل",
        JobStatus.COMPLETED to "تکمیل شد",
        JobStatus.PAUSED to "متوقف",
        JobStatus.FAILED to "ناموفق",
        JobStatus.CANCELLED to "لغو شد",
    ),
    postActionNames = mapOf(
        PostAction.NONE to "هیچ‌کدام",
        PostAction.NOTIFY to "اعلان",
        PostAction.SUSPEND to "حالت تعلیق",
        PostAction.HIBERNATE to "هایبرنیت",
        PostAction.SHUTDOWN to "خاموش کردن",
    ),
)

fun stringsFor(language: AppLanguage, systemLanguageCode: String = "en"): AppStrings {
    val resolved = when (language) {
        AppLanguage.FA -> true
        AppLanguage.EN -> false
        AppLanguage.SYSTEM -> systemLanguageCode.lowercase().startsWith("fa")
    }
    return if (resolved) PersianStrings else EnglishStrings
}

private val PERSIAN_DIGITS = charArrayOf('۰', '۱', '۲', '۳', '۴', '۵', '۶', '۷', '۸', '۹')

fun localizeDigits(text: String, usePersian: Boolean): String {
    if (!usePersian) return text
    return buildString(text.length) {
        for (ch in text) {
            if (ch in '0'..'9') append(PERSIAN_DIGITS[ch - '0']) else append(ch)
        }
    }
}
