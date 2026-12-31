package dev.ytdl.shared.ui

import dev.ytdl.shared.model.UpdateStatus

/**
 * Consent-first bug reporter: always redacts paths/credentials and previews the
 * exact payload before opening a pre-filled GitHub Issue. Never sends telemetry silently.
 */
object IssueReporter {
    private const val REPO_ISSUES_NEW = "https://github.com/VahidGarousi/downloader/issues/new"

    private val urlCredsRegex = Regex("""(https?|socks5h?)://[^/\s:@]+:[^/\s@]+@""", RegexOption.IGNORE_CASE)
    private val bearerRegex = Regex("""(Bearer\s+)[A-Za-z0-9._\-~+/]+=*""", RegexOption.IGNORE_CASE)
    private val tokenParamRegex = Regex("""([?&](?:token|key|sig|signature|cookie|auth)=)[^&\s]+""", RegexOption.IGNORE_CASE)
    private val homePathRegex = Regex("""(/home/[^/\s]+|/Users/[^/\s]+|C:\\Users\\[^\\\s]+)""")

    fun redact(raw: String, maxLen: Int = 1200): String {
        var text = raw.trim()
        if (text.isEmpty()) return ""
        text = urlCredsRegex.replace(text, "$1://<redacted>@")
        text = bearerRegex.replace(text, "$1<redacted>")
        text = tokenParamRegex.replace(text, "$1<redacted>")
        text = homePathRegex.replace(text, "~")
        return if (text.length > maxLen) text.take(maxLen) + "\n… (truncated)" else text
    }

    fun buildBody(
        userNote: String,
        errorDetails: String,
        updateStatus: UpdateStatus,
        platformLabel: String = "Desktop / Android",
    ): String = buildString {
        appendLine("### Summary")
        appendLine(redact(userNote, 400).ifBlank { "(Describe what happened)" })
        appendLine()
        appendLine("### Environment (auto-collected, redacted)")
        appendLine("- **Fetchly:** v${updateStatus.appVersion}")
        appendLine("- **yt-dlp:** ${updateStatus.engineVersion ?: "unknown"}")
        appendLine("- **Platform:** $platformLabel")
        appendLine("- **Keyring:** ${updateStatus.keyringBackend}")
        val cleanErr = redact(errorDetails, 1200)
        if (cleanErr.isNotBlank()) {
            appendLine()
            appendLine("### Error details (redacted)")
            appendLine("```text")
            appendLine(cleanErr)
            appendLine("```")
        }
    }

    fun buildIssueUrl(title: String, body: String): String {
        val safeTitle = encodeQuery(redact(title, 100).ifBlank { "Bug report" })
        val safeBody = encodeQuery(body)
        return "$REPO_ISSUES_NEW?labels=bug&title=$safeTitle&body=$safeBody"
    }

    private fun encodeQuery(value: String): String = buildString(value.length * 2) {
        for (byte in value.encodeToByteArray()) {
            val b = byte.toInt() and 0xFF
            val ch = b.toChar()
            if (ch in 'a'..'z' || ch in 'A'..'Z' || ch in '0'..'9' || ch == '-' || ch == '_' || ch == '.' || ch == '~') {
                append(ch)
            } else if (ch == ' ') {
                append("%20")
            } else {
                append('%')
                append("0123456789ABCDEF"[b ushr 4])
                append("0123456789ABCDEF"[b and 0x0F])
            }
        }
    }
}
