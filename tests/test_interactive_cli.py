"""Unit tests for the Omarchy-style interactive CLI helpers."""

from __future__ import annotations

from ytdl.interactive_cli import build_download_args, choose_many, choose_one


def test_build_download_args_variants() -> None:
    video = build_download_args(
        "https://youtu.be/abc",
        mode="Video + Audio (MP4/MKV)",
        profile="compatibility",
        quality="1080p (Full HD — recommended)",
        subs="EN + FA (dual SRT)",
        chapters=True,
    )
    assert video == [
        "download",
        "https://youtu.be/abc",
        "--profile",
        "compatibility",
        "--quality",
        "1080p",
        "--subs",
        "--sub-lang",
        "fa,en",
        "--dual-subs",
        "--embed-chapters",
    ]

    mp3 = build_download_args(
        "https://youtu.be/abc",
        mode="Audio only (MP3)",
        profile="compatibility",
        quality="720p",
        subs="None",
        chapters=False,
    )
    assert mp3 == ["download", "https://youtu.be/abc", "--profile", "compatibility", "--mp3"]


def test_choose_one_and_many_fallback_without_gum(monkeypatch) -> None:
    inputs = iter(["2"])
    monkeypatch.setattr("builtins.input", lambda _: next(inputs))
    assert choose_one("Pick one", ["a", "b", "c"], use_gum=False) == "b"

    inputs2 = iter(["1,3"])
    monkeypatch.setattr("builtins.input", lambda _: next(inputs2))
    assert choose_many("Pick many", ["a", "b", "c"], use_gum=False) == ["a", "c"]

    inputs3 = iter(["all"])
    monkeypatch.setattr("builtins.input", lambda _: next(inputs3))
    assert choose_many("Pick all", ["a", "b"], use_gum=False) == ["a", "b"]
