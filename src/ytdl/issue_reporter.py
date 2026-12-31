"""Consent-first diagnostic redaction and GitHub Issue link builder."""

from __future__ import annotations

import platform
import re
from typing import Any
from urllib.parse import quote

from ytdl.updater import APP_VERSION, GITHUB_REPO, detect_keyring_backend, detect_media_environment, get_ytdlp_version

_URL_CREDS_RE = re.compile(r"(https?|socks5h?)://[^/\s:@]+:[^/\s@]+@", re.IGNORECASE)
_BEARER_RE = re.compile(r"(Bearer\s+)[A-Za-z0-9._\-~+/]+=*", re.IGNORECASE)
_TOKEN_PARAM_RE = re.compile(r"([?&](?:token|key|sig|signature|cookie|auth)=)[^&\s]+", re.IGNORECASE)
_HOME_RE = re.compile(r"(/home/[^/\s]+|/Users/[^/\s]+|C:\\Users\\[^\\\s]+)")


def redact_text(raw: str, *, max_len: int = 1200) -> str:
    """Remove usernames, proxy credentials, and secret query tokens from diagnostics."""
    text = (raw or "").strip()
    if not text:
        return ""
    text = _URL_CREDS_RE.sub(r"\1://<redacted>@", text)
    text = _BEARER_RE.sub(r"\1<redacted>", text)
    text = _TOKEN_PARAM_RE.sub(r"\1<redacted>", text)
    text = _HOME_RE.sub("~", text)
    if len(text) > max_len:
        text = text[:max_len] + "\n… (truncated)"
    return text


def collect_diagnostics(error_text: str = "") -> dict[str, Any]:
    """Build a compact, redacted diagnostic bundle (never includes cookies or secrets)."""
    env = detect_media_environment()
    return {
        "app_version": APP_VERSION,
        "engine_version": get_ytdlp_version() or "not found",
        "os": f"{platform.system()} {platform.release()} ({platform.machine()})",
        "python": platform.python_version(),
        "keyring": detect_keyring_backend(),
        "package_manager": env.get("package_manager", "unknown"),
        "default_player": env.get("default_player", ""),
        "codecs": {
            str(c["id"]): bool(c["installed"])
            for c in (env.get("components") or [])
            if isinstance(c, dict) and "id" in c
        },
        "error": redact_text(error_text),
    }


def build_github_issue_url(
    title: str,
    *,
    error_text: str = "",
    context: str = "",
) -> str:
    """Return a pre-filled GitHub Issue URL containing only redacted diagnostics."""
    diag = collect_diagnostics(error_text)
    codecs_str = ", ".join(f"{k}={'ok' if v else 'missing'}" for k, v in diag["codecs"].items())
    body_lines = [
        "### Summary",
        redact_text(context, max_len=400) or "(Describe what happened)",
        "",
        "### Environment (auto-collected, redacted)",
        f"- **Fetchly:** v{diag['app_version']}",
        f"- **yt-dlp:** {diag['engine_version']}",
        f"- **OS:** {diag['os']}",
        f"- **Python:** {diag['python']}",
        f"- **Keyring:** {diag['keyring']}",
        f"- **Codecs:** {codecs_str}",
        f"- **Default player:** {diag['default_player'] or 'unknown'}",
    ]
    if diag["error"]:
        body_lines.extend(["", "### Error details (redacted)", "```text", diag["error"], "```"])
    body = "\n".join(body_lines)
    safe_title = redact_text(title, max_len=100) or "Bug report"
    return (
        f"https://github.com/{GITHUB_REPO}/issues/new"
        f"?labels=bug&title={quote(safe_title)}&body={quote(body)}"
    )
