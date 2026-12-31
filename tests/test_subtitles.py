"""Offline tests for subtitle selection, cleaning, RTL BiDi, dual-subs, and chapters."""

import json
from pathlib import Path

import httpx
import pytest

from ytdl.models import Chapter, SubtitleTrack, SubtitleVariant, VideoInfo
from ytdl.subtitles import (
    PDF,
    RLE,
    SubtitleCue,
    SubtitleDownloadError,
    apply_rtl_bidi,
    download_subtitle_track,
    export_subtitles,
    format_chapters_ffmetadata,
    format_srt,
    format_txt,
    format_vtt,
    merge_dual_language_srt,
    parse_json3,
    parse_vtt_or_srt,
    select_subtitle_tracks,
)


def _sample_info() -> VideoInfo:
    return VideoInfo(
        video_id="sub1",
        title="Subtitle Test",
        url="https://youtube.com/watch?v=sub1",
        backend_name="yt-dlp",
        formats=(),
        subtitles=(
            SubtitleTrack(
                lang="fa",
                is_auto=False,
                name="Persian",
                variants=(
                    SubtitleVariant(ext="srv3", url="https://cdn/fa.srv3"),
                    SubtitleVariant(ext="vtt", url="https://cdn/fa.vtt"),
                ),
            ),
        ),
        automatic_captions=(
            SubtitleTrack(
                lang="fa",
                is_auto=True,
                name="Persian (auto)",
                variants=(SubtitleVariant(ext="vtt", url="https://cdn/fa-auto.vtt"),),
            ),
            SubtitleTrack(
                lang="en",
                is_auto=True,
                name="English (auto)",
                variants=(SubtitleVariant(ext="json3", url="https://cdn/en.json3"),),
            ),
        ),
    )


def test_select_subtitle_tracks_prefers_manual_and_reports_missing() -> None:
    selected, missing = select_subtitle_tracks(_sample_info(), ["fa", "en", "de"])
    assert missing == ["de"]
    assert len(selected) == 2
    assert selected[0].track.lang == "fa"
    assert selected[0].track.is_auto is False
    assert selected[0].variant.ext == "vtt"
    assert selected[1].track.lang == "en"
    assert selected[1].track.is_auto is True
    assert selected[1].variant.ext == "json3"


def test_rolling_webvtt_deduplication_and_tag_stripping() -> None:
    vtt = """WEBVTT

00:00:01.000 --> 00:00:03.000
Hello <00:00:01.500><c>world</c>

00:00:03.000 --> 00:00:05.000
Hello world
How are you?

00:00:05.000 --> 00:00:07.000
How are you?
I am fine
"""
    cues = parse_vtt_or_srt(vtt)
    assert [c.text for c in cues] == ["Hello world", "How are you?", "I am fine"]
    srt = format_srt(cues)
    assert "00:00:01,000 --> 00:00:03,000" in srt
    assert "<c>" not in srt
    txt = format_txt(cues)
    assert txt == "Hello world\nHow are you?\nI am fine\n"
    assert "-->" not in txt
    assert format_vtt(cues).startswith("WEBVTT")


def test_parse_json3_captions() -> None:
    payload = {
        "events": [
            {"tStartMs": 500, "dDurationMs": 1500, "segs": [{"utf8": "First "}, {"utf8": "line"}]},
            {"tStartMs": 2000, "dDurationMs": 1000, "segs": [{"utf8": "Second"}]},
        ]
    }
    cues = parse_json3(json.dumps(payload))
    assert len(cues) == 2
    assert cues[0].text == "First line"
    assert cues[0].start == pytest.approx(0.5)
    assert cues[0].end == pytest.approx(2.0)


def test_persian_rtl_bidi_and_bom_export(tmp_path: Path) -> None:
    text = "سلام دنیای Python!"
    wrapped = apply_rtl_bidi(text, "fa")
    assert wrapped == f"{RLE}{text}{PDF}"
    assert apply_rtl_bidi("Hello world!", "en") == "Hello world!"

    cues = [SubtitleCue(start=0.0, end=2.0, text=text)]
    out_bom = export_subtitles(cues, tmp_path / "fa.srt", fmt="srt", lang="fa", bom=True)
    raw = out_bom.read_bytes()
    assert raw.startswith(b"\xef\xbb\xbf")
    assert RLE in raw.decode("utf-8-sig")


def test_dual_language_merge_applies_rtl_only_to_rtl_line() -> None:
    fa = [SubtitleCue(start=1.0, end=4.0, text="این یک تست Compose است.")]
    en = [SubtitleCue(start=1.2, end=3.8, text="This is a Compose test.")]
    merged = merge_dual_language_srt(fa, en, primary_lang="fa", secondary_lang="en")
    lines = [line for line in merged.splitlines() if line.strip()]
    assert lines[0] == "1"
    assert lines[1] == "00:00:01,000 --> 00:00:04,000"
    assert lines[2].startswith(RLE) and lines[2].endswith(PDF)
    assert lines[3] == "This is a Compose test."


def test_format_chapters_ffmetadata_escapes_reserved_chars() -> None:
    chapters = [
        Chapter(start_seconds=0.0, end_seconds=12.5, title="Intro = A; B #1\\2"),
        Chapter(start_seconds=12.5, end_seconds=30.0, title="Main Topic"),
    ]
    meta = format_chapters_ffmetadata(chapters)
    assert meta.startswith(";FFMETADATA1\n")
    assert "TIMEBASE=1/1000" in meta
    assert "START=0" in meta and "END=12500" in meta
    assert r"title=Intro \= A\; B \#1\\2" in meta


def test_download_subtitle_track_with_mock_transport() -> None:
    selected, _ = select_subtitle_tracks(_sample_info(), ["fa"])
    assert len(selected) == 1

    ok_client = httpx.Client(
        transport=httpx.MockTransport(
            lambda request: httpx.Response(
                200, text="WEBVTT\n\n00:00:00.000 --> 00:00:02.000\nسلام\n"
            )
        )
    )
    cues = download_subtitle_track(selected[0], client=ok_client)
    assert len(cues) == 1 and cues[0].text == "سلام"

    fail_client = httpx.Client(
        transport=httpx.MockTransport(lambda request: httpx.Response(404))
    )
    with pytest.raises(SubtitleDownloadError):
        download_subtitle_track(selected[0], client=fail_client)


def test_select_subtitle_tracks_deduplicates_repeated_languages() -> None:
    selected, missing = select_subtitle_tracks(_sample_info(), ["fa", "FA", "en", "en"])
    assert missing == []
    assert [s.track.lang for s in selected] == ["fa", "en"]
