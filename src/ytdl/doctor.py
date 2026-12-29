"""Environment diagnostics for required and optional external tools."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import asdict, dataclass
import shutil
import subprocess

VERSION_TIMEOUT_SECONDS = 5.0

WhichFn = Callable[[str], str | None]
RunnerFn = Callable[[list[str]], subprocess.CompletedProcess[str]]


@dataclass(frozen=True)
class ToolSpec:
    """Specification describing an external CLI dependency."""

    name: str
    required: bool
    version_args: tuple[str, ...]
    hint: str


@dataclass(frozen=True)
class ToolCheckResult:
    """Result of probing a single external CLI dependency."""

    name: str
    required: bool
    status: str  # "ok" | "missing" | "error"
    path: str | None
    version: str | None
    hint: str | None

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


DEFAULT_TOOLS: tuple[ToolSpec, ...] = (
    ToolSpec(
        name="yt-dlp",
        required=True,
        version_args=("--version",),
        hint="Install yt-dlp (e.g. `pacman -S yt-dlp`, `brew install yt-dlp`, or `uv tool install yt-dlp`).",
    ),
    ToolSpec(
        name="ffmpeg",
        required=True,
        version_args=("-version",),
        hint="Install ffmpeg via your system package manager (e.g. `pacman -S ffmpeg` or `apt install ffmpeg`).",
    ),
    ToolSpec(
        name="ffprobe",
        required=True,
        version_args=("-version",),
        hint="Install ffprobe (typically bundled with ffmpeg).",
    ),
    ToolSpec(
        name="node",
        required=False,
        version_args=("--version",),
        hint="Optional: install Node.js to help yt-dlp solve JavaScript signature challenges.",
    ),
    ToolSpec(
        name="aria2c",
        required=False,
        version_args=("--version",),
        hint="Optional: install aria2 for accelerated segmented downloads (e.g. `pacman -S aria2` or `apt install aria2`).",
    ),
)


def _default_runner(cmd: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        timeout=VERSION_TIMEOUT_SECONDS,
        check=False,
    )


def _first_non_empty_line(*streams: str | None) -> str | None:
    for stream in streams:
        if not stream:
            continue
        for line in stream.splitlines():
            stripped = line.strip()
            if stripped:
                return stripped
    return None


def check_tool(
    spec: ToolSpec,
    which: WhichFn = shutil.which,
    runner: RunnerFn = _default_runner,
) -> ToolCheckResult:
    """Check presence and version of a single tool specification."""
    resolved = which(spec.name)
    if resolved is None:
        return ToolCheckResult(
            name=spec.name,
            required=spec.required,
            status="missing",
            path=None,
            version=None,
            hint=spec.hint,
        )

    try:
        completed = runner([resolved, *spec.version_args])
    except (OSError, subprocess.TimeoutExpired) as exc:
        return ToolCheckResult(
            name=spec.name,
            required=spec.required,
            status="error",
            path=resolved,
            version=None,
            hint=f"Failed to probe version ({exc}). {spec.hint}",
        )

    version_line = _first_non_empty_line(completed.stdout, completed.stderr)
    if completed.returncode != 0 or version_line is None:
        return ToolCheckResult(
            name=spec.name,
            required=spec.required,
            status="error",
            path=resolved,
            version=None,
            hint=f"Version command exited with status {completed.returncode}. {spec.hint}",
        )

    return ToolCheckResult(
        name=spec.name,
        required=spec.required,
        status="ok",
        path=resolved,
        version=version_line,
        hint=None,
    )


def run_doctor(
    tools: Sequence[ToolSpec] = DEFAULT_TOOLS,
    which: WhichFn = shutil.which,
    runner: RunnerFn = _default_runner,
) -> list[ToolCheckResult]:
    """Run dependency checks across all configured tool specs."""
    return [check_tool(spec, which=which, runner=runner) for spec in tools]


def has_required_failures(results: Sequence[ToolCheckResult]) -> bool:
    """Return True if any required tool check did not succeed."""
    return any(result.required and result.status != "ok" for result in results)
