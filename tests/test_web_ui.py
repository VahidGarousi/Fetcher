"""End-to-end tests for the localhost-only ytdl Web Studio server & API."""

from __future__ import annotations

from pathlib import Path
import threading
import time

import httpx

from ytdl.config import UserConfig
from ytdl.downloader import DownloadResult
from ytdl.errors import AuthRequiredError
from ytdl.models import MediaFormat, ProbeResult, ResolvedStream, VideoInfo
from ytdl.web_server import WebStudioState, create_server


class _StubBackend:
    def __init__(self, info: VideoInfo | None = None, error: Exception | None = None) -> None:
        self.name = "stub"
        self._info = info
        self._error = error

    def resolve(self, url: str) -> VideoInfo:
        if self._error is not None:
            raise self._error
        assert self._info is not None
        return self._info

    def get_stream_url(self, url: str, format_id: str) -> ResolvedStream:
        raise NotImplementedError

    def probe(self, url: str, stream_ref=None) -> ProbeResult:
        return ProbeResult(backend_name=self.name, available=self._error is None)


def _mixed_video() -> VideoInfo:
    return VideoInfo(
        video_id="web12345678",
        title="Web Studio Demo",
        url="https://youtu.be/web12345678",
        uploader="Tester",
        duration_seconds=120,
        thumbnail_url="https://img.example/thumb.jpg",
        backend_name="stub",
        formats=(
            MediaFormat(
                format_id="137",
                ext="mp4",
                kind="video",
                url="https://cdn.example/v1080.mp4",
                backend_name="stub",
                height=1080,
                fps=30,
                vcodec="avc1",
                filesize=20_000_000,
            ),
            MediaFormat(
                format_id="18",
                ext="mp4",
                kind="progressive",
                url="https://cdn.example/p360.mp4",
                backend_name="stub",
                height=360,
                fps=30,
                vcodec="avc1",
                acodec="mp4a",
                filesize=5_000_000,
            ),
            MediaFormat(
                format_id="140",
                ext="m4a",
                kind="audio",
                url="https://cdn.example/a128.m4a",
                backend_name="stub",
                acodec="mp4a",
                abr_kbps=128,
                filesize=2_000_000,
                language="en",
            ),
        ),
    )


def _serve(studio: WebStudioState):
    server = create_server(studio, host="127.0.0.1", port=0)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, f"http://127.0.0.1:{port}"


def test_index_html_has_themes_filters_and_no_cdn(tmp_path: Path) -> None:
    studio = WebStudioState(
        config=UserConfig(output_dir=tmp_path),
        config_path=tmp_path / "config.toml",
        history_path=tmp_path / "history.json",
    )
    server, base = _serve(studio)
    try:
        res = httpx.get(f"{base}/")
        assert res.status_code == 200
        assert res.headers.get("X-Content-Type-Options") == "nosniff"
        body = res.text
        assert 'data-theme="dark"' in body
        assert "toggleTheme()" in body
        assert "With sound" in body
        assert "Video only" in body
        assert "shimmer" in body
        assert "cdn." not in body.lower()
    finally:
        server.shutdown()
        server.server_close()


def test_state_endpoint_never_leaks_cookie_contents(tmp_path: Path) -> None:
    cookie_file = tmp_path / "cookies.txt"
    cookie_file.write_text("SECRET_COOKIE_TOKEN_XYZ\n", encoding="utf-8")
    studio = WebStudioState(
        config=UserConfig(output_dir=tmp_path, cookies_file=str(cookie_file)),
        config_path=tmp_path / "config.toml",
        history_path=tmp_path / "history.json",
    )
    server, base = _serve(studio)
    try:
        res = httpx.get(f"{base}/api/state")
        assert res.status_code == 200
        assert "SECRET_COOKIE_TOKEN_XYZ" not in res.text
        payload = res.json()
        assert payload["config"]["has_cookies_file"] is True
        assert payload["config"]["cookies_file_name"] == "cookies.txt"
    finally:
        server.shutdown()
        server.server_close()


def test_fetch_returns_401_on_auth_required(tmp_path: Path) -> None:
    studio = WebStudioState(
        config=UserConfig(output_dir=tmp_path, no_race=True),
        config_path=tmp_path / "config.toml",
        history_path=tmp_path / "history.json",
        backends_factory=lambda _: [_StubBackend(error=AuthRequiredError("Sign in required"))],
    )
    server, base = _serve(studio)
    try:
        res = httpx.post(f"{base}/api/fetch", json={"url": "https://youtu.be/abc"})
        assert res.status_code == 401
        assert res.json()["auth_required"] is True
    finally:
        server.shutdown()
        server.server_close()


def test_fetch_and_progressive_download_skips_separate_audio(tmp_path: Path) -> None:
    downloaded_ids: list[str] = []

    def fake_dl(backends, url, target_path, stream_ref, **kwargs):
        downloaded_ids.append(stream_ref.format_id)
        target_path.write_bytes(b"progressive-bytes")
        progress_cb = kwargs.get("progress_cb")
        if progress_cb:
            progress_cb(17, 17)
        return (
            DownloadResult(
                target_path=target_path,
                bytes_downloaded=17,
                total_size=17,
                resumed_from=0,
                refreshed_url=False,
                restarted_from_zero=False,
                status="completed",
            ),
            "stub",
        )

    studio = WebStudioState(
        config=UserConfig(output_dir=tmp_path, no_race=True),
        config_path=tmp_path / "config.toml",
        history_path=tmp_path / "history.json",
        backends_factory=lambda _: [_StubBackend(info=_mixed_video())],
        download_runner=fake_dl,
    )
    server, base = _serve(studio)
    try:
        fetch_res = httpx.post(f"{base}/api/fetch", json={"url": "https://youtu.be/web12345678"})
        assert fetch_res.status_code == 200
        info = fetch_res.json()
        assert len(info["video_formats"]) == 1
        assert len(info["progressive_formats"]) == 1
        assert len(info["audio_formats"]) == 1

        dl_res = httpx.post(
            f"{base}/api/download",
            json={
                "url": info["url"],
                "video_format_id": "18",
                "audio_format_id": "140",
                "output_mode": "merge",
            },
        )
        assert dl_res.status_code == 202

        deadline = time.monotonic() + 5.0
        job = None
        while time.monotonic() < deadline:
            jobs = httpx.get(f"{base}/api/jobs").json()["jobs"]
            if jobs and jobs[0]["status"] in {"completed", "failed"}:
                job = jobs[0]
                break
            time.sleep(0.05)

        assert job is not None
        assert job["status"] == "completed"
        assert downloaded_ids == ["18"]
        assert job["audio"]["status"] == "included"
        expected_dir = tmp_path / "Web Studio Demo [web12345678]"
        expected_file = expected_dir / "Web Studio Demo [web12345678].mp4"
        assert expected_file.exists()
        assert job["output_dir"] == str(expected_dir)
        assert job["outputs"] == [str(expected_file)]
        assert "Web Studio Demo [web12345678]/Web Studio Demo [web12345678].mp4" in job["message"]
    finally:
        server.shutdown()
        server.server_close()


def test_cli_bare_url_routes_to_web_studio(monkeypatch) -> None:
    from ytdl import cli

    called: list[str] = []
    monkeypatch.setattr(cli, "_launch_web", lambda initial_url="", **kwargs: called.append(initial_url))
    cli.run(["https://youtu.be/2kkvXR-J45E"])
    assert called == ["https://youtu.be/2kkvXR-J45E"]


def test_pause_endpoint_sets_pause_event(tmp_path: Path) -> None:
    studio = WebStudioState(
        config=UserConfig(output_dir=tmp_path, no_race=True),
        config_path=tmp_path / "config.toml",
        history_path=tmp_path / "history.json",
    )
    from ytdl.web_server import DownloadJob

    job = DownloadJob(
        job_id="job123",
        title="Test Job",
        url="https://youtu.be/test",
        output_mode="merge",
        status="downloading",
    )
    studio._jobs["job123"] = job
    server, base = _serve(studio)
    try:
        res = httpx.post(f"{base}/api/pause", json={"job_id": "job123"})
        assert res.status_code == 200
        assert job.pause_event.is_set() is True
    finally:
        server.shutdown()
        server.server_close()
