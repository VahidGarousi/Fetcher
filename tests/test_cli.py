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
    assert "--subs" in plain
    assert "--dual-subs" in plain
    assert "--embed-subs" in plain
    assert "--embed-chapters" in plain
    assert "--sub-bom" in plain


def test_download_rejects_invalid_sub_format() -> None:
    result = runner.invoke(
        cli.app, ["download", "https://youtube.com/watch?v=abc", "--sub-format", "ass"]
    )
    assert result.exit_code == 2
    assert "srt" in result.output


def test_resume_passes_refresh_fn_and_handles_cancel(monkeypatch, tmp_path) -> None:
    from ytdl.downloader import DownloadResult, DownloadState
    from ytdl.models import ResolvedStream, StreamRef
    from ytdl.picker import SelectionCancelled

    state_file = tmp_path / "clip.mp4.ytdl.json"
    fake_state = DownloadState(
        target_path=tmp_path / "clip.mp4",
        part_path=tmp_path / "clip.mp4.part",
        stream_ref=StreamRef(
            source_url="https://youtu.be/abc",
            format_id="137",
            backend_name="yt-dlp",
            ext="mp4",
            kind="video",
        ),
        current_url="https://cdn.example/old",
    )

    monkeypatch.setattr(cli, "list_incomplete_states", lambda _: [(state_file, fake_state)])

    # Cancelling selection should exit cleanly without traceback.
    monkeypatch.setattr(cli, "pick_incomplete_state", lambda _: (_ for _ in ()).throw(SelectionCancelled()))
    cancelled = runner.invoke(cli.app, ["resume", "--dir", str(tmp_path)])
    assert cancelled.exit_code == 0
    assert "Cancelled" in cancelled.stdout

    # Confirming selection must wire refresh_fn to resume_from_state.
    monkeypatch.setattr(cli, "pick_incomplete_state", lambda _: state_file)
    captured_refresh: list[object] = []

    def fake_resume(path, *, refresh_fn=None, **kwargs):
        captured_refresh.append(refresh_fn)
        return DownloadResult(
            target_path=tmp_path / "clip.mp4",
            bytes_downloaded=100,
            total_size=100,
            resumed_from=50,
            refreshed_url=True,
            restarted_from_zero=False,
            status="completed",
        )

    monkeypatch.setattr(cli, "resume_from_state", fake_resume)
    resumed = runner.invoke(cli.app, ["resume", "--dir", str(tmp_path)])
    assert resumed.exit_code == 0
    assert len(captured_refresh) == 1 and callable(captured_refresh[0])
