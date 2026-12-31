"""Tests for version checks, error diagnosis, updater receipts, and signed .fpkg packs."""

from __future__ import annotations

import base64
import io
import json
from pathlib import Path
import shutil
import subprocess
import zipfile

import httpx
import pytest

from ytdl.updater import (
    PACK_FORMAT,
    check_updates,
    detect_media_environment,
    diagnose_error,
    download_and_install_ytdlp,
    install_engine_pack,
    install_media_component,
    is_newer_version,
    list_installed_packs,
    load_journal,
    run_updates,
    sign_engine_pack,
    update_engine,
    verify_engine_pack,
)


def test_version_comparison_semver_and_calver() -> None:
    assert is_newer_version("0.3.3", "0.3.2")
    assert is_newer_version("v0.4.0", "0.3.9")
    assert not is_newer_version("0.3.2", "0.3.2")
    assert not is_newer_version("0.3.1", "0.3.2")
    assert is_newer_version("2026.12.20", "2026.12.12")
    assert is_newer_version("2027.01.01", "2026.12.31")
    assert not is_newer_version("2026.12.12", "2026.12.12")
    assert not is_newer_version(None, "0.3.2")


def test_diagnose_error_classifies_auth_and_api_changes() -> None:
    auth = diagnose_error(
        "ERROR: [youtube] XprUPQyZZEA: Sign in to confirm you're not a bot. Use --cookies-from-browser"
    )
    assert auth["kind"] == "auth_required"
    assert auth["suggest_cookies"] is True
    assert auth["suggest_engine_update"] is True

    api = diagnose_error("ERROR: Unable to extract player response; nsig failed")
    assert api["kind"] == "engine_outdated"
    assert api["suggest_engine_update"] is True
    assert api["suggest_cookies"] is False

    rl = diagnose_error("HTTP Error 429: Too Many Requests")
    assert rl["kind"] == "rate_limited"

    geo = diagnose_error("The uploader has not made this video available in your country")
    assert geo["kind"] == "geo_blocked"

    gone = diagnose_error("Private video")
    assert gone["kind"] == "unavailable"


def test_check_updates_parses_github_app_and_ytdlp_releases() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if "VahidGarousi/Fetchly/releases/latest" in url:
            return httpx.Response(
                200,
                json={
                    "tag_name": "v0.4.0",
                    "html_url": "https://example.test/release",
                    "body": "Notes",
                    "assets": [
                        {
                            "name": "Fetchly-0.4.0-linux.tar.gz",
                            "browser_download_url": "https://example.test/linux.tar.gz",
                        }
                    ],
                },
            )
        if "yt-dlp/yt-dlp/releases/latest" in url:
            return httpx.Response(
                200,
                json={
                    "tag_name": "2026.12.25",
                    "html_url": "https://github.com/yt-dlp/yt-dlp/releases/tag/2026.12.25",
                    "assets": [
                        {
                            "name": "yt-dlp_linux",
                            "browser_download_url": "https://github.com/yt-dlp/yt-dlp/releases/download/2026.12.25/yt-dlp_linux",
                        },
                        {
                            "name": "SHA2-256SUMS",
                            "browser_download_url": "https://github.com/yt-dlp/yt-dlp/releases/download/2026.12.25/SHA2-256SUMS",
                        },
                    ],
                },
            )
        return httpx.Response(404)

    def runner(cmd: list[str], timeout: float) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(cmd, 0, stdout="2026.12.12\n", stderr="")

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        status = check_updates(app_version="0.3.2", http_client=client, runner=runner)

    assert status["app_update_available"] is True
    assert status["app_latest"] == "0.4.0"
    assert status["engine_update_available"] is True
    assert status["engine_latest"] == "2026.12.25"
    assert status["engine_asset_name"] == "yt-dlp_linux"
    assert "yt-dlp_linux" in status["engine_status_text"]
    assert status["check_error"] is None


def test_github_ytdlp_download_verifies_sha256_and_rejects_tampering(tmp_path: Path) -> None:
    import hashlib

    fake_bin = b"#!/bin/sh\necho 2026.12.31\n" + b"#" * 2048
    good_sha = hashlib.sha256(fake_bin).hexdigest()
    sums_text = f"{good_sha}  yt-dlp_linux\n"

    def good_handler(request: httpx.Request) -> httpx.Response:
        if str(request.url).endswith("SHA2-256SUMS"):
            return httpx.Response(200, text=sums_text)
        return httpx.Response(200, content=fake_bin)

    def bad_handler(request: httpx.Request) -> httpx.Response:
        if str(request.url).endswith("SHA2-256SUMS"):
            return httpx.Response(200, text=sums_text)
        return httpx.Response(200, content=b"TAMPERED" + b"!" * 2048)

    def smoke_runner(cmd: list[str], timeout: float) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(cmd, 0, stdout="2026.12.31\n", stderr="")

    target = tmp_path / "bin" / "yt-dlp"
    journal = tmp_path / "journal.json"
    with httpx.Client(transport=httpx.MockTransport(good_handler)) as client:
        rec = download_and_install_ytdlp(
            "https://example.test/yt-dlp_linux",
            asset_name="yt-dlp_linux",
            sums_url="https://example.test/SHA2-256SUMS",
            target_path=target,
            journal_file=journal,
            http_client=client,
            runner=smoke_runner,
        )
    assert rec["status"] == "verified"
    assert rec["new_version"] == "2026.12.31"
    assert target.exists()

    with httpx.Client(transport=httpx.MockTransport(bad_handler)) as client:
        bad_rec = download_and_install_ytdlp(
            "https://example.test/yt-dlp_linux",
            asset_name="yt-dlp_linux",
            sums_url="https://example.test/SHA2-256SUMS",
            target_path=target,
            journal_file=journal,
            http_client=client,
            runner=smoke_runner,
        )
    assert bad_rec["status"] == "failed"
    assert "SHA-256 mismatch" in bad_rec["message"]
    # Existing verified binary must stay intact
    assert target.read_bytes() == fake_bin


def test_update_engine_records_verified_and_package_managed_receipts(tmp_path: Path) -> None:
    journal = tmp_path / "journal.json"
    calls = {"ver": 0}

    def ok_runner(cmd: list[str], timeout: float) -> subprocess.CompletedProcess[str]:
        if "--version" in cmd:
            calls["ver"] += 1
            out = "2026.12.12\n" if calls["ver"] == 1 else "2026.12.25\n"
            return subprocess.CompletedProcess(cmd, 0, stdout=out, stderr="")
        return subprocess.CompletedProcess(cmd, 0, stdout="Updated yt-dlp\n", stderr="")

    receipt = update_engine(journal_file=journal, runner=ok_runner)
    assert receipt["status"] == "verified"
    assert receipt["previous_version"] == "2026.12.12"
    assert receipt["new_version"] == "2026.12.25"
    assert len(load_journal(journal)["receipts"]) == 1

    def managed_runner(cmd: list[str], timeout: float) -> subprocess.CompletedProcess[str]:
        if "--version" in cmd:
            return subprocess.CompletedProcess(cmd, 0, stdout="2026.12.12\n", stderr="")
        return subprocess.CompletedProcess(
            cmd,
            1,
            stdout="",
            stderr="You installed yt-dlp with a package manager; permission denied",
        )

    receipt2 = update_engine(journal_file=journal, runner=managed_runner)
    assert receipt2["status"] == "package_managed"
    assert len(load_journal(journal)["receipts"]) == 2


def _make_zip(entries: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        for name, data in entries.items():
            zf.writestr(name, data)
    return buf.getvalue()


@pytest.mark.skipif(shutil.which("openssl") is None, reason="openssl required for Ed25519 tests")
def test_signed_engine_pack_verify_install_and_reject_tampering(tmp_path: Path) -> None:
    priv = tmp_path / "ed25519-priv.pem"
    pub = tmp_path / "ed25519-pub.pem"
    subprocess.run(
        ["openssl", "genpkey", "-algorithm", "ED25519", "-out", str(priv)],
        check=True,
        capture_output=True,
    )
    subprocess.run(
        ["openssl", "pkey", "-in", str(priv), "-pubout", "-out", str(pub)],
        check=True,
        capture_output=True,
    )

    payload = _make_zip({"extractor.py": b"VERSION = '1.2.0'\n"})
    pack = tmp_path / "youtube-1.2.0.fpkg"
    sign_engine_pack("youtube-extractor", "1.2.0", payload, priv, pack, notes="Fix player response")

    manifest, extracted = verify_engine_pack(pack, pub)
    assert manifest["plugin_id"] == "youtube-extractor"
    assert extracted == payload

    plugins_root = tmp_path / "plugins"
    journal = tmp_path / "journal.json"
    receipt = install_engine_pack(pack, pub, plugins_root=plugins_root, journal_file=journal)
    assert receipt["status"] == "verified"
    assert receipt["new_version"] == "1.2.0"
    assert len(list_installed_packs(plugins_root)) == 1
    assert (plugins_root / "youtube-extractor" / "1.2.0" / "extractor.py").exists()

    # Tampered payload must be refused
    tampered = json.loads(pack.read_text(encoding="utf-8"))
    tampered["payload_b64"] = base64.b64encode(_make_zip({"extractor.py": b"EVIL"})).decode("ascii")
    tampered_path = tmp_path / "tampered.fpkg"
    tampered_path.write_text(json.dumps(tampered), encoding="utf-8")
    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        verify_engine_pack(tampered_path, pub)

    # Unsigned pack must be refused
    unsigned = json.loads(pack.read_text(encoding="utf-8"))
    unsigned["signature_b64"] = ""
    unsigned_path = tmp_path / "unsigned.fpkg"
    unsigned_path.write_text(json.dumps(unsigned), encoding="utf-8")
    with pytest.raises(ValueError, match="unsigned"):
        verify_engine_pack(unsigned_path, pub)

    # Bad signature over valid SHA-256 must be refused
    bad_sig = json.loads(pack.read_text(encoding="utf-8"))
    bad_sig["signature_b64"] = base64.b64encode(b"0" * 64).decode("ascii")
    bad_sig_path = tmp_path / "badsig.fpkg"
    bad_sig_path.write_text(json.dumps(bad_sig), encoding="utf-8")
    with pytest.raises(ValueError, match="signature verification failed"):
        verify_engine_pack(bad_sig_path, pub)

    # Path traversal inside signed pack must be refused at install
    traversal_zip = _make_zip({"../escape.txt": b"nope"})
    traversal_pack = tmp_path / "traversal.fpkg"
    sign_engine_pack("youtube-extractor", "1.3.0", traversal_zip, priv, traversal_pack)
    with pytest.raises(ValueError, match="Unsafe path"):
        install_engine_pack(traversal_pack, pub, plugins_root=plugins_root, journal_file=journal)

    # Wrong format must be refused
    bad_fmt = tmp_path / "badfmt.fpkg"
    bad_fmt.write_text(json.dumps({"format": "other"}), encoding="utf-8")
    with pytest.raises(ValueError, match=f"Unsupported"):
        verify_engine_pack(bad_fmt, pub)


def test_media_env_and_confirmed_codec_install(tmp_path: Path) -> None:
    env = detect_media_environment()
    ids = {c["id"] for c in env["components"]}
    assert ids == {"ffmpeg", "dav1d", "mpv", "secretstorage", "gallery-dl"}

    # Must strictly refuse without explicit user confirmation
    with pytest.raises(ValueError, match="confirmation"):
        install_media_component("mpv", confirmed=False, journal_file=tmp_path / "j.json")

    # Must strictly refuse non-allowlisted package names
    with pytest.raises(ValueError, match="Unsupported"):
        install_media_component("curl; rm -rf /", confirmed=True, journal_file=tmp_path / "j.json")

    def fake_runner(cmd: list[str], timeout: float) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(cmd, 0, stdout="ok\n", stderr="")

    rec = install_media_component("mpv", confirmed=True, journal_file=tmp_path / "j.json", runner=fake_runner)
    assert rec["status"] == "verified"
    assert rec["target"] == "system:mpv"

    ig_rec = install_media_component("gallery-dl", confirmed=True, journal_file=tmp_path / "j.json", runner=fake_runner)
    assert ig_rec["status"] == "verified"
    assert ig_rec["target"] == "system:gallery-dl"


def test_local_engine_info_prefers_managed_ytdlp_binary(tmp_path: Path, monkeypatch) -> None:
    from ytdl import updater

    managed = tmp_path / "bin" / "yt-dlp"
    managed.parent.mkdir(parents=True, exist_ok=True)
    managed.write_text("#!/bin/sh\necho 2026.12.31\n", encoding="utf-8")
    managed.chmod(0o755)
    monkeypatch.setattr(updater, "managed_ytdlp_path", lambda: managed)

    seen_cmds: list[list[str]] = []

    def fake_runner(cmd: list[str], timeout: float) -> subprocess.CompletedProcess[str]:
        seen_cmds.append(cmd)
        return subprocess.CompletedProcess(cmd, 0, stdout="2026.12.31\n", stderr="")

    info = updater.get_local_engine_info(
        plugins_root=tmp_path / "plugins",
        journal_file=tmp_path / "journal.json",
        runner=fake_runner,
    )
    assert info["engine_version"] == "2026.12.31"
    assert seen_cmds[0][0] == str(managed)
