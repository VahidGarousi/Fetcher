"""Tests for diagnostic redaction and GitHub issue URL builder."""

from __future__ import annotations

from urllib.parse import unquote

from ytdl.issue_reporter import build_github_issue_url, redact_text


def test_redact_strips_home_credentials_and_tokens() -> None:
    raw = (
        "Failed via http://alice:secretpass@127.0.0.1:1080 "
        "path=/home/vahid/.config/ytdl "
        "Authorization: Bearer abc123.def456 "
        "https://example.test/video?token=supersecret&ok=1"
    )
    redacted = redact_text(raw)
    assert "alice" not in redacted
    assert "secretpass" not in redacted
    assert "/home/vahid" not in redacted
    assert "abc123.def456" not in redacted
    assert "supersecret" not in redacted
    assert "<redacted>" in redacted
    assert "~" in redacted


def test_build_github_issue_url_is_prefilled_and_redacted() -> None:
    url = build_github_issue_url(
        "Playlist crash for /home/vahid",
        error_text="ERROR http://u:p@proxy:8080 boom",
        context="Clicked Download on playlist",
    )
    assert url.startswith("https://github.com/VahidGarousi/downloader/issues/new?")
    decoded = unquote(url)
    assert "u:p@" not in decoded
    assert "/home/vahid" not in decoded
    assert "Clicked Download on playlist" in decoded
    assert "Fetchly:" in decoded
