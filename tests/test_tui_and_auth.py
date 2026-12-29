"""Tests for Textual TUI studio, YouTube auth/cookies flow, and markup-safe CLI errors."""

from __future__ import annotations

import asyncio
from pathlib import Path

import pytest
from textual.widgets import Button, Input, OptionList, Static
from typer.testing import CliRunner

from ytdl import cli
from ytdl.auth import detect_installed_browsers, validate_cookies_file
from ytdl.backends import YtDlpBackend
from ytdl.config import UserConfig, load_config, save_config
from ytdl.errors import AuthRequiredError, classify_ytdlp_error
from ytdl.models import MediaFormat, ProbeResult, ResolvedStream, VideoInfo
from ytdl.tui import AuthModal, YtdlApp

runner = CliRunner()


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


def _sample_video() -> VideoInfo:
    return VideoInfo(
        video_id="demo1234567",
        title="Studio Demo",
        url="https://youtu.be/demo1234567",
        uploader="Test Channel",
        duration_seconds=125,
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
                vcodec="avc1.640028",
                filesize=10_000_000,
            ),
            MediaFormat(
                format_id="251",
                ext="webm",
                kind="audio",
                url="https://cdn.example/a160.webm",
                backend_name="stub",
                acodec="opus",
                abr_kbps=160,
                filesize=1_500_000,
                language="en",
            ),
        ),
    )


def test_classify_auth_required_error() -> None:
    err = classify_ytdlp_error(
        "ERROR: [youtube] abc: Sign in to confirm you're not a bot. Use --cookies-from-browser."
    )
    assert isinstance(err, AuthRequiredError)


def test_ytdlp_backend_forwards_cookie_flags(tmp_path: Path) -> None:
    b_browser = YtDlpBackend(cookies_from_browser="firefox")
    cmd_browser = b_browser.build_command("https://youtu.be/abc")
    assert "--cookies-from-browser" in cmd_browser
    assert "firefox" in cmd_browser

    cookie_file = tmp_path / "cookies.txt"
    cookie_file.write_text("# Netscape HTTP Cookie File\n", encoding="utf-8")
    b_file = YtDlpBackend(cookies_file=cookie_file)
    cmd_file = b_file.build_command("https://youtu.be/abc")
    assert "--cookies" in cmd_file
    assert str(cookie_file) in cmd_file


def test_config_persists_cookie_settings(tmp_path: Path) -> None:
    path = tmp_path / "config.toml"
    save_config(UserConfig(cookies_from_browser="brave"), path)
    loaded = load_config(path)
    assert loaded.cookies_from_browser == "brave"


def test_detect_installed_browsers_and_cookie_validation(tmp_path: Path) -> None:
    found = detect_installed_browsers(
        which=lambda name: f"/usr/bin/{name}" if name in {"firefox", "google-chrome"} else None
    )
    assert found == ["firefox", "chrome"]

    with pytest.raises(ValueError, match="not found"):
        validate_cookies_file(str(tmp_path / "missing.txt"))

    valid = tmp_path / "cookies.txt"
    valid.write_text("ok", encoding="utf-8")
    assert validate_cookies_file(str(valid)) == valid


def test_cli_error_preserves_bracketed_youtube_tag(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setenv("YTDL_CONFIG_DIR", str(tmp_path / "cfg"))
    monkeypatch.setenv("YTDL_STATE_DIR", str(tmp_path / "state"))

    def fake_dl(url: str, **kwargs):
        raise AuthRequiredError("ERROR: [youtube] xyz: Sign in to confirm you're not a bot.")

    monkeypatch.setattr(cli, "_download_single_url", fake_dl)
    result = runner.invoke(cli.app, ["download", "https://youtu.be/xyz", "--quality", "best"])
    assert result.exit_code == 1
    assert "[youtube]" in result.stdout
    assert "ytdl auth" in result.stdout


def test_cli_auth_command_saves_and_clears(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setenv("YTDL_CONFIG_DIR", str(tmp_path / "cfg"))
    save_res = runner.invoke(cli.app, ["auth", "--browser", "firefox"])
    assert save_res.exit_code == 0
    assert load_config().cookies_from_browser == "firefox"

    clear_res = runner.invoke(cli.app, ["auth", "--clear"])
    assert clear_res.exit_code == 0
    assert load_config().cookies_from_browser is None


def test_tui_fetch_populates_video_and_audio_side_by_side(tmp_path: Path) -> None:
    async def _run() -> None:
        app = YtdlApp(
            config=UserConfig(output_dir=tmp_path),
            backends_factory=lambda _: [_StubBackend(info=_sample_video())],
        )
        async with app.run_test(size=(110, 36)) as pilot:
            app.query_one("#url-input", Input).value = "https://youtu.be/demo1234567"
            await pilot.click("#fetch-btn")
            await pilot.pause(0.2)

            vlist = app.query_one("#video-list", OptionList)
            alist = app.query_one("#audio-list", OptionList)
            assert vlist.option_count == 2  # 1080p + Audio only
            assert alist.option_count == 4  # MP3 320/192/128 + opus 160k
            assert app.query_one("#download-btn", Button).disabled is False
            meta = str(app.query_one("#video-meta", Static).render())
            assert "Studio Demo" in meta

    asyncio.run(_run())


def test_tui_auth_required_opens_auth_modal(tmp_path: Path) -> None:
    async def _run() -> None:
        app = YtdlApp(
            config=UserConfig(output_dir=tmp_path),
            backends_factory=lambda _: [
                _StubBackend(error=AuthRequiredError("Sign in to confirm you're not a bot."))
            ],
        )
        async with app.run_test(size=(110, 36)) as pilot:
            app.query_one("#url-input", Input).value = "https://youtu.be/demo1234567"
            await pilot.click("#fetch-btn")
            await pilot.pause(0.2)
            assert isinstance(app.screen, AuthModal)

    asyncio.run(_run())


def test_tui_responsive_narrow_mode_and_non_collapsing_pickers(tmp_path: Path) -> None:
    from textual.containers import VerticalScroll

    async def _run() -> None:
        for size in ((80, 24), (100, 28), (120, 32), (180, 28), (180, 45), (220, 40)):
            app = YtdlApp(
                config=UserConfig(output_dir=tmp_path, no_race=True),
                backends_factory=lambda _: [_StubBackend(info=_sample_video())],
            )
            async with app.run_test(size=size) as pilot:
                app.query_one("#url-input", Input).value = "https://youtu.be/demo1234567"
                await pilot.click("#fetch-btn")
                await pilot.pause(0.2)
                expected_narrow = size[0] < 92
                assert app.screen.has_class("narrow") is expected_narrow, f"size={size}"
                scroll = app.query_one("#download-scroll", VerticalScroll)
                if size == (80, 24):
                    assert scroll.allow_vertical_scroll is True
                else:
                    assert scroll.styles.overflow_y == "auto"
                vlist = app.query_one("#video-list", OptionList)
                alist = app.query_one("#audio-list", OptionList)
                assert vlist.size.height >= 4, f"vlist collapsed at {size}: {vlist.size}"
                assert alist.size.height >= 4, f"alist collapsed at {size}: {alist.size}"

    asyncio.run(_run())


def test_tui_resize_from_narrow_to_fullscreen_keeps_rows_visible(tmp_path: Path) -> None:
    async def _run() -> None:
        app = YtdlApp(
            config=UserConfig(output_dir=tmp_path, no_race=True),
            backends_factory=lambda _: [_StubBackend(info=_sample_video())],
        )
        async with app.run_test(size=(80, 24)) as pilot:
            app.query_one("#url-input", Input).value = "https://youtu.be/demo1234567"
            await pilot.click("#fetch-btn")
            await pilot.pause(0.2)
            assert app.screen.has_class("narrow") is True
            await pilot.resize_terminal(180, 45)
            await pilot.pause(0.2)
            assert app.screen.has_class("narrow") is False
            assert app.query_one("#video-list", OptionList).size.height >= 10
            assert app.query_one("#audio-list", OptionList).size.height >= 10

    asyncio.run(_run())


def test_tui_shows_shimmer_while_fetching_then_replaces_with_data(tmp_path: Path) -> None:
    import time

    class _SlowBackend(_StubBackend):
        def resolve(self, url: str) -> VideoInfo:
            time.sleep(0.5)
            return super().resolve(url)

    async def _run() -> None:
        app = YtdlApp(
            config=UserConfig(output_dir=tmp_path, no_race=True),
            backends_factory=lambda _: [_SlowBackend(info=_sample_video())],
        )
        async with app.run_test(size=(120, 32)) as pilot:
            app.query_one("#url-input", Input).value = "https://youtu.be/demo1234567"
            await pilot.click("#fetch-btn")
            await pilot.pause(0.2)
            assert "Fetching" in str(app.query_one("#video-meta", Static).render())
            assert "loading video formats" in str(
                app.query_one("#video-list", OptionList).get_option_at_index(0).prompt
            )
            await pilot.pause(0.6)
            assert "Studio Demo" in str(app.query_one("#video-meta", Static).render())

    asyncio.run(_run())


def test_auth_modal_api_instance_parser_and_bare_url_routing(monkeypatch) -> None:
    from ytdl.tui import _parse_api_instance

    assert _parse_api_instance("https://pipedapi.example") == ("piped", "https://pipedapi.example")
    assert _parse_api_instance("cobalt:https://cobalt.example") == (
        "cobalt",
        "https://cobalt.example",
    )
    assert _parse_api_instance("https://invidious.example") == (
        "invidious",
        "https://invidious.example",
    )
    with pytest.raises(ValueError):
        _parse_api_instance("not-a-url")

    launched: list[str] = []
    monkeypatch.setattr(
        cli, "_launch_web", lambda initial_url="", **kwargs: launched.append(initial_url)
    )
    cli.run(["https://youtu.be/2kkvXR-J45E"])
    assert launched == ["https://youtu.be/2kkvXR-J45E"]


def test_tui_progress_throttle_coalesces_intermediate_updates(tmp_path: Path) -> None:
    app = YtdlApp(config=UserConfig(output_dir=tmp_path))
    emitted: list[tuple[int, int | None]] = []
    app.call_from_thread = lambda fn, *args: emitted.append((args[2], args[3]))  # type: ignore[method-assign]

    app._emit_progress_throttled("video", "video-bar", "video-detail", 10, 1000, 0.0)
    app._emit_progress_throttled("video", "video-bar", "video-detail", 20, 1000, 0.0)
    app._emit_progress_throttled("video", "video-bar", "video-detail", 30, 1000, 0.0)
    app._emit_progress_throttled("video", "video-bar", "video-detail", 1000, 1000, 0.0)

    assert emitted == [(10, 1000), (1000, 1000)]
