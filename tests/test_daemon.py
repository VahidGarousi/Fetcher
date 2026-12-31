"""End-to-end tests for DaemonService and NDJSON Unix socket server."""

import json
from pathlib import Path
import socket
import stat
import threading

from ytdl.daemon import DaemonService, serve_unix
from ytdl.queue_store import QueueStore


def _rpc(sock_path: Path, req: dict[str, object]) -> dict[str, object]:
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
        s.connect(str(sock_path))
        s.sendall((json.dumps(req) + "\n").encode("utf-8"))
        data = b""
        while not data.endswith(b"\n"):
            chunk = s.recv(4096)
            if not chunk:
                break
            data += chunk
    return json.loads(data.decode("utf-8"))


def test_unix_daemon_lifecycle_and_permissions(tmp_path: Path) -> None:
    store = QueueStore(tmp_path / "queue.db")
    service = DaemonService(store)
    sock_path = tmp_path / "ytdl.sock"
    server = serve_unix(sock_path, service)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        mode = stat.S_IMODE(sock_path.stat().st_mode)
        assert mode == 0o600

        ping = _rpc(sock_path, {"id": 1, "method": "ping"})
        assert ping["ok"] is True

        added = _rpc(
            sock_path,
            {
                "id": 2,
                "method": "add_job",
                "params": {"url": "https://youtube.com/watch?v=abc", "title": "Clip"},
            },
        )
        assert added["ok"] is True
        job_id = added["result"]["job_id"]  # type: ignore[index]

        paused = _rpc(sock_path, {"id": 3, "method": "pause_job", "params": {"job_id": job_id}})
        assert paused["result"]["status"] == "paused"  # type: ignore[index]

        resumed = _rpc(sock_path, {"id": 4, "method": "resume_job", "params": {"job_id": job_id}})
        assert resumed["result"]["status"] == "queued"  # type: ignore[index]

        listed = _rpc(sock_path, {"id": 5, "method": "list_jobs"})
        assert len(listed["result"]) == 1  # type: ignore[arg-type]

        unknown = _rpc(sock_path, {"id": 6, "method": "does_not_exist"})
        assert unknown["ok"] is False

        cancelled = _rpc(sock_path, {"id": 7, "method": "cancel_job", "params": {"job_id": job_id}})
        assert cancelled["result"]["status"] == "cancelled"  # type: ignore[index]

        removed = _rpc(sock_path, {"id": 8, "method": "remove_job", "params": {"job_id": job_id}})
        assert removed["result"]["removed"] is True  # type: ignore[index]
    finally:
        server.shutdown()
        server.server_close()
        store.close()


def test_shutdown_daemon_rpc_invokes_callback(tmp_path: Path) -> None:
    store = QueueStore(tmp_path / "queue.db")
    called: list[bool] = []
    service = DaemonService(store, on_shutdown=lambda: called.append(True))
    try:
        resp = service.handle_request({"id": 1, "method": "shutdown_daemon"})
        assert resp["ok"] is True
        assert resp["result"] == {"stopping": True}
        assert service.should_stop is True
        assert called == [True]
    finally:
        store.close()


def test_resolve_url_returns_chapters_count_and_forwards_proxy(
    tmp_path: Path, monkeypatch
) -> None:
    from ytdl import daemon
    from ytdl.models import Chapter, MediaFormat, VideoInfo

    seen_proxy: list[str | None] = []

    class _StubBackend:
        name = "stub"

        def resolve(self, url: str) -> VideoInfo:
            return VideoInfo(
                video_id="chap123",
                title="Chaptered Video",
                url=url,
                backend_name="stub",
                formats=(
                    MediaFormat(
                        format_id="18",
                        ext="mp4",
                        kind="progressive",
                        url="https://cdn.example/p360.mp4",
                        backend_name="stub",
                        height=360,
                        vcodec="avc1",
                        acodec="mp4a",
                    ),
                ),
                chapters=(
                    Chapter(start_seconds=0.0, end_seconds=10.0, title="Intro"),
                    Chapter(start_seconds=10.0, end_seconds=45.0, title="Main"),
                ),
            )

    def _fake_build(reg_cfg):
        seen_proxy.append(reg_cfg.proxy_url)
        return [_StubBackend()]

    monkeypatch.setattr(daemon, "build_backends", _fake_build)
    store = QueueStore(tmp_path / "queue.db")
    store.update_settings({"proxy_url": "socks5h://127.0.0.1:10808"})
    service = DaemonService(store)
    try:
        resp = service.handle_request(
            {"id": 1, "method": "resolve_url", "params": {"url": "https://youtu.be/chap123"}}
        )
        assert resp["ok"] is True
        result = resp["result"]
        assert result["chapters_count"] == 2
        assert len(result["chapters"]) == 2
        assert seen_proxy == ["socks5h://127.0.0.1:10808"]
    finally:
        store.close()


def test_queue_worker_reports_speed_applies_settings_skips_completed_track_and_runs_post_action(
    tmp_path: Path, monkeypatch
) -> None:
    import httpx
    import time

    from ytdl import daemon
    from ytdl.daemon import QueueWorker
    from ytdl.downloader import ResumableDownloader
    from ytdl.models import MediaFormat, VideoInfo

    video_payload = b"V" * 4096
    audio_payload = b"A" * 2048
    info = VideoInfo(
        video_id="wrk12345678",
        title="Worker Test",
        url="https://youtu.be/wrk12345678",
        backend_name="stub",
        formats=(
            MediaFormat(
                format_id="137",
                ext="mp4",
                kind="video",
                url="https://cdn.example/video.mp4",
                backend_name="stub",
                height=1080,
                vcodec="avc1",
                filesize=len(video_payload),
            ),
            MediaFormat(
                format_id="140",
                ext="m4a",
                kind="audio",
                url="https://cdn.example/audio.m4a",
                backend_name="stub",
                acodec="mp4a",
                abr_kbps=128,
                filesize=len(audio_payload),
            ),
        ),
    )

    seen_proxy: list[str | None] = []
    seen_limit: list[float] = []
    requested_urls: list[str] = []
    recorded_speeds: list[float] = []
    post_actions: list[tuple[str, bool]] = []

    class _StubBackend:
        name = "stub"

        def resolve(self, url: str) -> VideoInfo:
            return info

    def _transport(request: httpx.Request) -> httpx.Response:
        requested_urls.append(str(request.url))
        body = video_payload if "video.mp4" in str(request.url) else audio_payload
        return httpx.Response(
            200,
            content=body,
            headers={"Content-Length": str(len(body))},
        )

    def _backends_factory(reg_cfg):
        seen_proxy.append(reg_cfg.proxy_url)
        return [_StubBackend()]

    def _downloader_factory(*, proxy_url=None, limiter=None):
        seen_proxy.append(proxy_url)
        seen_limit.append(limiter.bytes_per_sec if limiter is not None else 0.0)
        return ResumableDownloader(
            chunk_size=1024,
            limiter=limiter,
            client=httpx.Client(transport=httpx.MockTransport(_transport)),
        )

    def _fake_process_outputs(**kwargs):
        out = Path(f"{kwargs['output_stem']}.mp4")
        out.write_bytes(b"MUXED")
        return [out]

    def _fake_post_action(action, **kwargs):
        post_actions.append((str(action), bool(kwargs.get("has_failures", False))))
        return True

    monkeypatch.setattr(daemon, "process_outputs", _fake_process_outputs)

    store = QueueStore(tmp_path / "queue.db")
    orig_update = store.update_job

    def _spy_update(job_id: str, **fields):
        if "speed_bps" in fields and float(fields["speed_bps"]) > 0.0:
            recorded_speeds.append(float(fields["speed_bps"]))
        return orig_update(job_id, **fields)

    monkeypatch.setattr(store, "update_job", _spy_update)

    store.update_settings(
        {
            "proxy_url": "socks5h://127.0.0.1:10808",
            "speed_limit_bps": 10_000_000,
            "post_action": "suspend",
            "post_action_only_if_all_succeeded": True,
        }
    )

    out_dir = tmp_path / "downloads"
    # Pre-seed completed video track (simulating resume after video already finished).
    pre_dir = out_dir / "Worker Test [wrk12345678]"
    pre_dir.mkdir(parents=True, exist_ok=True)
    pre_video = pre_dir / "Worker Test [wrk12345678].video.mp4"
    pre_video.write_bytes(video_payload)

    job = store.add_job(
        url=info.url,
        title=info.title,
        output_dir=str(out_dir),
        quality="best",
        output_mode="merge",
    )

    worker = QueueWorker(
        store,
        poll_interval=0.05,
        backends_factory=_backends_factory,
        downloader_factory=_downloader_factory,
        post_action_runner=_fake_post_action,
    )
    worker.start()
    try:
        deadline = time.monotonic() + 5.0
        while time.monotonic() < deadline:
            cur = store.get_job(job.job_id)
            if cur is not None and cur.status in {"completed", "failed"} and post_actions:
                break
            time.sleep(0.05)

        final_job = store.get_job(job.job_id)
        assert final_job is not None
        assert final_job.status == "completed", final_job.error
        assert final_job.speed_bps == 0.0
        assert final_job.downloaded_bytes == len(video_payload) + len(audio_payload)
        # Video track was already complete on disk so only audio was fetched!
        assert requested_urls == ["https://cdn.example/audio.m4a"]
        assert recorded_speeds and all(s > 0.0 for s in recorded_speeds)
        assert seen_proxy == ["socks5h://127.0.0.1:10808", "socks5h://127.0.0.1:10808"]
        assert seen_limit == [10_000_000.0]
        assert post_actions == [("suspend", False)]
    finally:
        worker.stop()
        store.close()
