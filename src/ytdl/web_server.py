"""Localhost-only HTTP server powering the ytdl Web Studio."""

from __future__ import annotations

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field, replace
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import shutil
import subprocess
import sys
import threading
import time
from typing import Any
import uuid
import webbrowser

from ytdl.auth import (
    COOKIES_GUIDE_URL,
    YOUTUBE_LOGIN_URL,
    detect_installed_browsers,
    validate_cookies_file,
)
from ytdl.backends import BackendProvider, build_backends
from ytdl.config import UserConfig, load_config, resolve_download_stem, save_config
from ytdl.doctor import has_required_failures, run_doctor
from ytdl.downloader import list_incomplete_states, resume_from_state
from ytdl.errors import AuthRequiredError
from ytdl.history import HistoryStore
from ytdl.media import MediaMetadata, process_outputs
from ytdl.models import MediaFormat, ResolvedStream, VideoInfo
from ytdl.paths import resolve_paths
from ytdl.picker import OutputMode
from ytdl.racer import download_with_fallback, race_backends
from ytdl.web_ui import render_index_html

_BROWSER_COMMANDS: dict[str, tuple[str, ...]] = {
    "firefox": ("firefox",),
    "chrome": ("google-chrome", "google-chrome-stable"),
    "chromium": ("chromium", "chromium-browser"),
    "brave": ("brave", "brave-browser"),
}


def open_in_browser(url: str, preferred_browser: str | None = None) -> bool:
    """Open ``url`` in the requested browser (or default browser)."""
    if preferred_browser:
        key = preferred_browser.strip().lower()
        for binary in _BROWSER_COMMANDS.get(key, (key,)):
            exe = shutil.which(binary)
            if exe is not None:
                try:
                    subprocess.Popen(
                        [exe, url],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        start_new_session=True,
                    )
                    return True
                except OSError:
                    continue
    try:
        return bool(webbrowser.open(url))
    except Exception:
        return False


def open_folder_in_os(folder: Path) -> bool:
    """Open ``folder`` in the system file manager."""
    target = Path(folder)
    target.mkdir(parents=True, exist_ok=True)
    try:
        if sys.platform.startswith("darwin"):
            cmd = ["open", str(target)]
        elif sys.platform.startswith("win"):
            cmd = ["explorer", str(target)]
        else:
            cmd = ["xdg-open", str(target)]
        subprocess.Popen(
            cmd,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        return True
    except OSError:
        return False


def _serialize_format(fmt: MediaFormat) -> dict[str, object]:
    return {
        "format_id": fmt.format_id,
        "ext": fmt.ext,
        "kind": fmt.kind,
        "resolution_label": fmt.resolution_label,
        "codec_label": fmt.codec_label,
        "height": fmt.height,
        "fps": fmt.fps,
        "abr_kbps": fmt.abr_kbps,
        "filesize": fmt.filesize,
        "language": fmt.language,
        "is_drc": fmt.format_id.endswith("-drc"),
    }


def _serialize_video_info(info: VideoInfo, *, backend_name: str, race: list[dict[str, object]]) -> dict[str, object]:
    return {
        "video_id": info.video_id,
        "title": info.title,
        "url": info.url,
        "uploader": info.uploader or "Unknown",
        "duration_seconds": info.duration_seconds,
        "thumbnail_url": info.thumbnail_url,
        "backend_name": backend_name,
        "race": race,
        "video_formats": [_serialize_format(f) for f in info.video_formats],
        "progressive_formats": [_serialize_format(f) for f in info.progressive_formats],
        "audio_formats": [_serialize_format(f) for f in info.audio_formats],
    }


@dataclass
class StreamProgress:
    """Live progress snapshot for a single stream inside a download job."""

    status: str = "idle"  # idle | downloading | done | included | skipped | failed
    downloaded: int = 0
    total: int | None = None
    speed_bps: float = 0.0
    backend: str = ""

    def to_dict(self) -> dict[str, object]:
        pct = (
            min(100.0, (self.downloaded / self.total) * 100.0)
            if self.total and self.total > 0
            else (100.0 if self.status == "done" else 0.0)
        )
        return {
            "status": self.status,
            "downloaded": self.downloaded,
            "total": self.total,
            "percent": round(pct, 1),
            "speed_bps": round(self.speed_bps, 1),
            "backend": self.backend,
        }


@dataclass
class DownloadJob:
    """Background download job tracked by the local web server."""

    job_id: str
    title: str
    url: str
    output_mode: OutputMode
    status: str = "queued"  # queued | downloading | merging | completed | failed
    message: str = "Starting..."
    winner: str = ""
    outputs: list[str] = field(default_factory=list)
    error: str | None = None
    video: StreamProgress = field(default_factory=StreamProgress)
    audio: StreamProgress = field(default_factory=StreamProgress)
    created_at: float = field(default_factory=time.time)
    pause_event: threading.Event = field(default_factory=threading.Event, repr=False)

    def to_dict(self) -> dict[str, object]:
        return {
            "job_id": self.job_id,
            "title": self.title,
            "url": self.url,
            "output_mode": self.output_mode,
            "status": self.status,
            "message": self.message,
            "winner": self.winner,
            "outputs": self.outputs,
            "output_dir": str(Path(self.outputs[0]).parent) if self.outputs else "",
            "error": self.error,
            "video": self.video.to_dict(),
            "audio": self.audio.to_dict(),
            "created_at": self.created_at,
        }


class WebStudioState:
    """Thread-safe application state shared across HTTP handler threads."""

    def __init__(
        self,
        *,
        initial_url: str = "",
        config: UserConfig | None = None,
        config_path: Path | None = None,
        history_path: Path | None = None,
        backends_factory: Callable[[UserConfig], list[BackendProvider]] | None = None,
        download_runner: Callable[..., tuple[Any, str]] | None = None,
    ) -> None:
        self.initial_url = initial_url
        self._config_path = config_path
        self._config = load_config(config_path) if config is None else config
        self._history_path = history_path or (resolve_paths().state_dir / "history.json")
        self._backends_factory = backends_factory or (
            lambda cfg: build_backends(cfg.to_registry_config())
        )
        self._download_runner = download_runner or download_with_fallback
        self._lock = threading.Lock()
        self._video_cache: dict[str, tuple[VideoInfo, list[BackendProvider], str]] = {}
        self._jobs: dict[str, DownloadJob] = {}

    @property
    def config(self) -> UserConfig:
        with self._lock:
            return self._config

    def _history(self) -> HistoryStore:
        return HistoryStore(self._history_path)

    def state_payload(self) -> dict[str, object]:
        cfg = self.config
        incomplete = []
        for state_path, st in list_incomplete_states(cfg.output_dir):
            incomplete.append(
                {
                    "state_path": str(state_path),
                    "file": st.target_path.name,
                    "downloaded": st.downloaded_bytes,
                    "total": st.total_size,
                    "backend": st.stream_ref.backend_name,
                    "status": st.status,
                }
            )
        doctor_results = run_doctor()
        return {
            "initial_url": self.initial_url,
            "config": {
                "output_dir": str(cfg.output_dir),
                "default_mp3_bitrate": cfg.default_mp3_bitrate,
                "default_output_mode": cfg.default_output_mode,
                "cookies_from_browser": cfg.cookies_from_browser,
                "cookies_file_name": Path(cfg.cookies_file).name if cfg.cookies_file else None,
                "has_cookies_file": bool(cfg.cookies_file),
                "cobalt_instances": list(cfg.cobalt_instances),
                "piped_instances": list(cfg.piped_instances),
                "invidious_instances": list(cfg.invidious_instances),
                "no_race": cfg.no_race,
            },
            "browsers": detect_installed_browsers(),
            "youtube_login_url": YOUTUBE_LOGIN_URL,
            "cookies_guide_url": COOKIES_GUIDE_URL,
            "tools_ok": not has_required_failures(doctor_results),
            "tools": [r.to_dict() for r in doctor_results],
            "incomplete": incomplete,
            "history": [e.to_dict() for e in self._history().list_entries()[:50]],
        }

    def fetch_url(self, url: str) -> dict[str, object]:
        cleaned = url.strip()
        if not cleaned:
            raise ValueError("Please paste a YouTube link first.")
        cfg = self.config
        backends = self._backends_factory(cfg)
        active = backends[0]
        race_items: list[dict[str, object]] = []
        if not cfg.no_race and len(backends) > 1:
            report = race_backends(
                backends, cleaned, timeout=cfg.race_timeout, measure_throughput=False
            )
            race_items = [
                {
                    "backend_name": r.backend_name,
                    "available": r.available,
                    "ttfb_ms": round(r.ttfb_ms, 1) if r.ttfb_ms is not None else None,
                    "error": r.error,
                }
                for r in report.results
            ]
            if report.winner is not None:
                for b in backends:
                    if b.name == report.winner.backend_name:
                        active = b
                        break

        info = active.resolve(cleaned)
        with self._lock:
            self._video_cache[cleaned] = (info, backends, active.name)
            self._video_cache[info.url] = (info, backends, active.name)
        return _serialize_video_info(info, backend_name=active.name, race=race_items)

    def start_download(self, payload: dict[str, Any]) -> DownloadJob:
        url = str(payload.get("url") or "").strip()
        video_format_id = payload.get("video_format_id")
        audio_format_id = payload.get("audio_format_id")
        mp3_bitrate = int(payload.get("mp3_bitrate_kbps") or 192)
        mode_raw = str(payload.get("output_mode") or "merge")
        mode: OutputMode = (
            mode_raw if mode_raw in {"merge", "audio_only", "both"} else "merge"  # type: ignore[assignment]
        )

        with self._lock:
            cached = self._video_cache.get(url)
        if cached is None:
            raise ValueError("Please fetch the video formats first.")
        info, backends, winner_name = cached

        selected_video: MediaFormat | None = None
        if video_format_id and video_format_id != "__none__":
            selected_video = next(
                (f for f in info.formats if f.format_id == str(video_format_id)),
                None,
            )
        selected_audio: MediaFormat | None = None
        if audio_format_id:
            selected_audio = next(
                (f for f in info.formats if f.format_id == str(audio_format_id)),
                None,
            )
        if selected_video is None and selected_audio is None:
            raise ValueError("Select at least a video or audio quality.")
        if selected_video is None and mode == "merge":
            mode = "audio_only"

        job = DownloadJob(
            job_id=uuid.uuid4().hex[:10],
            title=info.title,
            url=info.url,
            output_mode=mode,
            status="downloading",
            message="Starting download...",
            winner=winner_name,
        )
        with self._lock:
            self._jobs[job.job_id] = job

        thread = threading.Thread(
            target=self._run_download_job,
            args=(job, info, backends, selected_video, selected_audio, mode, mp3_bitrate),
            daemon=True,
        )
        thread.start()
        return job

    def _run_download_job(
        self,
        job: DownloadJob,
        info: VideoInfo,
        backends: list[BackendProvider],
        selected_video: MediaFormat | None,
        selected_audio: MediaFormat | None,
        mode: OutputMode,
        mp3_bitrate: int,
    ) -> None:
        cfg = self.config
        stem = resolve_download_stem(cfg.output_dir, cfg.filename_template, info)
        metadata = MediaMetadata(title=info.title, artist=info.uploader, year=info.upload_year)
        has_embedded_sound = selected_video is not None and selected_video.kind == "progressive"
        started = time.monotonic()

        video_path: Path | None = None
        audio_path: Path | None = None
        progressive_path: Path | None = None
        total_bytes = 0

        try:
            speed_samples: dict[int, tuple[float, int]] = {}

            def _update_prog(prog: StreamProgress, done: int, total: int | None) -> None:
                now = time.monotonic()
                pid = id(prog)
                prev = speed_samples.get(pid)
                if prev is None:
                    speed_samples[pid] = (now, done)
                    speed = done / max(now - started, 1e-3)
                else:
                    dt = now - prev[0]
                    if dt >= 0.4:
                        speed = max(0.0, (done - prev[1]) / dt)
                        speed_samples[pid] = (now, done)
                    else:
                        speed = prog.speed_bps
                with self._lock:
                    prog.status = "downloading"
                    prog.downloaded = done
                    prog.total = total
                    prog.speed_bps = speed

            def _dl_video() -> tuple[int, str]:
                assert selected_video is not None
                ref = selected_video.to_stream_ref(info.url)
                target = (
                    Path(f"{stem}.{selected_video.ext}")
                    if has_embedded_sound
                    else Path(f"{stem}.video.{selected_video.ext}")
                )
                with self._lock:
                    job.video.status = "downloading"
                    job.video.total = selected_video.filesize
                    job.video.backend = job.winner
                prefetched = ResolvedStream(
                    url=selected_video.url,
                    backend_name=selected_video.backend_name,
                    format_id=selected_video.format_id,
                    ext=selected_video.ext,
                    filesize=selected_video.filesize,
                    headers=dict(selected_video.http_headers),
                )
                res, used = self._download_runner(
                    backends,
                    info.url,
                    target,
                    ref,
                    prefetched_stream=prefetched,
                    measure_throughput=not cfg.no_race,
                    timeout=cfg.race_timeout,
                    should_stop=job.pause_event.is_set,
                    on_fallback=lambda f, n, e: self._set_job_msg(
                        job, f"Fallback: {f} -> {n} ({e})"
                    ),
                    progress_cb=lambda c, t: _update_prog(job.video, c, t),
                )
                with self._lock:
                    job.video.status = "paused" if res.status == "paused" else "done"
                    job.video.downloaded = res.bytes_downloaded
                    job.video.total = res.total_size or res.bytes_downloaded
                    job.video.backend = used
                return res.bytes_downloaded, used

            def _dl_audio() -> tuple[int, str]:
                assert selected_audio is not None
                ref = selected_audio.to_stream_ref(info.url)
                target = Path(f"{stem}.audio.{selected_audio.ext}")
                with self._lock:
                    job.audio.status = "downloading"
                    job.audio.total = selected_audio.filesize
                    job.audio.backend = job.winner
                prefetched = ResolvedStream(
                    url=selected_audio.url,
                    backend_name=selected_audio.backend_name,
                    format_id=selected_audio.format_id,
                    ext=selected_audio.ext,
                    filesize=selected_audio.filesize,
                    headers=dict(selected_audio.http_headers),
                )
                res, used = self._download_runner(
                    backends,
                    info.url,
                    target,
                    ref,
                    prefetched_stream=prefetched,
                    measure_throughput=not cfg.no_race,
                    timeout=cfg.race_timeout,
                    should_stop=job.pause_event.is_set,
                    on_fallback=lambda f, n, e: self._set_job_msg(
                        job, f"Fallback: {f} -> {n} ({e})"
                    ),
                    progress_cb=lambda c, t: _update_prog(job.audio, c, t),
                )
                with self._lock:
                    job.audio.status = "paused" if res.status == "paused" else "done"
                    job.audio.downloaded = res.bytes_downloaded
                    job.audio.total = res.total_size or res.bytes_downloaded
                    job.audio.backend = used
                return res.bytes_downloaded, used

            with ThreadPoolExecutor(max_workers=2) as pool:
                v_future = None
                a_future = None

                if selected_video is not None and (mode != "audio_only" or has_embedded_sound):
                    if has_embedded_sound:
                        progressive_path = Path(f"{stem}.{selected_video.ext}")
                        with self._lock:
                            job.audio.status = "included"
                    else:
                        video_path = Path(f"{stem}.video.{selected_video.ext}")
                    v_future = pool.submit(_dl_video)
                else:
                    with self._lock:
                        job.video.status = "skipped"

                if (
                    not has_embedded_sound
                    and selected_audio is not None
                    and (video_path is not None or mode in {"audio_only", "both"})
                ):
                    audio_path = Path(f"{stem}.audio.{selected_audio.ext}")
                    a_future = pool.submit(_dl_audio)
                elif not has_embedded_sound:
                    with self._lock:
                        job.audio.status = "skipped"

                if v_future is not None:
                    v_bytes, used = v_future.result()
                    total_bytes += v_bytes
                    job.winner = used
                if a_future is not None:
                    a_bytes, used = a_future.result()
                    total_bytes += a_bytes
                    job.winner = used

            if job.pause_event.is_set():
                with self._lock:
                    job.status = "paused"
                    job.message = "Paused — progress saved in .part files. Click Resume anytime (or in History & Resume)."
                return

            with self._lock:
                job.status = "merging"
                job.message = (
                    "Extracting MP3 with ffmpeg..."
                    if mode == "audio_only"
                    else ("Merging video & audio with ffmpeg..." if video_path and audio_path else "Finalizing file...")
                )

            outputs = process_outputs(
                output_mode=mode,
                output_stem=stem,
                video_path=video_path,
                audio_path=audio_path,
                progressive_path=progressive_path,
                mp3_bitrate_kbps=mp3_bitrate,
                metadata=metadata,
            )
            self._history().record(
                source_url=info.url,
                title=info.title,
                output_paths=outputs,
                backend_name=job.winner,
                status="completed",
                bytes_downloaded=total_bytes,
                total_size=total_bytes,
            )
            with self._lock:
                job.status = "completed"
                job.outputs = [str(p) for p in outputs]
                labels = []
                for p in outputs:
                    try:
                        labels.append(str(p.relative_to(cfg.output_dir)))
                    except ValueError:
                        labels.append(p.name)
                job.message = f"Saved {', '.join(labels)}"
        except Exception as exc:
            with self._lock:
                job.status = "failed"
                job.error = str(exc)
                job.message = f"Failed: {exc}"

    def _set_job_msg(self, job: DownloadJob, msg: str) -> None:
        with self._lock:
            job.message = msg

    def list_jobs(self) -> list[dict[str, object]]:
        with self._lock:
            jobs = sorted(self._jobs.values(), key=lambda j: j.created_at, reverse=True)
            return [j.to_dict() for j in jobs[:25]]

    def update_auth(self, payload: dict[str, Any]) -> dict[str, object]:
        cfg = self.config
        if payload.get("clear"):
            cfg = replace(
                cfg,
                cookies_from_browser=None,
                cookies_file=None,
                cobalt_instances=(),
                piped_instances=(),
                invidious_instances=(),
            )
        else:
            if "output_dir" in payload and str(payload["output_dir"]).strip():
                cfg = replace(cfg, output_dir=Path(str(payload["output_dir"]).strip()).expanduser())
            if payload.get("cookies_from_browser"):
                cfg = cfg.with_overrides(
                    cookies_from_browser=str(payload["cookies_from_browser"]).strip(),
                    cookies_file="",
                )
            elif payload.get("cookies_file"):
                resolved = validate_cookies_file(str(payload["cookies_file"]))
                cfg = cfg.with_overrides(cookies_from_browser="", cookies_file=str(resolved))
            if payload.get("api_instance"):
                raw = str(payload["api_instance"]).strip()
                kind = "piped"
                url = raw
                for prefix in ("cobalt:", "piped:", "invidious:"):
                    if raw.lower().startswith(prefix):
                        kind = prefix[:-1]
                        url = raw.split(":", 1)[1].strip()
                        break
                if not url.startswith(("http://", "https://")):
                    raise ValueError("API instance URL must start with http:// or https://")
                if "invidious" in url.lower() and kind == "piped":
                    kind = "invidious"
                elif "cobalt" in url.lower() and kind == "piped":
                    kind = "cobalt"
                if kind == "cobalt":
                    cfg = replace(cfg, cobalt_instances=(*cfg.cobalt_instances, url))
                elif kind == "invidious":
                    cfg = replace(cfg, invidious_instances=(*cfg.invidious_instances, url))
                else:
                    cfg = replace(cfg, piped_instances=(*cfg.piped_instances, url))

        save_config(cfg, self._config_path)
        with self._lock:
            self._config = cfg
        return self.state_payload()

    def pause_job(self, job_id: str) -> dict[str, object]:
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None:
                raise ValueError(f"Job not found: {job_id}")
            job.pause_event.set()
            job.message = "Pausing and saving progress..."
            return job.to_dict()

    def start_resume(self, state_path_text: str) -> DownloadJob:
        state_path = Path(state_path_text)
        if not state_path.exists():
            raise ValueError("Incomplete download state file not found.")
        cfg = self.config
        backends = self._backends_factory(cfg)
        job = DownloadJob(
            job_id=uuid.uuid4().hex[:10],
            title=state_path.name.removesuffix(".ytdl.json"),
            url="",
            output_mode="merge",
            status="downloading",
            message="Resuming download...",
        )
        with self._lock:
            self._jobs[job.job_id] = job

        def _refresh(ref):
            return backends[0].get_stream_url(ref.source_url, ref.format_id)

        def _worker() -> None:
            started = time.monotonic()
            prev: list[tuple[float, int]] = []

            def _prog(done: int, total: int | None) -> None:
                now = time.monotonic()
                if not prev:
                    prev.append((now, done))
                    speed = done / max(now - started, 1e-3)
                else:
                    dt = now - prev[0][0]
                    if dt >= 0.4:
                        speed = max(0.0, (done - prev[0][1]) / dt)
                        prev[0] = (now, done)
                    else:
                        speed = job.video.speed_bps
                with self._lock:
                    job.video.status = "downloading"
                    job.video.downloaded = done
                    job.video.total = total
                    job.video.speed_bps = speed

            try:
                res = resume_from_state(
                    state_path,
                    refresh_fn=_refresh if backends else None,
                    progress_cb=_prog,
                )
                with self._lock:
                    job.status = "completed"
                    job.video.status = "done"
                    job.outputs = [str(res.target_path)]
                    job.message = f"Resumed and saved {res.target_path.name}"
            except Exception as exc:
                with self._lock:
                    job.status = "failed"
                    job.error = str(exc)
                    job.message = f"Resume failed: {exc}"

        threading.Thread(target=_worker, daemon=True).start()
        return job


def _make_handler(studio: WebStudioState) -> type[BaseHTTPRequestHandler]:
    html_bytes = render_index_html().encode("utf-8")

    class StudioHandler(BaseHTTPRequestHandler):
        def _send_json(self, status: int, body: dict[str, object]) -> None:
            data = json.dumps(body).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def _read_json(self) -> dict[str, Any]:
            length = int(self.headers.get("Content-Length") or 0)
            if length <= 0:
                return {}
            raw = self.rfile.read(length)
            data = json.loads(raw.decode("utf-8"))
            return data if isinstance(data, dict) else {}

        def do_GET(self) -> None:  # noqa: N802
            path = self.path.split("?", 1)[0]
            if path == "/" or path == "/index.html":
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(html_bytes)))
                self.send_header("X-Content-Type-Options", "nosniff")
                self.end_headers()
                self.wfile.write(html_bytes)
                return
            if path == "/api/state":
                self._send_json(HTTPStatus.OK, studio.state_payload())
                return
            if path == "/api/jobs":
                self._send_json(HTTPStatus.OK, {"jobs": studio.list_jobs()})
                return
            self._send_json(HTTPStatus.NOT_FOUND, {"error": "Not found"})

        def do_POST(self) -> None:  # noqa: N802
            path = self.path.split("?", 1)[0]
            try:
                body = self._read_json()
                if path == "/api/fetch":
                    data = studio.fetch_url(str(body.get("url") or ""))
                    self._send_json(HTTPStatus.OK, data)
                    return
                if path == "/api/download":
                    job = studio.start_download(body)
                    self._send_json(HTTPStatus.ACCEPTED, {"job": job.to_dict()})
                    return
                if path == "/api/auth":
                    updated = studio.update_auth(body)
                    self._send_json(HTTPStatus.OK, updated)
                    return
                if path == "/api/resume":
                    job = studio.start_resume(str(body.get("state_path") or ""))
                    self._send_json(HTTPStatus.ACCEPTED, {"job": job.to_dict()})
                    return
                if path == "/api/pause":
                    paused = studio.pause_job(str(body.get("job_id") or ""))
                    self._send_json(HTTPStatus.OK, {"job": paused})
                    return
                if path == "/api/open-folder":
                    folder = Path(str(body.get("path") or studio.config.output_dir))
                    opened = open_folder_in_os(folder)
                    self._send_json(HTTPStatus.OK, {"opened": opened, "path": str(folder)})
                    return
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "Not found"})
            except AuthRequiredError as exc:
                self._send_json(
                    HTTPStatus.UNAUTHORIZED,
                    {"auth_required": True, "error": str(exc)},
                )
            except ValueError as exc:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            except Exception as exc:
                self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": str(exc)})

        def log_message(self, format: str, *args: object) -> None:  # noqa: A002
            return

    return StudioHandler


def create_server(
    studio: WebStudioState,
    *,
    host: str = "127.0.0.1",
    port: int = 0,
) -> ThreadingHTTPServer:
    """Create a localhost-only ``ThreadingHTTPServer`` for the Web Studio."""
    return ThreadingHTTPServer((host, port), _make_handler(studio))


def serve_web_ui(
    *,
    initial_url: str = "",
    port: int = 0,
    preferred_browser: str | None = None,
    auto_open: bool = True,
) -> None:
    """Start the local Web Studio, open it in Firefox/Chrome, and serve until Ctrl+C."""
    studio = WebStudioState(initial_url=initial_url)
    server = create_server(studio, host="127.0.0.1", port=port)
    actual_port = server.server_address[1]
    url = f"http://127.0.0.1:{actual_port}"

    print(f"ytdl Web Studio is running at {url}")
    if auto_open:
        target = preferred_browser or "default browser"
        print(f"Opening in {target}... (keep this window open while downloading)")
        open_in_browser(url, preferred_browser=preferred_browser)
    print("Press Ctrl+C to stop.")

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped ytdl Web Studio.")
    finally:
        server.server_close()
