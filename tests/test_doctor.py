"""Tests for environment doctor dependency probing."""

import subprocess

from ytdl.doctor import (
    DEFAULT_TOOLS,
    ToolSpec,
    check_tool,
    has_required_failures,
    run_doctor,
)


def _ok_runner(cmd: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess(
        args=cmd,
        returncode=0,
        stdout=f"{cmd[0]} version 1.2.3\nextra line\n",
        stderr="",
    )


def test_all_required_and_optional_tools_ok() -> None:
    results = run_doctor(
        tools=DEFAULT_TOOLS,
        which=lambda name: f"/usr/bin/{name}",
        runner=_ok_runner,
    )

    assert len(results) == len(DEFAULT_TOOLS)
    assert all(r.status == "ok" for r in results)
    assert all(r.version and "version 1.2.3" in r.version for r in results)
    assert all(r.hint is None for r in results)
    assert not has_required_failures(results)


def test_missing_optional_tool_is_non_fatal() -> None:
    def which(name: str) -> str | None:
        return None if name in {"node", "aria2c"} else f"/usr/bin/{name}"

    results = run_doctor(which=which, runner=_ok_runner)
    by_name = {r.name: r for r in results}

    assert by_name["aria2c"].status == "missing"
    assert by_name["aria2c"].required is False
    assert by_name["aria2c"].hint is not None
    assert by_name["node"].status == "missing"
    assert not has_required_failures(results)


def test_missing_required_tool_marks_failure_with_hint() -> None:
    def which(name: str) -> str | None:
        return None if name == "ffmpeg" else f"/usr/bin/{name}"

    results = run_doctor(which=which, runner=_ok_runner)
    by_name = {r.name: r for r in results}

    assert by_name["ffmpeg"].status == "missing"
    assert by_name["ffmpeg"].required is True
    assert by_name["ffmpeg"].path is None
    assert by_name["ffmpeg"].hint
    assert has_required_failures(results)


def test_version_probe_nonzero_exit_reports_error() -> None:
    spec = ToolSpec(
        name="ffmpeg",
        required=True,
        version_args=("-version",),
        hint="Install ffmpeg.",
    )

    def failing_runner(cmd: list[str]) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(
            args=cmd, returncode=1, stdout="", stderr="boom"
        )

    result = check_tool(spec, which=lambda _: "/usr/bin/ffmpeg", runner=failing_runner)

    assert result.status == "error"
    assert result.path == "/usr/bin/ffmpeg"
    assert result.version is None
    assert result.hint and "status 1" in result.hint


def test_version_probe_timeout_reports_error_without_crashing() -> None:
    spec = ToolSpec(
        name="yt-dlp",
        required=True,
        version_args=("--version",),
        hint="Install yt-dlp.",
    )

    def timeout_runner(cmd: list[str]) -> subprocess.CompletedProcess[str]:
        raise subprocess.TimeoutExpired(cmd=cmd, timeout=5.0)

    result = check_tool(spec, which=lambda _: "/usr/bin/yt-dlp", runner=timeout_runner)

    assert result.status == "error"
    assert result.path == "/usr/bin/yt-dlp"
    assert result.version is None
    assert result.hint and "Install yt-dlp." in result.hint


def test_version_probe_empty_output_reports_error() -> None:
    spec = ToolSpec(
        name="ffprobe",
        required=True,
        version_args=("-version",),
        hint="Install ffprobe.",
    )

    def empty_runner(cmd: list[str]) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(args=cmd, returncode=0, stdout="\n  \n", stderr="")

    result = check_tool(spec, which=lambda _: "/usr/bin/ffprobe", runner=empty_runner)

    assert result.status == "error"
    assert result.path == "/usr/bin/ffprobe"
    assert result.version is None
    assert result.hint


def test_result_to_dict_has_expected_schema() -> None:
    spec = ToolSpec(
        name="node",
        required=False,
        version_args=("--version",),
        hint="Install node.",
    )
    payload = check_tool(spec, which=lambda _: "/usr/bin/node", runner=_ok_runner).to_dict()

    assert set(payload.keys()) == {"name", "required", "status", "path", "version", "hint"}
