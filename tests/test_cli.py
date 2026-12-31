"""CLI integration tests using Typer's CliRunner."""

import json

from typer.testing import CliRunner

from ytdl import __version__
from ytdl import cli
from ytdl.doctor import ToolCheckResult

runner = CliRunner()


def _sample_results(
    *, ffmpeg_status: str = "ok", aria2c_status: str = "missing"
) -> list[ToolCheckResult]:
    return [
        ToolCheckResult(
            name="yt-dlp",
            required=True,
            status="ok",
            path="/usr/bin/yt-dlp",
            version="2026.12.12",
            hint=None,
        ),
        ToolCheckResult(
            name="ffmpeg",
            required=True,
            status=ffmpeg_status,
            path="/usr/bin/ffmpeg" if ffmpeg_status == "ok" else None,
            version="n9.1" if ffmpeg_status == "ok" else None,
            hint=None if ffmpeg_status == "ok" else "Install ffmpeg.",
        ),
        ToolCheckResult(
            name="ffprobe",
            required=True,
            status="ok",
            path="/usr/bin/ffprobe",
            version="n9.1",
            hint=None,
        ),
        ToolCheckResult(
            name="node",
            required=False,
            status="ok",
            path="/usr/bin/node",
            version="v26.14.0",
            hint=None,
        ),
        ToolCheckResult(
            name="aria2c",
            required=False,
            status=aria2c_status,
            path=None,
            version=None,
            hint="Install aria2.",
        ),
    ]


def test_help_lists_doctor_command() -> None:
    result = runner.invoke(cli.app, ["--help"])

    assert result.exit_code == 0
    assert "doctor" in result.stdout


def test_version_flag_outputs_name_and_version() -> None:
    result = runner.invoke(cli.app, ["--version"])

    assert result.exit_code == 0
    assert result.stdout.strip() == f"ytdl {__version__}"


def test_quiet_and_verbose_together_fail() -> None:
    result = runner.invoke(cli.app, ["--quiet", "--verbose", "doctor"])

    assert result.exit_code != 0
    assert "mutually exclusive" in result.output


def test_doctor_exits_zero_when_only_optional_tools_missing(monkeypatch) -> None:
    monkeypatch.setattr(cli, "run_doctor", lambda: _sample_results())

    result = runner.invoke(cli.app, ["doctor"])

    assert result.exit_code == 0
    assert "yt-dlp" in result.stdout
    assert "aria2c" in result.stdout
    assert "optional/missing" in result.stdout
    assert "Install aria2." in result.stdout


def test_doctor_exits_nonzero_when_required_tool_missing(monkeypatch) -> None:
    monkeypatch.setattr(
        cli, "run_doctor", lambda: _sample_results(ffmpeg_status="missing")
    )

    result = runner.invoke(cli.app, ["doctor"])

    assert result.exit_code == 1
    assert "ffmpeg" in result.stdout
    assert "Install ffmpeg." in result.stdout


def test_doctor_json_outputs_valid_schema(monkeypatch) -> None:
    monkeypatch.setattr(cli, "run_doctor", lambda: _sample_results())

    result = runner.invoke(cli.app, ["doctor", "--json"])

    assert result.exit_code == 0
    payload = json.loads(result.stdout)
    assert isinstance(payload, list)
    assert len(payload) == 5
    for entry in payload:
        assert set(entry.keys()) == {
            "name",
            "required",
            "status",
            "path",
            "version",
            "hint",
        }


def test_doctor_json_exits_nonzero_on_required_failure(monkeypatch) -> None:
    monkeypatch.setattr(
        cli, "run_doctor", lambda: _sample_results(ffmpeg_status="missing")
    )

    result = runner.invoke(cli.app, ["doctor", "--json"])

    assert result.exit_code == 1
    payload = json.loads(result.stdout)
    ffmpeg_entry = next(item for item in payload if item["name"] == "ffmpeg")
    assert ffmpeg_entry["status"] == "missing"


def test_verbose_emits_debug_logs_without_breaking_json_stdout(monkeypatch) -> None:
    monkeypatch.setattr(cli, "run_doctor", lambda: _sample_results())

    result = runner.invoke(cli.app, ["--verbose", "doctor", "--json"])

    assert result.exit_code == 0
    # Stdout stays pure valid JSON even with --verbose enabled.
    payload = json.loads(result.stdout)
    assert len(payload) == 5


def test_download_rejects_invalid_profile_and_conflicting_audio_flags() -> None:
    bad_profile = runner.invoke(
        cli.app, ["download", "https://youtube.com/watch?v=abc", "--profile", "ultra"]
    )
    assert bad_profile.exit_code == 2
    assert "quality" in bad_profile.output

    conflict = runner.invoke(
        cli.app, ["download", "https://youtube.com/watch?v=abc", "--mp3", "--audio-copy"]
    )
    assert conflict.exit_code == 2
    assert "mutually exclusive" in conflict.output


def test_download_help_lists_profile_and_audio_copy() -> None:
    import re
    result = runner.invoke(cli.app, ["download", "--help"])
    assert result.exit_code == 0
    plain = re.sub(r"\x1b\[[0-9;]*m", "", result.stdout)
    assert "--profile" in plain
    assert "--audio-copy" in plain
    assert "--subs" in result.stdout
    assert "--dual-subs" in result.stdout
    assert "--embed-subs" in result.stdout
    assert "--embed-chapters" in result.stdout
    assert "--sub-bom" in result.stdout


def test_download_rejects_invalid_sub_format() -> None:
    result = runner.invoke(
        cli.app, ["download", "https://youtube.com/watch?v=abc", "--sub-format", "ass"]
    )
    assert result.exit_code == 2
    assert "srt" in result.output
