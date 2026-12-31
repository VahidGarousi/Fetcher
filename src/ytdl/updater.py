"""Signed engine-pack installer, version checker, updater, and error diagnosis.

Design mirrors algoOps's plugin replacement & security model:
- Authenticity before execution: engine packs (``.fpkg``) carry a manifest,
  SHA-256 digest, and detached Ed25519 signature verified via ``openssl``.
  Unsigned or tampered packs are always refused.
- Honest encryption posture: reports OS keyring availability honestly and never
  stores a plaintext key next to encrypted data.
- Journaled atomic replacement: every engine/pack update records an operation
  receipt in ``update-journal.json`` via atomic temp-file replacement and keeps
  the prior version for rollback if post-install verification fails.
"""

from __future__ import annotations

import base64
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import threading
from typing import Any, Callable
import uuid
import zipfile

import httpx

from ytdl.paths import resolve_paths

APP_VERSION = "1.3.1"
GITHUB_REPO = "VahidGarousi/Fetchly"
YTDLP_GITHUB_REPO = "yt-dlp/yt-dlp"
PACK_FORMAT = "fetchly-pack-v1"
DEFAULT_TIMEOUT_SECONDS = 12.0
_SAFE_ID_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{0,63}$")
_SAFE_VER_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._+-]{0,63}$")
_NUM_PARTS_RE = re.compile(r"\d+")


RunnerFn = Callable[[list[str], float], subprocess.CompletedProcess[str]]


def _default_runner(cmd: list[str], timeout: float) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def plugins_dir() -> Path:
    return resolve_paths().state_dir / "engine-plugins"


def managed_ytdlp_path() -> Path:
    name = "yt-dlp.exe" if os.name == "nt" else "yt-dlp"
    return resolve_paths().state_dir / "bin" / name


def resolve_ytdlp_executable() -> str:
    """Prefer the Fetchly-managed GitHub-downloaded yt-dlp binary if executable."""
    candidate = managed_ytdlp_path()
    if candidate.is_file() and os.access(candidate, os.X_OK):
        return str(candidate)
    return "yt-dlp"


def journal_path() -> Path:
    return resolve_paths().state_dir / "update-journal.json"


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _canonical_manifest_bytes(manifest: dict[str, Any], payload_sha256: str) -> bytes:
    canonical = json.dumps(manifest, sort_keys=True, separators=(",", ":"))
    return f"{canonical}.{payload_sha256}".encode("utf-8")


def parse_version_tuple(version: str | None) -> tuple[int, ...]:
    """Parse semver (``0.3.2``) or CalVer (``2026.12.12``) into numeric parts."""
    if not version:
        return ()
    cleaned = version.strip().lstrip("vV").split("+", 1)[0].split("-", 1)[0]
    parts = [int(p) for p in _NUM_PARTS_RE.findall(cleaned)]
    return tuple(parts)


def is_newer_version(latest: str | None, current: str | None) -> bool:
    """Return ``True`` when ``latest`` is strictly newer than ``current``."""
    a = parse_version_tuple(latest)
    b = parse_version_tuple(current)
    if not a or not b:
        return False
    max_len = max(len(a), len(b))
    a_pad = a + (0,) * (max_len - len(a))
    b_pad = b + (0,) * (max_len - len(b))
    return a_pad > b_pad


def detect_keyring_backend() -> str:
    """Return honest OS secret-store availability (no plaintext-key fallback)."""
    if shutil.which("secret-tool"):
        return "linux-secret-tool"
    if os.name == "nt":
        return "windows-dpapi"
    return "unavailable"


def diagnose_error(message: str) -> dict[str, Any]:
    """Classify a raw extractor/backend error into actionable guidance."""
    text = (message or "").strip()
    lowered = text.lower()
    if "secretstorage not available" in lowered or "cannot decrypt v11 cookies" in lowered:
        return {
            "kind": "auth_required",
            "suggest_cookies": True,
            "suggest_engine_update": True,
            "hint": (
                "yt-dlp couldn't read Chrome's keyring cookies on Linux. "
                "Update yt-dlp from GitHub (Fetchly → Updates) or install "
                "`python-secretstorage`, then try `chrome+gnomekeyring`."
            ),
        }
    if any(
        tok in lowered
        for tok in (
            "sign in to confirm",
            "not a bot",
            "cookies-from-browser",
            "login required",
            "please sign in",
            "members-only",
            "use --cookies",
        )
    ):
        return {
            "kind": "auth_required",
            "suggest_cookies": True,
            "suggest_engine_update": True,
            "hint": (
                "YouTube asked to verify your account. Select your browser cookies "
                "below (legitimate sign-in) or check for an engine update."
            ),
        }
    if any(
        tok in lowered
        for tok in (
            "unable to extract",
            "signature extraction",
            "nsig",
            "player response",
            "failed to extract",
            "http error 403",
            "http error 410",
            "403 forbidden",
            "requested format is not available",
            "extractorerror",
            "keyerror",
            "jsondecodeerror",
        )
    ):
        return {
            "kind": "engine_outdated",
            "suggest_cookies": False,
            "suggest_engine_update": True,
            "hint": (
                "This site may have changed its API. Update the yt-dlp engine "
                "or check for a Fetchly update to fix it."
            ),
        }
    if any(tok in lowered for tok in ("http error 429", "too many requests", "rate limit")):
        return {
            "kind": "rate_limited",
            "suggest_cookies": False,
            "suggest_engine_update": False,
            "hint": "The site temporarily rate-limited requests (HTTP 429). Wait a moment and try again.",
        }
    if any(tok in lowered for tok in ("geo-restricted", "not made this video available in your country")):
        return {
            "kind": "geo_blocked",
            "suggest_cookies": False,
            "suggest_engine_update": False,
            "hint": "This video is restricted in your current region.",
        }
    if any(tok in lowered for tok in ("video unavailable", "private video", "has been removed")):
        return {
            "kind": "unavailable",
            "suggest_cookies": False,
            "suggest_engine_update": False,
            "hint": "This video is private, removed, or unavailable.",
        }
    return {
        "kind": "unknown",
        "suggest_cookies": False,
        "suggest_engine_update": False,
        "hint": "",
    }


def _atomic_write_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.parent / f".{path.name}.{os.getpid()}.{threading.get_ident()}.tmp"
    raw = (json.dumps(data, indent=2, sort_keys=True) + "\n").encode("utf-8")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(raw)
        os.replace(tmp, path)
    finally:
        if tmp.exists():
            tmp.unlink(missing_ok=True)


def load_journal(path: Path | None = None) -> dict[str, Any]:
    target = journal_path() if path is None else Path(path)
    if not target.exists():
        return {"receipts": []}
    try:
        data = json.loads(target.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {"receipts": []}
    except (OSError, ValueError):
        return {"receipts": []}


def record_receipt(receipt: dict[str, Any], path: Path | None = None) -> dict[str, Any]:
    target = journal_path() if path is None else Path(path)
    journal = load_journal(target)
    receipts = list(journal.get("receipts") or [])
    receipts.insert(0, receipt)
    journal["receipts"] = receipts[:25]
    _atomic_write_json(target, journal)
    return receipt


def get_ytdlp_version(
    *, executable: str | None = None, runner: RunnerFn | None = None
) -> str | None:
    exec_fn = _default_runner if runner is None else runner
    resolved_exec = resolve_ytdlp_executable() if executable is None else executable
    try:
        proc = exec_fn([resolved_exec, "--version"], 10.0)
    except (OSError, subprocess.SubprocessError):
        return None
    if proc.returncode != 0:
        return None
    ver = (proc.stdout or "").strip().splitlines()
    return ver[0].strip() if ver else None


def list_installed_packs(root: Path | None = None) -> list[dict[str, Any]]:
    base = plugins_dir() if root is None else Path(root)
    if not base.is_dir():
        return []
    installed: list[dict[str, Any]] = []
    for active_file in sorted(base.glob("*/active.json")):
        try:
            info = json.loads(active_file.read_text(encoding="utf-8"))
            if isinstance(info, dict):
                installed.append(info)
        except (OSError, ValueError):
            continue
    return installed


def get_local_engine_info(
    *,
    cookies_from_browser: str | None = None,
    plugins_root: Path | None = None,
    journal_file: Path | None = None,
    executable: str | None = None,
    runner: RunnerFn | None = None,
) -> dict[str, Any]:
    """Return fast local-only version, keyring, plugin, and receipt status."""
    journal = load_journal(journal_file)
    receipts = journal.get("receipts") or []
    resolved_exec = resolve_ytdlp_executable() if executable is None else executable
    return {
        "app_version": APP_VERSION,
        "engine_version": get_ytdlp_version(executable=resolved_exec, runner=runner),
        "cookies_from_browser": cookies_from_browser or "",
        "keyring_backend": detect_keyring_backend(),
        "pack_verification": "ed25519+sha256",
        "installed_packs": list_installed_packs(plugins_root),
        "last_receipt": receipts[0] if receipts else None,
    }


def _select_platform_asset(assets: list[dict[str, Any]]) -> str | None:
    import sys

    if sys.platform == "darwin":
        suffixes = (".dmg",)
    elif sys.platform.startswith("linux"):
        suffixes = (".deb", ".tar.gz")
    else:
        suffixes = ()
    for suffix in suffixes:
        for asset in assets:
            name = str(asset.get("name") or "").lower()
            if name.endswith(suffix):
                url = asset.get("browser_download_url")
                if isinstance(url, str) and url:
                    return url
    return None


def _select_ytdlp_asset(assets: list[dict[str, Any]]) -> tuple[str | None, str | None, str | None]:
    """Return ``(asset_name, download_url, sha256sums_url)`` for this OS."""
    import platform
    import sys

    machine = platform.machine().lower()
    if os.name == "nt":
        preferred = ("yt-dlp.exe",)
    elif sys.platform == "darwin":
        preferred = ("yt-dlp_macos", "yt-dlp")
    elif "aarch64" in machine or "arm64" in machine:
        preferred = ("yt-dlp_linux_aarch64", "yt-dlp")
    else:
        preferred = ("yt-dlp_linux", "yt-dlp")

    sums_url: str | None = None
    for asset in assets:
        if str(asset.get("name") or "") == "SHA2-256SUMS":
            raw_url = asset.get("browser_download_url")
            if isinstance(raw_url, str) and raw_url:
                sums_url = raw_url
                break

    for target_name in preferred:
        for asset in assets:
            name = str(asset.get("name") or "")
            if name == target_name:
                url = asset.get("browser_download_url")
                if isinstance(url, str) and url:
                    return name, url, sums_url
    return None, None, sums_url


def _fetch_github_release(
    client: httpx.Client,
    repo: str,
    *,
    include_prerelease: bool = False,
) -> dict[str, Any] | None:
    headers = {"Accept": "application/vnd.github+json"}
    if include_prerelease:
        resp = client.get(f"https://api.github.com/repos/{repo}/releases?per_page=10", headers=headers)
        if resp.status_code != 200:
            raise RuntimeError(f"GitHub HTTP {resp.status_code}")
        items = resp.json()
        if isinstance(items, list) and items:
            first = items[0]
            return first if isinstance(first, dict) else None
        return None
    resp = client.get(f"https://api.github.com/repos/{repo}/releases/latest", headers=headers)
    if resp.status_code == 404:
        return None
    if resp.status_code != 200:
        raise RuntimeError(f"GitHub HTTP {resp.status_code}")
    data = resp.json()
    return data if isinstance(data, dict) else None


def _parse_sha256_for_asset(sums_text: str, asset_name: str) -> str | None:
    for line in sums_text.splitlines():
        parts = line.strip().split()
        if len(parts) >= 2 and parts[1].lstrip("*") == asset_name:
            digest = parts[0].lower()
            if re.fullmatch(r"[0-9a-f]{64}", digest):
                return digest
    return None


def _make_http_client(*, timeout: float, proxy_url: str | None = None) -> httpx.Client:
    kwargs: dict[str, Any] = {"timeout": timeout, "follow_redirects": True}
    cleaned = (proxy_url or "").strip()
    if cleaned:
        kwargs["proxy"] = cleaned
    return httpx.Client(**kwargs)


def check_updates(
    *,
    app_version: str = APP_VERSION,
    executable: str | None = None,
    cookies_from_browser: str | None = None,
    plugins_root: Path | None = None,
    journal_file: Path | None = None,
    app_prerelease: bool = False,
    engine_prerelease: bool = False,
    check_app: bool = True,
    check_engine: bool = True,
    check_packs: bool = True,
    proxy_url: str | None = None,
    timeout: float = DEFAULT_TIMEOUT_SECONDS,
    http_client: httpx.Client | None = None,
    runner: RunnerFn | None = None,
) -> dict[str, Any]:
    """Check GitHub Releases for Fetchly app, yt-dlp engine, and signed pack assets."""
    resolved_exec = resolve_ytdlp_executable() if executable is None else executable
    local = get_local_engine_info(
        cookies_from_browser=cookies_from_browser,
        plugins_root=plugins_root,
        journal_file=journal_file,
        executable=resolved_exec,
        runner=runner,
    )
    errors: list[str] = []
    app_latest: str | None = None
    app_release_url = f"https://github.com/{GITHUB_REPO}/releases"
    app_release_notes = ""
    app_download_url: str | None = None
    app_status_text = f"Fetchly v{app_version} — skipped."

    engine_current = local["engine_version"]
    engine_latest: str | None = None
    engine_release_url = f"https://github.com/{YTDLP_GITHUB_REPO}/releases"
    engine_asset_name: str | None = None
    engine_download_url: str | None = None
    engine_sums_url: str | None = None
    engine_status_text = f"yt-dlp {engine_current or 'not found'} — skipped."

    packs_count = len(local["installed_packs"])
    packs_status_text = f"{packs_count} signed pack(s) installed ({local['pack_verification']})."

    owns_client = http_client is None
    client = (
        _make_http_client(timeout=timeout, proxy_url=proxy_url)
        if owns_client
        else http_client
    )
    assert client is not None
    try:
        if check_app:
            try:
                rel = _fetch_github_release(
                    client, GITHUB_REPO, include_prerelease=app_prerelease
                )
                if rel:
                    tag = str(rel.get("tag_name") or "").strip()
                    app_latest = tag.lstrip("vV") if tag else None
                    app_release_url = str(rel.get("html_url") or app_release_url)
                    app_release_notes = str(rel.get("body") or "")[:600]
                    assets = rel.get("assets") if isinstance(rel.get("assets"), list) else []
                    app_download_url = _select_platform_asset(assets)
                    if is_newer_version(app_latest, app_version):
                        app_status_text = f"New version v{app_latest} available on GitHub."
                    else:
                        app_status_text = f"Fetchly v{app_version} already up to date."
                else:
                    app_status_text = f"No published GitHub release found yet (v{app_version})."
            except (httpx.HTTPError, RuntimeError, ValueError) as exc:
                errors.append(f"App check failed: {exc}")
                app_status_text = f"Check failed: {exc}"

        if check_engine:
            try:
                rel = _fetch_github_release(
                    client, YTDLP_GITHUB_REPO, include_prerelease=engine_prerelease
                )
                if rel:
                    tag = str(rel.get("tag_name") or "").strip()
                    engine_latest = tag.lstrip("vV") if tag else None
                    engine_release_url = str(rel.get("html_url") or engine_release_url)
                    assets = rel.get("assets") if isinstance(rel.get("assets"), list) else []
                    engine_asset_name, engine_download_url, engine_sums_url = _select_ytdlp_asset(assets)
                    if is_newer_version(engine_latest, engine_current):
                        engine_status_text = (
                            f"New release {engine_latest} ready: {engine_download_url or engine_release_url}"
                        )
                    else:
                        engine_status_text = f"yt-dlp {engine_current or engine_latest} already up to date."
                else:
                    engine_status_text = "No yt-dlp GitHub release returned."
            except (httpx.HTTPError, RuntimeError, ValueError) as exc:
                errors.append(f"Engine check failed: {exc}")
                engine_status_text = f"Check failed: {exc}"
    finally:
        if owns_client:
            client.close()

    if check_packs:
        packs_status_text = (
            f"{packs_count} signed pack(s) · verified via {local['pack_verification'].upper()}."
        )

    return {
        **local,
        "engine_executable": resolved_exec,
        "checked_at": _utc_now(),
        "app_latest": app_latest,
        "app_update_available": is_newer_version(app_latest, app_version),
        "app_release_url": app_release_url,
        "app_download_url": app_download_url or app_release_url,
        "app_release_notes": app_release_notes,
        "app_status_text": app_status_text,
        "engine_latest": engine_latest,
        "engine_update_available": is_newer_version(engine_latest, engine_current),
        "engine_release_url": engine_release_url,
        "engine_asset_name": engine_asset_name,
        "engine_download_url": engine_download_url or engine_release_url,
        "engine_sums_url": engine_sums_url,
        "engine_status_text": engine_status_text,
        "packs_status_text": packs_status_text,
        "check_error": "; ".join(errors) if errors else None,
    }


def download_and_install_ytdlp(
    download_url: str,
    *,
    asset_name: str | None = None,
    sums_url: str | None = None,
    target_path: Path | None = None,
    proxy_url: str | None = None,
    journal_file: Path | None = None,
    timeout: float = 120.0,
    http_client: httpx.Client | None = None,
    runner: RunnerFn | None = None,
) -> dict[str, Any]:
    """Download ``yt-dlp`` directly from GitHub Releases, verify SHA-256, and install atomically."""
    exec_fn = _default_runner if runner is None else runner
    dest = managed_ytdlp_path() if target_path is None else Path(target_path)
    op_id = str(uuid.uuid4())
    previous = get_ytdlp_version(executable=resolve_ytdlp_executable(), runner=exec_fn)

    owns_client = http_client is None
    client = (
        _make_http_client(timeout=timeout, proxy_url=proxy_url)
        if owns_client
        else http_client
    )
    assert client is not None
    staging: Path | None = None
    backup: Path | None = None
    try:
        expected_sha: str | None = None
        if sums_url and asset_name:
            sums_resp = client.get(sums_url)
            if sums_resp.status_code == 200:
                expected_sha = _parse_sha256_for_asset(sums_resp.text, asset_name)

        resp = client.get(download_url)
        if resp.status_code != 200:
            raise RuntimeError(f"Download failed (HTTP {resp.status_code}): {download_url}")
        payload = resp.content
        if len(payload) < 1024:
            raise RuntimeError("Downloaded engine file is unexpectedly small")
        actual_sha = _sha256_bytes(payload)
        if expected_sha and actual_sha != expected_sha:
            raise RuntimeError("Downloaded yt-dlp SHA-256 mismatch — aborted for safety")

        dest.parent.mkdir(parents=True, exist_ok=True)
        staging = dest.with_suffix(".tmp")
        staging.write_bytes(payload)
        os.chmod(staging, 0o755)

        smoke_ver = get_ytdlp_version(executable=str(staging), runner=exec_fn)
        if not smoke_ver:
            raise RuntimeError("Downloaded yt-dlp failed '--version' smoke check")

        if dest.exists():
            backup = dest.with_suffix(".bak")
            os.replace(dest, backup)
        os.replace(staging, dest)
        staging = None
        if backup and backup.exists():
            backup.unlink(missing_ok=True)
        backup = None

        sha_note = " (SHA-256 verified)" if expected_sha else ""
        return record_receipt(
            {
                "operation_id": op_id,
                "target": "yt-dlp",
                "status": "verified",
                "previous_version": previous,
                "new_version": smoke_ver,
                "sha256": actual_sha,
                "message": f"Updated yt-dlp to {smoke_ver} from GitHub{sha_note}.",
                "completed_at": _utc_now(),
            },
            journal_file,
        )
    except Exception as exc:
        if staging and staging.exists():
            staging.unlink(missing_ok=True)
        if backup and backup.exists() and not dest.exists():
            os.replace(backup, dest)
        return record_receipt(
            {
                "operation_id": op_id,
                "target": "yt-dlp",
                "status": "failed",
                "previous_version": previous,
                "new_version": previous,
                "message": f"GitHub engine update failed: {exc}",
                "completed_at": _utc_now(),
            },
            journal_file,
        )
    finally:
        if owns_client:
            client.close()


def run_updates(
    *,
    check_app: bool = True,
    app_prerelease: bool = False,
    check_engine: bool = True,
    engine_prerelease: bool = False,
    check_packs: bool = True,
    install: bool = False,
    proxy_url: str | None = None,
    cookies_from_browser: str | None = None,
    journal_file: Path | None = None,
    plugins_root: Path | None = None,
    http_client: httpx.Client | None = None,
    runner: RunnerFn | None = None,
) -> dict[str, Any]:
    """Unified v2rayN-style 'Only Check' or 'Check and Update' workflow via GitHub Releases."""
    status = check_updates(
        cookies_from_browser=cookies_from_browser,
        plugins_root=plugins_root,
        journal_file=journal_file,
        app_prerelease=app_prerelease,
        engine_prerelease=engine_prerelease,
        check_app=check_app,
        check_engine=check_engine,
        check_packs=check_packs,
        proxy_url=proxy_url,
        http_client=http_client,
        runner=runner,
    )
    if install and check_engine and status.get("engine_update_available"):
        dl_url = status.get("engine_download_url")
        asset_name = status.get("engine_asset_name")
        if dl_url and asset_name:
            receipt = download_and_install_ytdlp(
                str(dl_url),
                asset_name=str(asset_name),
                sums_url=status.get("engine_sums_url"),
                proxy_url=proxy_url,
                journal_file=journal_file,
                http_client=http_client,
                runner=runner,
            )
            status["last_receipt"] = receipt
            status["engine_status_text"] = receipt["message"]
            if receipt["status"] == "verified":
                status["engine_version"] = receipt.get("new_version")
                status["engine_update_available"] = False
                status["engine_executable"] = resolve_ytdlp_executable()
    return status


def update_engine(
    *,
    executable: str | None = None,
    journal_file: Path | None = None,
    runner: RunnerFn | None = None,
) -> dict[str, Any]:
    """Run a journaled ``yt-dlp -U`` upgrade with pre/post version verification."""
    exec_fn = _default_runner if runner is None else runner
    resolved_exec = resolve_ytdlp_executable() if executable is None else executable
    op_id = str(uuid.uuid4())
    previous = get_ytdlp_version(executable=resolved_exec, runner=exec_fn)

    try:
        proc = exec_fn([resolved_exec, "-U"], 120.0)
    except (OSError, subprocess.SubprocessError) as exc:
        return record_receipt(
            {
                "operation_id": op_id,
                "target": "yt-dlp",
                "status": "failed",
                "previous_version": previous,
                "new_version": previous,
                "message": f"Couldn't launch {resolved_exec} -U: {exc}",
                "completed_at": _utc_now(),
            },
            journal_file,
        )

    combined = ((proc.stdout or "") + "\n" + (proc.stderr or "")).strip()
    after = get_ytdlp_version(executable=resolved_exec, runner=exec_fn)
    lowered = combined.lower()

    if proc.returncode != 0:
        if any(
            tok in lowered
            for tok in ("permission denied", "installed via", "package manager", "pacman", "apt", "brew")
        ):
            status = "package_managed"
            msg = (
                "yt-dlp is managed by your system package manager. "
                "Update it with: sudo pacman -Syu yt-dlp  (or uv tool upgrade yt-dlp)"
            )
        else:
            status = "failed"
            msg = combined.splitlines()[-1] if combined else f"Update exited with code {proc.returncode}"
    elif after is None:
        status = "failed"
        msg = "Updated binary failed version verification."
    else:
        status = "verified"
        if after == previous:
            msg = f"yt-dlp is already up to date ({after})."
        else:
            msg = f"Updated yt-dlp from {previous or 'unknown'} to {after}."

    return record_receipt(
        {
            "operation_id": op_id,
            "target": "yt-dlp",
            "status": status,
            "previous_version": previous,
            "new_version": after,
            "message": msg,
            "completed_at": _utc_now(),
        },
        journal_file,
    )


def verify_engine_pack(
    pack_path: Path,
    public_key_pem: Path,
    *,
    openssl_bin: str = "openssl",
) -> tuple[dict[str, Any], bytes]:
    """Verify a signed ``.fpkg`` bundle's SHA-256 and Ed25519 signature.

    Refuses unsigned, malformed, or tampered bundles before any extraction.
    """
    pack_path = Path(pack_path)
    public_key_pem = Path(public_key_pem)
    if not pack_path.is_file():
        raise ValueError(f"Engine pack not found: {pack_path}")
    if not public_key_pem.is_file():
        raise ValueError(f"Verification public key not found: {public_key_pem}")

    envelope = json.loads(pack_path.read_text(encoding="utf-8"))
    if not isinstance(envelope, dict) or envelope.get("format") != PACK_FORMAT:
        raise ValueError("Unsupported or malformed engine pack format")

    manifest = envelope.get("manifest")
    if not isinstance(manifest, dict):
        raise ValueError("Engine pack is missing manifest")
    plugin_id = str(manifest.get("plugin_id") or "")
    version = str(manifest.get("version") or "")
    expected_sha = str(manifest.get("sha256") or "").lower()
    if not _SAFE_ID_RE.match(plugin_id):
        raise ValueError(f"Invalid plugin_id: {plugin_id!r}")
    if not _SAFE_VER_RE.match(version):
        raise ValueError(f"Invalid plugin version: {version!r}")
    if not re.fullmatch(r"[0-9a-f]{64}", expected_sha):
        raise ValueError("Engine pack manifest has invalid sha256")

    if envelope.get("encrypted"):
        raise ValueError(
            "Encrypted engine packs require an unlocked OS keyring decryption step "
            f"(keyring={detect_keyring_backend()})."
        )

    payload_b64 = envelope.get("payload_b64")
    sig_b64 = envelope.get("signature_b64")
    if not isinstance(payload_b64, str) or not isinstance(sig_b64, str) or not sig_b64.strip():
        raise ValueError("Engine pack is unsigned or missing payload")

    payload = base64.b64decode(payload_b64, validate=True)
    signature = base64.b64decode(sig_b64, validate=True)
    actual_sha = _sha256_bytes(payload)
    if actual_sha != expected_sha:
        raise ValueError("Engine pack payload SHA-256 mismatch (tampered or corrupted)")

    canonical = _canonical_manifest_bytes(manifest, actual_sha)
    with tempfile.TemporaryDirectory(prefix=".fetchly-verify-") as tmpdir:
        tmp = Path(tmpdir)
        msg_file = tmp / "manifest.bin"
        sig_file = tmp / "manifest.sig"
        msg_file.write_bytes(canonical)
        sig_file.write_bytes(signature)
        proc = subprocess.run(
            [
                openssl_bin,
                "pkeyutl",
                "-verify",
                "-pubin",
                "-inkey",
                str(public_key_pem),
                "-rawin",
                "-in",
                str(msg_file),
                "-sigfile",
                str(sig_file),
            ],
            capture_output=True,
            text=True,
            timeout=10.0,
            check=False,
        )
        if proc.returncode != 0:
            raise ValueError("Engine pack signature verification failed")

    return manifest, payload


def _safe_extract_zip(payload: bytes, dest: Path) -> None:
    """Extract a ZIP payload into ``dest``, rejecting path traversal entries."""
    dest_resolved = dest.resolve()
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        for member in archive.infolist():
            member_path = (dest_resolved / member.filename).resolve()
            if not member_path.is_relative_to(dest_resolved):
                raise ValueError(f"Unsafe path in engine pack: {member.filename!r}")
        archive.extractall(dest_resolved)


def install_engine_pack(
    pack_path: Path,
    public_key_pem: Path,
    *,
    plugins_root: Path | None = None,
    journal_file: Path | None = None,
    openssl_bin: str = "openssl",
) -> dict[str, Any]:
    """Verify and atomically install a signed ``.fpkg`` engine plugin pack."""
    op_id = str(uuid.uuid4())
    manifest, payload = verify_engine_pack(pack_path, public_key_pem, openssl_bin=openssl_bin)
    plugin_id = str(manifest["plugin_id"])
    version = str(manifest["version"])
    payload_sha = str(manifest["sha256"])

    base = plugins_dir() if plugins_root is None else Path(plugins_root)
    plugin_home = base / plugin_id
    plugin_home.mkdir(parents=True, exist_ok=True)
    active_file = plugin_home / "active.json"
    previous_version: str | None = None
    if active_file.exists():
        try:
            previous_version = json.loads(active_file.read_text(encoding="utf-8")).get("version")
        except (OSError, ValueError):
            previous_version = None

    target_dir = plugin_home / version
    staging_dir = Path(tempfile.mkdtemp(prefix=f".stage-{version}-", dir=plugin_home))
    backup_dir: Path | None = None
    try:
        _safe_extract_zip(payload, staging_dir)
        (staging_dir / "manifest.json").write_text(
            json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        if target_dir.exists():
            backup_dir = plugin_home / f".backup-{version}-{op_id[:8]}"
            os.replace(target_dir, backup_dir)
        os.replace(staging_dir, target_dir)
        _atomic_write_json(
            active_file,
            {
                "plugin_id": plugin_id,
                "version": version,
                "sha256": payload_sha,
                "installed_at": _utc_now(),
                "path": str(target_dir),
                "previous_version": previous_version,
            },
        )
        if backup_dir and backup_dir.exists():
            shutil.rmtree(backup_dir, ignore_errors=True)
    except Exception:
        if staging_dir.exists():
            shutil.rmtree(staging_dir, ignore_errors=True)
        if backup_dir and backup_dir.exists() and not target_dir.exists():
            os.replace(backup_dir, target_dir)
        raise

    return record_receipt(
        {
            "operation_id": op_id,
            "target": f"plugin:{plugin_id}",
            "status": "verified",
            "previous_version": previous_version,
            "new_version": version,
            "sha256": payload_sha,
            "message": f"Installed signed pack {plugin_id} v{version}.",
            "completed_at": _utc_now(),
        },
        journal_file,
    )


def sign_engine_pack(
    plugin_id: str,
    version: str,
    payload_zip: bytes,
    private_key_pem: Path,
    output_path: Path,
    *,
    notes: str = "",
    openssl_bin: str = "openssl",
) -> Path:
    """Create a signed ``.fpkg`` bundle (developer/CI helper mirroring ``aat-signer``)."""
    if not _SAFE_ID_RE.match(plugin_id):
        raise ValueError(f"Invalid plugin_id: {plugin_id!r}")
    if not _SAFE_VER_RE.match(version):
        raise ValueError(f"Invalid version: {version!r}")
    payload_sha = _sha256_bytes(payload_zip)
    manifest = {
        "plugin_id": plugin_id,
        "version": version,
        "sha256": payload_sha,
        "notes": notes,
        "created_at": _utc_now(),
    }
    canonical = _canonical_manifest_bytes(manifest, payload_sha)
    with tempfile.TemporaryDirectory(prefix=".fetchly-sign-") as tmpdir:
        tmp = Path(tmpdir)
        msg_file = tmp / "manifest.bin"
        sig_file = tmp / "manifest.sig"
        msg_file.write_bytes(canonical)
        proc = subprocess.run(
            [
                openssl_bin,
                "pkeyutl",
                "-sign",
                "-inkey",
                str(private_key_pem),
                "-rawin",
                "-in",
                str(msg_file),
                "-out",
                str(sig_file),
            ],
            capture_output=True,
            text=True,
            timeout=10.0,
            check=False,
        )
        if proc.returncode != 0:
            raise ValueError(f"Signing failed: {proc.stderr.strip()}")
        sig_bytes = sig_file.read_bytes()

    envelope = {
        "format": PACK_FORMAT,
        "encrypted": False,
        "manifest": manifest,
        "payload_b64": base64.b64encode(payload_zip).decode("ascii"),
        "signature_b64": base64.b64encode(sig_bytes).decode("ascii"),
    }
    _atomic_write_json(Path(output_path), envelope)
    return Path(output_path)


_ALLOWED_MEDIA_COMPONENTS = ("mpv", "ffmpeg", "dav1d", "secretstorage", "gallery-dl")


def _python_has_secretstorage() -> bool:
    import importlib.util

    if importlib.util.find_spec("secretstorage") is not None:
        return True
    # Also probe system python3 used by Arch/Ubuntu packaged /usr/bin/yt-dlp
    try:
        proc = _default_runner(["/usr/bin/python3", "-c", "import secretstorage"], 5.0)
        return proc.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def normalize_browser_cookie_spec(browser: str) -> str:
    """Automatically attach ``+gnomekeyring`` on Linux Chromium browsers when available."""
    raw = (browser or "").strip()
    if not raw:
        return ""
    if "+" in raw:
        return raw
    base, sep, rest = raw.partition(":")
    base_low = base.strip().lower()
    if base_low in {"chrome", "chromium", "brave", "edge", "vivaldi", "opera"}:
        if os.name == "posix" and (shutil.which("gnome-keyring-daemon") or shutil.which("secret-tool")):
            return f"{base_low}+gnomekeyring{sep}{rest}"
    return f"{base_low}{sep}{rest}" if not sep else raw


def detect_browser_profiles() -> list[dict[str, str]]:
    """List installed browsers and profile names (never reads cookies or passwords)."""
    home = Path.home()
    candidates = [
        ("chrome", "Chrome", home / ".config/google-chrome"),
        ("chromium", "Chromium", home / ".config/chromium"),
        ("brave", "Brave", home / ".config/BraveSoftware/Brave-Browser"),
        ("edge", "Edge", home / ".config/microsoft-edge"),
    ]
    out: list[dict[str, str]] = []
    if shutil.which("firefox") or (home / ".mozilla/firefox").is_dir():
        out.append({"browser": "firefox", "spec": "firefox", "label": "Firefox"})
    for b_id, b_name, root in candidates:
        if not root.is_dir():
            continue
        prof_dirs = sorted(
            p for p in root.iterdir()
            if p.is_dir() and (p.name == "Default" or p.name.startswith("Profile "))
            and (p / "Cookies").exists()
        )
        if not prof_dirs:
            out.append({"browser": b_id, "spec": normalize_browser_cookie_spec(b_id), "label": b_name})
            continue
        for pdir in prof_dirs:
            display = pdir.name
            prefs = pdir / "Preferences"
            if prefs.is_file():
                try:
                    data = json.loads(prefs.read_text(encoding="utf-8", errors="ignore"))
                    prof_name = (data.get("profile") or {}).get("name")
                    if isinstance(prof_name, str) and prof_name.strip():
                        display = prof_name.strip()
                except (OSError, ValueError):
                    pass
            spec = normalize_browser_cookie_spec(b_id if pdir.name == "Default" else f"{b_id}:{pdir.name}")
            out.append({"browser": b_id, "spec": spec, "label": f"{b_name} · {display}"})
    return out


def _detect_package_manager() -> tuple[str, list[str]]:
    import sys

    if sys.platform == "darwin" and shutil.which("brew"):
        return "brew", ["brew", "install"]
    if shutil.which("pacman"):
        return "pacman", ["pkexec", "pacman", "-S", "--needed", "--noconfirm"]
    if shutil.which("apt-get"):
        return "apt", ["pkexec", "apt-get", "install", "-y"]
    if shutil.which("dnf"):
        return "dnf", ["pkexec", "dnf", "install", "-y"]
    return "unknown", []


def _package_name_for(component: str, manager: str) -> str:
    mapping = {
        "pacman": {
            "mpv": "mpv",
            "ffmpeg": "ffmpeg",
            "dav1d": "dav1d",
            "secretstorage": "python-secretstorage",
        },
        "apt": {
            "mpv": "mpv",
            "ffmpeg": "ffmpeg",
            "dav1d": "libdav1d-dev",
            "secretstorage": "python3-secretstorage",
        },
        "dnf": {
            "mpv": "mpv",
            "ffmpeg": "ffmpeg",
            "dav1d": "libdav1d",
            "secretstorage": "python3-secretstorage",
        },
        "brew": {
            "mpv": "mpv",
            "ffmpeg": "ffmpeg",
            "dav1d": "dav1d",
            "secretstorage": "secretstorage",
        },
    }
    return mapping.get(manager, {}).get(component, component)


def _default_video_player() -> str | None:
    if not shutil.which("xdg-mime"):
        return None
    try:
        proc = _default_runner(["xdg-mime", "query", "default", "video/x-matroska"], 5.0)
        out = (proc.stdout or "").strip()
        return out or None
    except (OSError, subprocess.SubprocessError):
        return None


def _ffmpeg_supports_av1(runner: RunnerFn | None = None) -> bool:
    if not shutil.which("ffmpeg"):
        return False
    exec_fn = _default_runner if runner is None else runner
    try:
        proc = exec_fn(["ffmpeg", "-hide_banner", "-decoders"], 8.0)
        out = (proc.stdout or "").lower()
        return any(tok in out for tok in ("libdav1d", "libaom-av1", " av1 "))
    except (OSError, subprocess.SubprocessError):
        return False


def detect_media_environment(*, runner: RunnerFn | None = None) -> dict[str, Any]:
    """Inspect local playback/codec tools (read-only) and suggest optional installs."""
    manager, prefix = _detect_package_manager()
    default_player = _default_video_player()
    has_ffmpeg = shutil.which("ffmpeg") is not None
    has_mpv = shutil.which("mpv") is not None
    has_av1 = _ffmpeg_supports_av1(runner=runner)
    has_secretstorage = os.name != "posix" or _python_has_secretstorage()
    has_gallery_dl = shutil.which("gallery-dl") is not None

    def _entry(comp_id: str, label: str, installed: bool, reason: str) -> dict[str, Any]:
        pkg = _package_name_for(comp_id, manager)
        cmd = [*prefix, pkg] if prefix else []
        return {
            "id": comp_id,
            "label": label,
            "installed": installed,
            "reason": reason,
            "package_name": pkg,
            "install_command": " ".join(cmd),
            "can_install": bool(cmd) and not installed,
        }

    components = [
        _entry(
            "ffmpeg",
            "FFmpeg (merging & audio)",
            has_ffmpeg,
            "Needed to merge video + audio streams and convert MP3.",
        ),
        _entry(
            "dav1d",
            "AV1 codec (dav1d)",
            has_av1,
            "Decodes modern AV1 videos smoothly.",
        ),
        _entry(
            "mpv",
            "mpv player",
            has_mpv,
            "Reliably plays AV1, VP9, Opus, MKV, and subtitles.",
        ),
        _entry(
            "secretstorage",
            "Keyring cookies (secretstorage)",
            has_secretstorage,
            "Lets yt-dlp read Chrome/Chromium/Brave sign-in cookies from your Linux keyring.",
        ),
        _entry(
            "gallery-dl",
            "Instagram images (gallery-dl)",
            has_gallery_dl,
            "Optional helper for single-photo & mixed-carousel Instagram posts.",
        ),
    ]
    return {
        "package_manager": manager,
        "default_player": default_player or "",
        "av1_supported": has_av1,
        "mpv_installed": has_mpv,
        "ffmpeg_installed": has_ffmpeg,
        "components": components,
    }


def probe_video_codec(file_path: str | Path, *, runner: RunnerFn | None = None) -> dict[str, Any]:
    """Check the primary video codec of a local file to warn about player gaps."""
    target = Path(file_path)
    if not target.is_file() or not shutil.which("ffprobe"):
        return {"codec": "", "needs_warning": False, "suggested_component": "", "reason": ""}
    exec_fn = _default_runner if runner is None else runner
    try:
        proc = exec_fn(
            [
                "ffprobe",
                "-v",
                "error",
                "-select_streams",
                "v:0",
                "-show_entries",
                "stream=codec_name",
                "-of",
                "default=noprint_wrappers=1:nokey=1",
                str(target),
            ],
            8.0,
        )
        codec = (proc.stdout or "").strip().lower().splitlines()[0] if (proc.stdout or "").strip() else ""
    except (OSError, subprocess.SubprocessError):
        return {"codec": "", "needs_warning": False, "suggested_component": "", "reason": ""}

    default_player = (_default_video_player() or "").lower()
    has_mpv = shutil.which("mpv") is not None
    if codec == "av1" and "omaview" in default_player:
        return {
            "codec": codec,
            "needs_warning": True,
            "suggested_component": "mpv",
            "reason": (
                "This video uses AV1, which may show a black screen in omaview. "
                + ("Open it with mpv instead?" if has_mpv else "Install mpv (with your confirmation) to play it cleanly?")
            ),
        }
    return {"codec": codec, "needs_warning": False, "suggested_component": "", "reason": ""}


def install_media_component(
    component_id: str,
    *,
    confirmed: bool = False,
    journal_file: Path | None = None,
    runner: RunnerFn | None = None,
) -> dict[str, Any]:
    """Install an allowlisted media/codec package ONLY after explicit user confirmation."""
    comp = component_id.strip().lower()
    if not confirmed:
        raise ValueError("Explicit user confirmation is required before installing system packages.")
    if comp not in _ALLOWED_MEDIA_COMPONENTS:
        raise ValueError(f"Unsupported media component: {comp!r}")
    manager, prefix = _detect_package_manager()
    if not prefix:
        raise ValueError("No supported package manager found (pacman, apt-get, dnf, or brew).")

    pkg = _package_name_for(comp, manager)
    cmd = [*prefix, pkg]
    op_id = str(uuid.uuid4())
    exec_fn = _default_runner if runner is None else runner
    try:
        proc = exec_fn(cmd, 180.0)
    except (OSError, subprocess.SubprocessError) as exc:
        return record_receipt(
            {
                "operation_id": op_id,
                "target": f"system:{comp}",
                "status": "failed",
                "message": f"Install failed to launch: {exc}",
                "completed_at": _utc_now(),
            },
            journal_file,
        )
    ok = proc.returncode == 0
    return record_receipt(
        {
            "operation_id": op_id,
            "target": f"system:{comp}",
            "status": "verified" if ok else "failed",
            "message": (
                f"Installed {pkg} via {manager}."
                if ok
                else ((proc.stderr or proc.stdout or "").strip().splitlines()[-1] if (proc.stderr or proc.stdout) else f"Cancelled or failed (exit {proc.returncode}).")
            ),
            "completed_at": _utc_now(),
        },
        journal_file,
    )


__all__ = [
    "APP_VERSION",
    "GITHUB_REPO",
    "PACK_FORMAT",
    "YTDLP_GITHUB_REPO",
    "check_updates",
    "detect_browser_profiles",
    "detect_keyring_backend",
    "detect_media_environment",
    "diagnose_error",
    "download_and_install_ytdlp",
    "get_local_engine_info",
    "get_ytdlp_version",
    "install_engine_pack",
    "install_media_component",
    "is_newer_version",
    "list_installed_packs",
    "load_journal",
    "managed_ytdlp_path",
    "normalize_browser_cookie_spec",
    "parse_version_tuple",
    "probe_video_codec",
    "record_receipt",
    "resolve_ytdlp_executable",
    "run_updates",
    "sign_engine_pack",
    "update_engine",
    "verify_engine_pack",
]
