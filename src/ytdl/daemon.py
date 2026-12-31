"""Headless NDJSON RPC daemon over a private Unix socket or loopback TCP."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
import json
import os
from pathlib import Path
import re
import socketserver
import threading
import time
from typing import Any

from ytdl.backends import build_backends
from ytdl.config import load_config, resolve_download_stem, save_config
from ytdl.downloader import ResumableDownloader, part_path_for, state_path_for
from ytdl.media import MediaMetadata, SubtitleInput, process_outputs
from ytdl.models import ResolvedStream
from ytdl.paths import resolve_paths
from ytdl.picker import (
    FormatSelection,
    OutputMode,
    describe_selection,
    rank_audio_formats,
    rank_video_formats,
    select_by_preset,
)
from ytdl.playlist import expand_playlist_details, expand_playlist_url, is_playlist_url
from ytdl.post_actions import POWER_ACTIONS, execute_post_action
from ytdl.queue_store import QueuedJob, QueueStore
from ytdl.segmented import ALL_CATEGORIES, BandwidthLimiter, classify_category
from ytdl.subtitles import (
    SubtitleDownloadError,
    download_subtitle_track,
    export_subtitles,
    merge_dual_language_srt,
    select_subtitle_tracks,
)
from ytdl.updater import (
    check_updates,
    detect_browser_profiles,
    detect_media_environment,
    diagnose_error,
    get_local_engine_info,
    install_engine_pack,
    install_media_component,
    normalize_browser_cookie_spec,
    probe_video_codec,
    run_updates,
    update_engine,
)

_ALLOWED_BROWSERS = {"", "chrome", "firefox", "chromium", "brave", "edge", "safari", "opera", "vivaldi"}
_BROWSER_SPEC_RE = re.compile(
    r"^(chrome|firefox|chromium|brave|edge|safari|opera|vivaldi)(\+[a-z0-9]+)?(:[A-Za-z0-9 ._-]+)?$",
    re.IGNORECASE,
)


def default_socket_path() -> Path:
    runtime = os.environ.get("XDG_RUNTIME_DIR")
    if runtime:
        return Path(runtime) / "ytdl.sock"
    return resolve_paths().state_dir / "ytdl.sock"


def default_queue_db_path() -> Path:
    return resolve_paths().state_dir / "queue.db"


class DaemonService:
    """Dispatches NDJSON RPC methods against a persistent ``QueueStore``."""

    def __init__(
        self,
        store: QueueStore,
        *,
        on_shutdown: Callable[[], None] | None = None,
    ) -> None:
        self.store = store
        self._stop_event = threading.Event()
        self._on_shutdown = on_shutdown

    @property
    def should_stop(self) -> bool:
        return self._stop_event.is_set()

    def handle_request(self, request: dict[str, Any]) -> dict[str, Any]:
        req_id = request.get("id")
        method = str(request.get("method") or "")
        params = request.get("params") or {}
        if not isinstance(params, dict):
            return {"id": req_id, "ok": False, "error": "params must be an object"}
        try:
            result = self._dispatch(method, params)
            return {"id": req_id, "ok": True, "result": result}
        except KeyError as exc:
            return {"id": req_id, "ok": False, "error": f"Not found: {exc}"}
        except (ValueError, RuntimeError) as exc:
            msg = str(exc)
            diag = diagnose_error(msg)
            return {
                "id": req_id,
                "ok": False,
                "error": msg,
                "error_kind": diag["kind"],
                "error_hint": diag["hint"],
                "suggest_engine_update": diag["suggest_engine_update"],
                "suggest_cookies": diag["suggest_cookies"],
            }
        except Exception as exc:  # pragma: no cover - safety boundary
            msg = f"Internal error: {exc}"
            diag = diagnose_error(msg)
            return {
                "id": req_id,
                "ok": False,
                "error": msg,
                "error_kind": diag["kind"],
                "error_hint": diag["hint"],
                "suggest_engine_update": diag["suggest_engine_update"],
                "suggest_cookies": diag["suggest_cookies"],
            }

    def _dispatch(self, method: str, params: dict[str, Any]) -> Any:
        if method == "ping":
            return {"status": "ok", "categories": list(ALL_CATEGORIES)}

        if method == "list_categories":
            return list(ALL_CATEGORIES)

        if method == "list_jobs":
            status = str(params["status"]) if params.get("status") else None
            category = str(params["category"]) if params.get("category") else None
            return [j.to_dict() for j in self.store.list_jobs(status=status, category=category)]

        if method == "add_job":
            url = str(params.get("url") or "").strip()
            if not url:
                raise ValueError("url is required")
            cfg = load_config()
            output_dir = str(params.get("output_dir") or cfg.output_dir)
            category = str(params.get("category") or classify_category(url))
            if category not in ALL_CATEGORIES:
                category = "video"
            sub_langs_raw = params.get("sub_langs") or []
            job = self.store.add_job(
                url=url,
                title=str(params.get("title") or ""),
                category=category,
                output_dir=output_dir,
                quality=str(params.get("quality") or cfg.default_quality),
                output_mode=str(params.get("output_mode") or cfg.default_output_mode),
                ranking_profile=str(params.get("ranking_profile") or "compatibility"),
                mp3_bitrate_kbps=int(params.get("mp3_bitrate_kbps") or cfg.default_mp3_bitrate),
                sub_langs=tuple(str(s) for s in sub_langs_raw),
                sub_format=str(params.get("sub_format") or "srt"),
                dual_subs=bool(params.get("dual_subs", False)),
                embed_subs=bool(params.get("embed_subs", False)),
                embed_chapters=bool(params.get("embed_chapters", False)),
                sub_bom=bool(params.get("sub_bom", False)),
                media_id=str(params["media_id"]) if params.get("media_id") else None,
            )
            return job.to_dict()

        if method == "pause_job":
            job_id = str(params.get("job_id") or "")
            return self.store.update_job(job_id, status="paused", speed_bps=0.0).to_dict()

        if method == "resume_job":
            job_id = str(params.get("job_id") or "")
            return self.store.update_job(job_id, status="queued", error=None).to_dict()

        if method == "retry_job":
            job_id = str(params.get("job_id") or "")
            return self.store.update_job(job_id, status="queued", error=None).to_dict()

        if method == "cancel_job":
            job_id = str(params.get("job_id") or "")
            return self.store.update_job(job_id, status="cancelled", speed_bps=0.0).to_dict()

        if method == "remove_job":
            job_id = str(params.get("job_id") or "")
            return {"removed": self.store.remove_job(job_id)}

        if method == "is_archived":
            return {"archived": self.store.is_archived(str(params.get("media_id") or ""))}

        if method == "get_settings":
            return self.store.get_settings()

        if method == "update_settings":
            updates = params.get("settings")
            if not isinstance(updates, dict):
                raise ValueError("settings must be an object")
            return self.store.update_settings(updates)

        if method == "resolve_url":
            url = str(params.get("url") or "").strip()
            if not url:
                raise ValueError("url is required")
            profile = str(params.get("ranking_profile") or "compatibility")
            if profile not in {"quality", "compatibility"}:
                profile = "compatibility"
            cfg = load_config()
            settings = self.store.get_settings()
            proxy_url = str(settings.get("proxy_url") or "").strip() or None
            reg_cfg = replace(cfg.to_registry_config(), proxy_url=proxy_url)
            backend = build_backends(reg_cfg)[0]
            info = backend.resolve(url)
            summary = None
            try:
                sel = select_by_preset(info, "best", profile=profile)  # type: ignore[arg-type]
                s = describe_selection(sel)
                summary = {
                    "estimated_size_bytes": s.estimated_size_bytes,
                    "container": s.container,
                    "video_codec": s.video_codec,
                    "audio_codec": s.audio_codec,
                    "dynamic_range": s.dynamic_range,
                    "audio_language": s.audio_language,
                    "is_original_audio": s.is_original_audio,
                    "compatibility_stars": s.compatibility_stars,
                    "is_lossless_copy": s.is_lossless_copy,
                    "processing_label": s.processing_label,
                }
            except ValueError:
                pass
            return {
                "video_id": info.video_id,
                "title": info.title,
                "url": info.url,
                "platform": info.platform,
                "uploader": info.uploader,
                "duration_seconds": info.duration_seconds,
                "thumbnail_url": info.thumbnail_url,
                "best_summary": summary,
                "images": [
                    {
                        "url": img.url,
                        "ext": img.ext,
                        "width": img.width,
                        "height": img.height,
                        "index": img.index,
                    }
                    for img in info.images
                ],
                "videos": [
                    {
                        "format_id": f.format_id,
                        "ext": f.ext,
                        "kind": f.kind,
                        "resolution": f.resolution_label,
                        "fps": f.fps,
                        "tbr_kbps": f.tbr_kbps,
                        "vcodec_family": f.vcodec_family,
                        "dynamic_range": f.dynamic_range,
                        "is_hdr": f.is_hdr,
                        "filesize": f.filesize,
                        "has_drm": f.has_drm,
                    }
                    for f in rank_video_formats(
                        [x for x in info.formats if x.kind in {"video", "progressive"}],
                        profile=profile,  # type: ignore[arg-type]
                    )
                ],
                "audios": [
                    {
                        "format_id": f.format_id,
                        "ext": f.ext,
                        "acodec_family": f.acodec_family,
                        "abr_kbps": f.abr_kbps,
                        "sample_rate_hz": f.sample_rate_hz,
                        "channels": f.channels,
                        "language": f.language,
                        "is_original_audio": f.is_original_audio,
                        "is_drc": f.is_drc,
                        "filesize": f.filesize,
                    }
                    for f in rank_audio_formats(
                        [x for x in info.formats if x.kind == "audio"],
                        profile=profile,  # type: ignore[arg-type]
                    )
                ],
                "subtitles": [
                    {"lang": t.lang, "name": t.name, "is_auto": t.is_auto}
                    for t in (*info.subtitles, *info.automatic_captions)
                ],
                "chapters_count": len(info.chapters),
                "chapters": [
                    {"start_seconds": c.start_seconds, "end_seconds": c.end_seconds, "title": c.title}
                    for c in info.chapters
                ],
            }

        if method == "expand_playlist":
            url = str(params.get("url") or "").strip()
            if not url:
                raise ValueError("url is required")
            if is_playlist_url(url):
                cfg = load_config()
                settings = self.store.get_settings()
                proxy_url = str(settings.get("proxy_url") or "").strip() or None
                return expand_playlist_details(
                    url,
                    cookies_from_browser=cfg.cookies_from_browser,
                    cookies_file=cfg.cookies_file,
                    proxy_url=proxy_url,
                )
            return {
                "title": "",
                "thumbnail_url": None,
                "urls": [url],
                "items": [{"url": url, "video_id": "", "title": url, "duration_seconds": None, "thumbnail_url": None}],
                "count": 1,
            }

        if method == "get_engine_info":
            cfg = load_config()
            return get_local_engine_info(cookies_from_browser=cfg.cookies_from_browser)

        if method == "check_updates":
            cfg = load_config()
            settings = self.store.get_settings()
            use_proxy = bool(params.get("use_proxy", False))
            proxy_url = str(params.get("proxy_url") or settings.get("proxy_url") or "").strip() if use_proxy else None
            return check_updates(
                cookies_from_browser=cfg.cookies_from_browser,
                app_prerelease=bool(params.get("app_prerelease", False)),
                engine_prerelease=bool(params.get("engine_prerelease", False)),
                check_app=bool(params.get("check_app", True)),
                check_engine=bool(params.get("check_engine", True)),
                check_packs=bool(params.get("check_packs", True)),
                proxy_url=proxy_url or None,
            )

        if method == "run_updates":
            cfg = load_config()
            settings = self.store.get_settings()
            use_proxy = bool(params.get("use_proxy", False))
            proxy_url = str(params.get("proxy_url") or settings.get("proxy_url") or "").strip() if use_proxy else None
            return run_updates(
                check_app=bool(params.get("check_app", True)),
                app_prerelease=bool(params.get("app_prerelease", False)),
                check_engine=bool(params.get("check_engine", True)),
                engine_prerelease=bool(params.get("engine_prerelease", False)),
                check_packs=bool(params.get("check_packs", True)),
                install=bool(params.get("install", False)),
                proxy_url=proxy_url or None,
                cookies_from_browser=cfg.cookies_from_browser,
            )

        if method == "update_engine":
            return update_engine()

        if method == "install_engine_pack":
            pack_path = str(params.get("pack_path") or "").strip()
            pub_key_path = str(params.get("public_key_path") or "").strip()
            if not pack_path or not pub_key_path:
                raise ValueError("pack_path and public_key_path are required")
            return install_engine_pack(Path(pack_path), Path(pub_key_path))

        if method == "list_browser_profiles":
            return detect_browser_profiles()

        if method == "set_browser_cookies":
            browser = str(params.get("browser") or "").strip()
            if browser and not _BROWSER_SPEC_RE.match(browser):
                raise ValueError(f"Unsupported browser for cookies: {browser!r}")
            normalized = normalize_browser_cookie_spec(browser) if browser else ""
            cfg = load_config().with_overrides(cookies_from_browser=normalized)
            save_config(cfg)
            needs_install = None
            if normalized and "+gnomekeyring" in normalized:
                env = detect_media_environment()
                for comp in env.get("components") or []:
                    if isinstance(comp, dict) and comp.get("id") == "secretstorage" and comp.get("can_install"):
                        needs_install = comp
                        break
            return {
                "cookies_from_browser": cfg.cookies_from_browser or "",
                "needs_install": needs_install,
            }

        if method == "check_media_env":
            return detect_media_environment()

        if method == "probe_media_codec":
            path = str(params.get("path") or "").strip()
            if not path:
                raise ValueError("path is required")
            return probe_video_codec(path)

        if method == "install_media_component":
            comp = str(params.get("id") or "").strip()
            confirmed = bool(params.get("confirmed", False))
            return install_media_component(comp, confirmed=confirmed)

        if method == "get_diagnostics":
            from ytdl.issue_reporter import build_github_issue_url, collect_diagnostics

            err_text = str(params.get("error") or "")
            title = str(params.get("title") or "Bug report")
            return {
                **collect_diagnostics(err_text),
                "issue_url": build_github_issue_url(title, error_text=err_text),
            }

        if method == "shutdown_daemon":
            self._stop_event.set()
            if self._on_shutdown is not None:
                self._on_shutdown()
            return {"stopping": True}

        raise ValueError(f"Unknown method: {method!r}")


def _make_handler(service: DaemonService) -> type[socketserver.StreamRequestHandler]:
    class _NDJSONHandler(socketserver.StreamRequestHandler):
        def handle(self) -> None:
            for raw_line in self.rfile:
                line = raw_line.decode("utf-8", errors="replace").strip()
                if not line:
                    continue
                try:
                    payload = json.loads(line)
                    if not isinstance(payload, dict):
                        resp = {"id": None, "ok": False, "error": "request must be a JSON object"}
                    else:
                        resp = service.handle_request(payload)
                except json.JSONDecodeError as exc:
                    resp = {"id": None, "ok": False, "error": f"invalid JSON: {exc}"}
                self.wfile.write((json.dumps(resp) + "\n").encode("utf-8"))
                self.wfile.flush()

    return _NDJSONHandler


if hasattr(socketserver, "UnixStreamServer"):
    class UnixDaemonServer(socketserver.ThreadingMixIn, socketserver.UnixStreamServer):
        daemon_threads = True
        allow_reuse_address = True
else:
    UnixDaemonServer = None  # type: ignore[assignment,misc]


class TcpDaemonServer(socketserver.ThreadingMixIn, socketserver.TCPServer):
    daemon_threads = True
    allow_reuse_address = True


def serve_unix(socket_path: Path, service: DaemonService) -> socketserver.BaseServer:
    """Create and bind a private ``0600`` Unix domain socket daemon server."""
    if UnixDaemonServer is None:
        raise NotImplementedError(
            "Unix domain sockets are not supported on this platform; use --tcp instead."
        )
    socket_path = Path(socket_path)
    socket_path.parent.mkdir(parents=True, exist_ok=True)
    if socket_path.exists():
        socket_path.unlink()
    server = UnixDaemonServer(str(socket_path), _make_handler(service))
    if os.name == "posix":
        os.chmod(socket_path, 0o600)
    return server


def serve_tcp(host: str, port: int, service: DaemonService) -> TcpDaemonServer:
    """Create and bind a TCP NDJSON daemon server (use loopback unless explicitly remote)."""
    return TcpDaemonServer((host, port), _make_handler(service))


def _resolve_job_selection(info: Any, job: QueuedJob) -> FormatSelection:
    mode: OutputMode = (
        job.output_mode
        if job.output_mode in {"merge", "audio_only", "both", "audio_copy"}
        else "merge"
    )  # type: ignore[assignment]
    if job.quality.startswith("fmt:"):
        spec = job.quality[4:]
        vid_id, _, aud_id = spec.partition("+")
        by_id = {f.format_id: f for f in info.formats}
        v_fmt = by_id.get(vid_id) if vid_id else None
        a_fmt = by_id.get(aud_id) if aud_id else None
        if v_fmt is not None and v_fmt.kind == "progressive":
            return FormatSelection(
                output_mode=mode,
                progressive=v_fmt,
                mp3_bitrate_kbps=job.mp3_bitrate_kbps,
                label="Custom",
            )
        if v_fmt is not None or a_fmt is not None:
            return FormatSelection(
                output_mode=mode,
                video=v_fmt if v_fmt and v_fmt.kind == "video" else None,
                audio=a_fmt if a_fmt else (v_fmt if v_fmt and v_fmt.kind == "audio" else None),
                mp3_bitrate_kbps=job.mp3_bitrate_kbps,
                label="Custom",
            )
    profile = job.ranking_profile if job.ranking_profile in {"quality", "compatibility"} else "compatibility"
    preset = "audio-copy" if mode == "audio_copy" else ("mp3" if mode == "audio_only" else job.quality)
    return select_by_preset(
        info,
        preset,
        output_mode=mode,
        mp3_bitrate_kbps=job.mp3_bitrate_kbps,
        profile=profile,  # type: ignore[arg-type]
    )


def _track_already_complete(path: Path) -> bool:
    """Return True if a downloaded stream file finished on disk in an earlier run."""
    return (
        path.is_file()
        and path.stat().st_size > 0
        and not part_path_for(path).exists()
        and not state_path_for(path).exists()
    )


class QueueWorker:
    """Background worker executing queued jobs from ``QueueStore``."""

    def __init__(
        self,
        store: QueueStore,
        *,
        poll_interval: float = 0.5,
        backends_factory: Callable[[Any], list[Any]] | None = None,
        downloader_factory: Callable[..., ResumableDownloader] | None = None,
        post_action_runner: Callable[..., bool] | None = None,
    ) -> None:
        self.store = store
        self.poll_interval = poll_interval
        self._backends_factory = backends_factory or build_backends
        self._downloader_factory = downloader_factory or (
            lambda **kwargs: ResumableDownloader(**kwargs)
        )
        self._post_action_runner = post_action_runner or execute_post_action
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._batch_ran = False
        self._batch_had_failures = False
        self._batch_interrupted = False

    def start(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            return
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=2.0)

    def _is_interrupted(self, job_id: str) -> bool:
        cur = self.store.get_job(job_id)
        return cur is None or cur.status in {"paused", "cancelled"} or self._stop.is_set()

    def _run_queue_post_action(self) -> None:
        if self._stop.is_set() or self._batch_interrupted:
            return
        settings = self.store.get_settings()
        action = str(settings.get("post_action") or "notify")
        if action not in POWER_ACTIONS:
            return
        only_if_ok = bool(settings.get("post_action_only_if_all_succeeded", True))
        self._post_action_runner(
            action,
            has_failures=self._batch_had_failures,
            only_if_all_succeeded=only_if_ok,
            cancel_check=self._stop.is_set,
        )

    def _loop(self) -> None:
        while not self._stop.is_set():
            queued = self.store.list_jobs(status="queued")
            if not queued:
                if self._batch_ran:
                    self._run_queue_post_action()
                    self._batch_ran = False
                    self._batch_had_failures = False
                    self._batch_interrupted = False
                self._stop.wait(self.poll_interval)
                continue
            self._batch_ran = True
            job = queued[-1]  # FIFO: list_jobs is newest-first
            outcome = self._run_job(job)
            if outcome == "failed":
                self._batch_had_failures = True
            elif outcome == "interrupted":
                self._batch_interrupted = True

    def _run_job(self, job: QueuedJob) -> str:
        try:
            self.store.update_job(job.job_id, status="resolving", speed_bps=0.0, error=None)
            cfg = load_config()
            settings = self.store.get_settings()
            proxy_url = str(settings.get("proxy_url") or "").strip() or None
            speed_limit_bps = float(settings.get("speed_limit_bps") or 0.0)
            limiter = BandwidthLimiter(speed_limit_bps)

            reg_cfg = replace(cfg.to_registry_config(), proxy_url=proxy_url)
            backend = self._backends_factory(reg_cfg)[0]
            info = backend.resolve(job.url)
            if self._is_interrupted(job.job_id):
                return "interrupted"

            # Direct image / carousel download path (no ffmpeg muxing needed).
            if info.images and (job.category == "images" or job.quality == "images" or not info.formats):
                stem = resolve_download_stem(Path(job.output_dir), cfg.filename_template, info)
                downloader = self._downloader_factory(proxy_url=proxy_url, limiter=limiter)
                self.store.update_job(
                    job.job_id,
                    title=info.title,
                    category="images",
                    media_id=info.video_id or None,
                    backend_name=backend.name,
                    status="downloading",
                )
                saved_paths: list[str] = []
                total_done = 0
                for idx, img in enumerate(info.images, start=1):
                    if self._is_interrupted(job.job_id):
                        return "interrupted"
                    suffix = f"_{idx:02d}" if len(info.images) > 1 else ""
                    target = Path(f"{stem}{suffix}.{img.ext}")
                    res = downloader.download(
                        url=img.url,
                        target_path=target,
                        headers=dict(img.http_headers),
                        should_stop=lambda: self._is_interrupted(job.job_id),
                    )
                    if res.status == "paused" or self._is_interrupted(job.job_id):
                        return "interrupted"
                    total_done += res.bytes_downloaded
                    saved_paths.append(str(target))
                self.store.update_job(
                    job.job_id,
                    status="completed",
                    downloaded_bytes=total_done,
                    total_bytes=total_done or None,
                    speed_bps=0.0,
                    output_paths=tuple(saved_paths),
                )
                if info.video_id:
                    self.store.mark_archived(info.video_id, title=info.title, source_url=info.url)
                latest_settings = self.store.get_settings()
                if str(latest_settings.get("post_action") or "notify") == "notify":
                    first_img = Path(saved_paths[0]) if saved_paths else None
                    self._post_action_runner(
                        "notify",
                        title="Fetchly",
                        body=f"Completed: {info.title}",
                        open_path=first_img.parent if first_img is not None else Path(job.output_dir),
                        image_path=first_img,
                    )
                return "completed"

            selection = _resolve_job_selection(info, job)
            stem = resolve_download_stem(Path(job.output_dir), cfg.filename_template, info)
            est_total = selection.estimated_size_bytes
            self.store.update_job(
                job.job_id,
                title=info.title,
                media_id=info.video_id or None,
                backend_name=backend.name,
                status="downloading",
                total_bytes=est_total,
            )

            downloader = self._downloader_factory(proxy_url=proxy_url, limiter=limiter)
            downloaded_so_far = 0
            last_report = time.monotonic()
            last_bytes = 0
            last_rate_check = last_report
            ema_speed = 0.0

            def _make_cb(base: int) -> Any:
                nonlocal last_report, last_bytes
                last_report = time.monotonic()
                last_bytes = base

                def _cb(cur: int, total: int | None) -> None:
                    nonlocal last_report, last_bytes, last_rate_check, ema_speed
                    now = time.monotonic()
                    total_done = base + cur
                    dt = now - last_report
                    if dt < 0.25 and (total is None or cur < total):
                        return
                    if dt > 0:
                        inst_speed = max(0.0, (total_done - last_bytes) / dt)
                        ema_speed = (
                            inst_speed
                            if ema_speed <= 0.0
                            else (0.35 * inst_speed + 0.65 * ema_speed)
                        )
                    last_report = now
                    last_bytes = total_done
                    if now - last_rate_check >= 1.0:
                        last_rate_check = now
                        latest_limit = float(
                            self.store.get_settings().get("speed_limit_bps") or 0.0
                        )
                        if latest_limit != limiter.bytes_per_sec:
                            limiter.set_rate(latest_limit)
                    reported_total = est_total
                    if total is not None and (
                        reported_total is None or total_done > reported_total
                    ):
                        reported_total = max(base + total, total_done)
                    self.store.update_job(
                        job.job_id,
                        downloaded_bytes=total_done,
                        total_bytes=reported_total,
                        speed_bps=round(ema_speed, 1),
                    )

                return _cb

            video_path: Path | None = None
            audio_path: Path | None = None
            progressive_path: Path | None = None

            if selection.video is not None:
                video_path = Path(f"{stem}.video.{selection.video.ext}")
                if _track_already_complete(video_path):
                    downloaded_so_far += video_path.stat().st_size
                    self.store.update_job(job.job_id, downloaded_bytes=downloaded_so_far)
                else:
                    res = downloader.download(
                        url=selection.video.url,
                        target_path=video_path,
                        stream_ref=selection.video.to_stream_ref(info.url),
                        headers=dict(selection.video.http_headers),
                        refresh_fn=lambda ref: backend.get_stream_url(info.url, ref.format_id),
                        progress_cb=_make_cb(downloaded_so_far),
                        should_stop=lambda: self._is_interrupted(job.job_id),
                    )
                    if res.status == "paused" or self._is_interrupted(job.job_id):
                        return "interrupted"
                    downloaded_so_far += res.bytes_downloaded

            if selection.audio is not None:
                audio_path = Path(f"{stem}.audio.{selection.audio.ext}")
                if _track_already_complete(audio_path):
                    downloaded_so_far += audio_path.stat().st_size
                    self.store.update_job(job.job_id, downloaded_bytes=downloaded_so_far)
                else:
                    res = downloader.download(
                        url=selection.audio.url,
                        target_path=audio_path,
                        stream_ref=selection.audio.to_stream_ref(info.url),
                        headers=dict(selection.audio.http_headers),
                        refresh_fn=lambda ref: backend.get_stream_url(info.url, ref.format_id),
                        progress_cb=_make_cb(downloaded_so_far),
                        should_stop=lambda: self._is_interrupted(job.job_id),
                    )
                    if res.status == "paused" or self._is_interrupted(job.job_id):
                        return "interrupted"
                    downloaded_so_far += res.bytes_downloaded

            if selection.progressive is not None:
                progressive_path = Path(f"{stem}.{selection.progressive.ext}")
                if _track_already_complete(progressive_path):
                    downloaded_so_far += progressive_path.stat().st_size
                    self.store.update_job(job.job_id, downloaded_bytes=downloaded_so_far)
                else:
                    res = downloader.download(
                        url=selection.progressive.url,
                        target_path=progressive_path,
                        stream_ref=selection.progressive.to_stream_ref(info.url),
                        headers=dict(selection.progressive.http_headers),
                        refresh_fn=lambda ref: backend.get_stream_url(info.url, ref.format_id),
                        progress_cb=_make_cb(downloaded_so_far),
                        should_stop=lambda: self._is_interrupted(job.job_id),
                    )
                    if res.status == "paused" or self._is_interrupted(job.job_id):
                        return "interrupted"
                    downloaded_so_far += res.bytes_downloaded

            self.store.update_job(job.job_id, status="merging", speed_bps=0.0)
            sub_paths: list[Path] = []
            embedded_subs: list[SubtitleInput] = []
            if job.sub_langs and (job.dual_subs or job.embed_subs or job.sub_format):
                selected_tracks, _ = select_subtitle_tracks(info, job.sub_langs)
                fetched_cues: list[tuple[str, list]] = []
                for idx, sel in enumerate(selected_tracks):
                    try:
                        cues = download_subtitle_track(sel, proxy_url=proxy_url)
                    except SubtitleDownloadError:
                        continue
                    fetched_cues.append((sel.track.lang, cues))
                    out_sub = Path(f"{stem}.{sel.track.lang}.{job.sub_format}")
                    export_subtitles(cues, out_sub, fmt=job.sub_format, lang=sel.track.lang, bom=job.sub_bom)  # type: ignore[arg-type]
                    sub_paths.append(out_sub)
                    if job.embed_subs:
                        srt_path = Path(f"{stem}.{sel.track.lang}.srt")
                        if not srt_path.exists():
                            export_subtitles(cues, srt_path, fmt="srt", lang=sel.track.lang, bom=job.sub_bom)
                            sub_paths.append(srt_path)
                        embedded_subs.append(
                            SubtitleInput(path=srt_path, lang=sel.track.lang, title=sel.track.name, is_default=(idx == 0))
                        )
                if job.dual_subs and len(fetched_cues) >= 2:
                    (l1, c1), (l2, c2) = fetched_cues[0], fetched_cues[1]
                    dual_path = Path(f"{stem}.{l1}+{l2}.srt")
                    dual_text = merge_dual_language_srt(c1, c2, primary_lang=l1, secondary_lang=l2)
                    dual_path.write_text(dual_text, encoding="utf-8-sig" if job.sub_bom else "utf-8")
                    sub_paths.append(dual_path)

            outputs = process_outputs(
                output_mode=selection.output_mode,
                output_stem=stem,
                video_path=video_path,
                audio_path=audio_path,
                progressive_path=progressive_path,
                mp3_bitrate_kbps=selection.mp3_bitrate_kbps,
                metadata=MediaMetadata(title=info.title, artist=info.uploader, year=info.upload_year),
                subtitles=embedded_subs,
                chapters=info.chapters if job.embed_chapters else (),
            )
            all_outputs = tuple(str(p) for p in [*outputs, *sub_paths])
            self.store.update_job(
                job.job_id,
                status="completed",
                downloaded_bytes=downloaded_so_far,
                total_bytes=downloaded_so_far or est_total,
                speed_bps=0.0,
                output_paths=all_outputs,
            )
            if info.video_id:
                self.store.mark_archived(info.video_id, title=info.title, source_url=info.url)
            latest_settings = self.store.get_settings()
            action = str(latest_settings.get("post_action") or "notify")
            if action == "notify":
                first_out = Path(all_outputs[0]) if all_outputs else None
                self._post_action_runner(
                    "notify",
                    title="Fetchly",
                    body=f"Completed: {info.title}",
                    open_path=first_out,
                )
            return "completed"
        except Exception as exc:
            if not self._is_interrupted(job.job_id):
                self.store.update_job(job.job_id, status="failed", speed_bps=0.0, error=str(exc))
                latest_settings = self.store.get_settings()
                if str(latest_settings.get("post_action") or "notify") == "notify":
                    self._post_action_runner(
                        "notify",
                        title="Fetchly — Download failed",
                        body=f"{job.title or job.url}: {str(exc)[:180]}",
                        urgency="critical",
                    )
                return "failed"
            return "interrupted"
