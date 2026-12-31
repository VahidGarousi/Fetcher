"""Tests for TOML config, filename templating, playlists, batch isolation, and CLI wiring."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess

from typer.testing import CliRunner

from ytdl import cli
from ytdl.config import (
    UserConfig,
    load_config,
    render_filename_stem,
    resolve_download_stem,
    sanitize_filename,
    save_config,
)
from ytdl.paths import default_downloads_dir
from ytdl.models import VideoInfo
from ytdl.playlist import BatchItemResult, expand_playlist_details, expand_playlist_url, is_playlist_url, run_batch

runner = CliRunner()


def test_config_roundtrip_and_cli_override(tmp_path: Path) -> None:
    cfg_path = tmp_path / "config.toml"
    saved = UserConfig(
        output_dir=tmp_path / "music",
        filename_template="{uploader} - {title}",
        default_quality="720p",
        default_mp3_bitrate=128,
        default_output_mode="both",
        ytdlp_clients=("default", "ios"),
        cobalt_instances=("https://cobalt.example",),
    )
    save_config(saved, cfg_path)

    loaded = load_config(cfg_path)
    assert loaded.output_dir == tmp_path / "music"
    assert loaded.default_mp3_bitrate == 128
    assert loaded.cobalt_instances == ("https://cobalt.example",)

    overridden = loaded.with_overrides(mp3_bitrate=320)
    assert overridden.default_mp3_bitrate == 320
    assert overridden.output_dir == tmp_path / "music"


def test_filename_sanitization_and_template() -> None:
    info = VideoInfo(
        video_id="abc123",
        title='How/Why: Best *Video*?  <Demo>',
        url="https://youtube.com/watch?v=abc123",
        formats=(),
        backend_name="yt-dlp",
        uploader="Creator",
        upload_year=2026,
    )
    assert sanitize_filename('a/b:c*d?"e') == "a_b_c_d__e"
    stem = render_filename_stem("{title} [{id}]", info)
    assert "/" not in stem
    assert ":" not in stem
    assert stem.endswith("[abc123]")


def test_default_output_dir_and_per_download_folder(tmp_path: Path) -> None:
    assert UserConfig().output_dir == default_downloads_dir()
    info = VideoInfo(
        video_id="vid999",
        title="My Course: Intro",
        url="https://youtube.com/watch?v=vid999",
        formats=(),
        backend_name="yt-dlp",
    )
    stem = resolve_download_stem(tmp_path, "{title} [{id}]", info)
    assert stem.parent.parent == tmp_path
    assert stem.parent.name == "My Course_ Intro [vid999]"
    assert stem.name == "My Course_ Intro [vid999]"
    assert stem.parent.is_dir()


def test_playlist_detection_expansion_and_range() -> None:
    assert is_playlist_url("https://www.youtube.com/playlist?list=PL123")
    assert not is_playlist_url("https://www.youtube.com/watch?v=abc123")

    payload = {
        "entries": [
            {"id": "1", "url": "vid1"},
            {"id": "2", "url": "https://www.youtube.com/watch?v=vid2"},
            {"id": "3", "url": "vid3"},
        ]
    }

    def fake_runner(cmd: list[str]) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(
            args=cmd, returncode=0, stdout=json.dumps(payload), stderr=""
        )

    urls = expand_playlist_url(
        "https://www.youtube.com/playlist?list=PL123",
        start=2,
        end=3,
        runner=fake_runner,
    )
    assert urls == [
        "https://www.youtube.com/watch?v=vid2",
        "https://www.youtube.com/watch?v=vid3",
    ]


def test_expand_playlist_details_returns_thumbnails() -> None:
    payload = {
        "title": "KMP Series",
        "entries": [
            {"id": "vid1", "url": "vid1", "title": "Intro", "duration": 120},
            {
                "id": "vid2",
                "url": "https://www.youtube.com/watch?v=vid2",
                "title": "Deep Dive",
                "thumbnails": [{"url": "https://i.ytimg.com/vi/vid2/hqdefault.jpg"}],
            },
        ],
    }

    def fake_runner(cmd: list[str]) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(args=cmd, returncode=0, stdout=json.dumps(payload), stderr="")

    details = expand_playlist_details("https://www.youtube.com/playlist?list=PL123", runner=fake_runner)
    assert details["title"] == "KMP Series"
    assert details["thumbnail_url"] == "https://i.ytimg.com/vi/vid1/mqdefault.jpg"
    items = details["items"]
    assert isinstance(items, list) and len(items) == 2
    assert items[0]["title"] == "Intro"
    assert items[0]["thumbnail_url"] == "https://i.ytimg.com/vi/vid1/mqdefault.jpg"
    assert items[1]["thumbnail_url"] == "https://i.ytimg.com/vi/vid2/hqdefault.jpg"


def test_run_batch_isolates_failures() -> None:
    def handler(url: str) -> BatchItemResult:
        if "bad" in url:
            raise RuntimeError("boom")
        return BatchItemResult(url=url, ok=True, outputs=(f"{url}.mp4",))

    results = run_batch(["ok1", "bad2", "ok3"], handler)
    assert [r.ok for r in results] == [True, False, True]
    assert results[1].error == "boom"


def test_cli_config_and_history_commands(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setenv("YTDL_CONFIG_DIR", str(tmp_path / "cfg"))
    monkeypatch.setenv("YTDL_STATE_DIR", str(tmp_path / "state"))

    path_res = runner.invoke(cli.app, ["config", "path"])
    assert path_res.exit_code == 0
    assert str(tmp_path / "cfg" / "config.toml") in path_res.stdout

    show_res = runner.invoke(cli.app, ["config", "show"])
    assert show_res.exit_code == 0
    assert json.loads(show_res.stdout)["default_mp3_bitrate"] == 192

    hist_res = runner.invoke(cli.app, ["history", "--json"])
    assert hist_res.exit_code == 0
    assert json.loads(hist_res.stdout) == []


def test_cli_download_json_mode(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setenv("YTDL_CONFIG_DIR", str(tmp_path / "cfg"))
    monkeypatch.setenv("YTDL_STATE_DIR", str(tmp_path / "state"))

    def fake_download(url: str, **kwargs) -> BatchItemResult:
        return BatchItemResult(
            url=url,
            ok=True,
            outputs=(str(tmp_path / "demo.mp4"),),
            backend="yt-dlp",
        )

    monkeypatch.setattr(cli, "_download_single_url", fake_download)
    result = runner.invoke(
        cli.app,
        ["download", "https://www.youtube.com/watch?v=abc123", "--quality", "1080p", "--json"],
    )
    assert result.exit_code == 0
    payload = json.loads(result.stdout)
    assert len(payload) == 1
    assert payload[0]["ok"] is True
    assert payload[0]["backend"] == "yt-dlp"


def test_config_roundtrip_preserves_audio_copy_output_mode(tmp_path: Path) -> None:
    cfg_path = tmp_path / "config.toml"
    save_config(UserConfig(output_dir=tmp_path, default_output_mode="audio_copy"), cfg_path)
    loaded = load_config(cfg_path)
    assert loaded.default_output_mode == "audio_copy"


def test_expand_playlist_url_forwards_cookies_proxy_and_skips_deleted() -> None:
    seen_cmds: list[list[str]] = []
    payload = {
        "entries": [
            {"id": "1", "url": "vid1", "title": "Good Video"},
            {"id": "2", "url": "vid2", "title": "[Deleted video]"},
            {"id": "3", "url": "vid3", "title": "[Private video]"},
            {"id": "4", "url": "vid4", "title": "Second Good"},
        ]
    }

    def fake_runner(cmd: list[str]) -> subprocess.CompletedProcess[str]:
        seen_cmds.append(cmd)
        return subprocess.CompletedProcess(
            args=cmd, returncode=0, stdout=json.dumps(payload), stderr=""
        )

    urls = expand_playlist_url(
        "https://www.youtube.com/playlist?list=PL123",
        cookies_from_browser="firefox",
        proxy_url="socks5h://127.0.0.1:10808",
        runner=fake_runner,
    )
    assert urls == [
        "https://www.youtube.com/watch?v=vid1",
        "https://www.youtube.com/watch?v=vid4",
    ]
    assert "--cookies-from-browser" in seen_cmds[0]
    assert "firefox" in seen_cmds[0]
    assert "--proxy" in seen_cmds[0]
    assert "socks5h://127.0.0.1:10808" in seen_cmds[0]
