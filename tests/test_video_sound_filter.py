"""Tests for video sound filtering and auto-skipping redundant audio downloads."""

from __future__ import annotations

import asyncio
from pathlib import Path

from textual.widgets import Input, OptionList, Static

from ytdl.config import UserConfig
from ytdl.models import MediaFormat, ProbeResult, ResolvedStream, VideoInfo
from ytdl.picker import filter_video_formats
from ytdl.tui import YtdlApp


def _mixed_video() -> VideoInfo:
    return VideoInfo(
        video_id="mix12345678",
        title="Mixed Streams Video",
        url="https://youtu.be/mix12345678",
        uploader="Tester",
        duration_seconds=90,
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
                filesize=50_000_000,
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
                filesize=10_000_000,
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
            ),
        ),
    )


class _StubBackend:
    def __init__(self, info: VideoInfo) -> None:
        self.name = "stub"
        self._info = info

    def resolve(self, url: str) -> VideoInfo:
        return self._info

    def get_stream_url(self, url: str, format_id: str) -> ResolvedStream:
        raise NotImplementedError

    def probe(self, url: str, stream_ref=None) -> ProbeResult:
        return ProbeResult(backend_name=self.name, available=True)


def test_filter_video_formats_separates_sound_and_silent() -> None:
    info = _mixed_video()
    assert [f.format_id for f in filter_video_formats(info, "all")] == ["137", "18"]
    assert [f.format_id for f in filter_video_formats(info, "with_sound")] == ["18"]
    assert [f.format_id for f in filter_video_formats(info, "video_only")] == ["137"]


def test_tui_sound_filters_and_auto_disable_audio_picker(tmp_path: Path) -> None:
    async def _run() -> None:
        app = YtdlApp(
            config=UserConfig(output_dir=tmp_path),
            backends_factory=lambda _: [_StubBackend(_mixed_video())],
        )
        async with app.run_test(size=(120, 36)) as pilot:
            app.query_one("#url-input", Input).value = "https://youtu.be/mix12345678"
            await pilot.click("#fetch-btn")
            await pilot.pause(0.2)

            vlist = app.query_one("#video-list", OptionList)
            alist = app.query_one("#audio-list", OptionList)
            hint = app.query_one("#audio-hint", Static)

            # Default "all": 1080p video-only highlighted -> audio picker enabled
            assert vlist.option_count == 3  # 137, 18, Audio only
            assert alist.disabled is False

            # Click "With sound" -> only format 18 shown, audio picker auto-disabled
            await pilot.click("#filter-with_sound")
            await pilot.pause(0.1)
            assert vlist.option_count == 1
            assert "with sound" in str(vlist.get_option_at_index(0).prompt)
            assert alist.disabled is True
            assert "already has sound" in str(hint.render())

            # Click "Video only" -> only format 137 shown, audio picker re-enabled
            await pilot.click("#filter-video_only")
            await pilot.pause(0.1)
            assert vlist.option_count == 1
            assert "no sound" in str(vlist.get_option_at_index(0).prompt)
            assert alist.disabled is False

    asyncio.run(_run())


def test_tui_progressive_video_skips_separate_audio_download(
    monkeypatch, tmp_path: Path
) -> None:
    downloaded_refs: list[str] = []

    def fake_download_with_fallback(
        backends, url, target_path, stream_ref, **kwargs
    ):
        from ytdl.downloader import DownloadResult

        downloaded_refs.append(stream_ref.format_id)
        target_path.write_bytes(b"fake-progressive-mp4")
        return (
            DownloadResult(
                target_path=target_path,
                bytes_downloaded=20,
                total_size=20,
                resumed_from=0,
                refreshed_url=False,
                restarted_from_zero=False,
                status="completed",
            ),
            "stub",
        )

    monkeypatch.setattr("ytdl.tui.download_with_fallback", fake_download_with_fallback)

    async def _run() -> None:
        app = YtdlApp(
            config=UserConfig(output_dir=tmp_path, no_race=True),
            backends_factory=lambda _: [_StubBackend(_mixed_video())],
        )
        async with app.run_test(size=(120, 36)) as pilot:
            app.query_one("#url-input", Input).value = "https://youtu.be/mix12345678"
            await pilot.click("#fetch-btn")
            await pilot.pause(0.2)

            await pilot.click("#filter-with_sound")
            await pilot.pause(0.1)
            await pilot.click("#download-btn")
            await pilot.pause(0.4)

            assert downloaded_refs == ["18"]
            assert str(app.query_one("#audio-detail", Static).render()) == "Included"

    asyncio.run(_run())
