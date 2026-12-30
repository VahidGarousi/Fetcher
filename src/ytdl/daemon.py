"""Headless NDJSON RPC daemon over a private Unix socket or loopback TCP."""

from __future__ import annotations

import json
import os
from pathlib import Path
import socketserver
import threading
from typing import Any

from ytdl.backends import build_backends
from ytdl.config import load_config
from ytdl.paths import resolve_paths
from ytdl.picker import describe_selection, rank_audio_formats, rank_video_formats, select_by_preset
from ytdl.playlist import expand_playlist_url, is_playlist_url
from ytdl.queue_store import QueueStore
from ytdl.segmented import ALL_CATEGORIES, classify_category


def default_socket_path() -> Path:
    runtime = os.environ.get("XDG_RUNTIME_DIR")
    if runtime:
        return Path(runtime) / "ytdl.sock"
    return resolve_paths().state_dir / "ytdl.sock"


def default_queue_db_path() -> Path:
    return resolve_paths().state_dir / "queue.db"


class DaemonService:
    """Dispatches NDJSON RPC methods against a persistent ``QueueStore``."""

    def __init__(self, store: QueueStore) -> None:
        self.store = store
        self._stop_event = threading.Event()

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
            return {"id": req_id, "ok": False, "error": str(exc)}
        except Exception as exc:  # pragma: no cover - safety boundary
            return {"id": req_id, "ok": False, "error": f"Internal error: {exc}"}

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
            if category == "other":
                category = "video"
            sub_langs_raw = params.get("sub_langs") or []
            job = self.store.add_job(
                url=url,
                title=str(params.get("title") or ""),
                category=category,
                output_dir=output_dir,
                quality=str(params.get("quality") or cfg.default_quality),
                output_mode=str(params.get("output_mode") or cfg.default_output_mode),
                ranking_profile=str(params.get("ranking_profile") or "quality"),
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
            profile = str(params.get("ranking_profile") or "quality")
            if profile not in {"quality", "compatibility"}:
                profile = "quality"
            cfg = load_config()
            backend = build_backends(cfg.to_registry_config())[0]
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
                "uploader": info.uploader,
                "duration_seconds": info.duration_seconds,
                "thumbnail_url": info.thumbnail_url,
                "best_summary": summary,
                "videos": [
                    {
                        "format_id": f.format_id,
                        "ext": f.ext,
                        "kind": f.kind,
                        "resolution": f.resolution_label,
                        "vcodec_family": f.vcodec_family,
                        "dynamic_range": f.dynamic_range,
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
                "chapters": [
                    {"start_seconds": c.start_seconds, "end_seconds": c.end_seconds, "title": c.title}
                    for c in info.chapters
                ],
            }

        if method == "expand_playlist":
            url = str(params.get("url") or "").strip()
            if not url:
                raise ValueError("url is required")
            items = expand_playlist_url(url) if is_playlist_url(url) else [url]
            return {"urls": items, "count": len(items)}

        if method == "shutdown_daemon":
            self._stop_event.set()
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


class UnixDaemonServer(socketserver.ThreadingMixIn, socketserver.UnixStreamServer):
    daemon_threads = True
    allow_reuse_address = True


class TcpDaemonServer(socketserver.ThreadingMixIn, socketserver.TCPServer):
    daemon_threads = True
    allow_reuse_address = True


def serve_unix(socket_path: Path, service: DaemonService) -> UnixDaemonServer:
    """Create and bind a private ``0600`` Unix domain socket daemon server."""
    socket_path = Path(socket_path)
    socket_path.parent.mkdir(parents=True, exist_ok=True)
    if socket_path.exists():
        socket_path.unlink()
    server = UnixDaemonServer(str(socket_path), _make_handler(service))
    os.chmod(socket_path, 0o600)
    return server


def serve_tcp(host: str, port: int, service: DaemonService) -> TcpDaemonServer:
    """Create and bind a TCP NDJSON daemon server (use loopback unless explicitly remote)."""
    return TcpDaemonServer((host, port), _make_handler(service))
