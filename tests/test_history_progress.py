"""Tests for persistent history ledger, interactive resume picker, and progress UI."""

import io
from pathlib import Path

from rich.console import Console

from ytdl.downloader import DownloadState
from ytdl.history import HistoryStore, pick_incomplete_state, render_history_table
from ytdl.models import StreamRef
from ytdl.progress import DownloadReporter


def test_history_store_persists_and_filters_incomplete(tmp_path: Path) -> None:
    store_path = tmp_path / "history.json"
    store = HistoryStore(store_path)

    store.record(
        source_url="https://youtube.com/watch?v=1",
        title="Paused Video",
        output_paths=[tmp_path / "paused.mp4"],
        backend_name="yt-dlp",
        status="paused",
        bytes_downloaded=500,
        total_size=1000,
    )
    store.record(
        source_url="https://youtube.com/watch?v=2",
        title="Done Video",
        output_paths=[tmp_path / "done.mp4"],
        backend_name="piped:https://piped.example",
        status="completed",
        bytes_downloaded=2000,
        total_size=2000,
    )

    reloaded = HistoryStore(store_path)
    entries = reloaded.list_entries()
    assert [e.title for e in entries] == ["Done Video", "Paused Video"]
    assert [e.title for e in reloaded.incomplete_entries()] == ["Paused Video"]

    buf = io.StringIO()
    render_history_table(entries, Console(file=buf, force_terminal=False))
    rendered = buf.getvalue()
    assert "Done Video" in rendered
    assert "Paused Video" in rendered


def test_pick_incomplete_state(tmp_path: Path) -> None:
    items = []
    for idx in (1, 2):
        target = tmp_path / f"v{idx}.mp4"
        state = DownloadState(
            target_path=target,
            part_path=Path(f"{target}.part"),
            stream_ref=StreamRef(
                source_url=f"https://youtube.com/watch?v={idx}",
                format_id="137",
                backend_name="yt-dlp",
                ext="mp4",
                kind="video",
            ),
            current_url=f"https://cdn/{idx}",
            total_size=1000,
            downloaded_bytes=idx * 250,
            status="paused",
        )
        items.append((Path(f"{target}.ytdl.json"), state))

    chosen = pick_incomplete_state(
        items,
        console=Console(file=io.StringIO(), force_terminal=False),
        input_fn=lambda _: "2",
    )
    assert chosen == items[1][0]


def test_download_reporter_dual_streams_non_tty() -> None:
    buf = io.StringIO()
    console = Console(file=buf, force_terminal=False, no_color=True)
    with DownloadReporter(console=console, is_tty=False) as reporter:
        reporter.add_stream("video", "Video 1080p", backend_name="yt-dlp", total_bytes=1000)
        reporter.add_stream("audio", "Audio 160k", backend_name="yt-dlp:ios", total_bytes=400)
        reporter.update("video", 500, 1000)
        reporter.update("video", 1000, 1000)
        reporter.notice_fallback("yt-dlp", "yt-dlp:ios", "HTTP 503")
        reporter.notice_postprocess("Muxing video + audio with ffmpeg...")

    out = buf.getvalue()
    assert "\x1b[" not in out
    assert "Video 1080p" in out
    assert "Audio 160k" in out
    assert "Fallback: yt-dlp failed" in out
    assert "Muxing" in out


def test_download_reporter_tty_mode_updates_dual_bars() -> None:
    buf = io.StringIO()
    console = Console(file=buf, force_terminal=True)
    with DownloadReporter(console=console, is_tty=True) as reporter:
        reporter.add_stream("video", "Video", backend_name="yt-dlp", total_bytes=100)
        reporter.add_stream("audio", "Audio", backend_name="yt-dlp", total_bytes=50)
        reporter.update("video", 50, 100)
        reporter.update("audio", 50, 50)
    assert buf.getvalue()
