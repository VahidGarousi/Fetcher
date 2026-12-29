"""Progress reporting with Rich multi-stream bars and plain-text non-TTY fallback."""

from __future__ import annotations

import sys
from types import TracebackType

from rich.console import Console
from rich.progress import (
    BarColumn,
    DownloadColumn,
    Progress,
    TaskID,
    TextColumn,
    TimeRemainingColumn,
    TransferSpeedColumn,
)

from ytdl.picker import format_bytes


class DownloadReporter:
    """Tracks one or more download streams (e.g., Video + Audio) and status notices."""

    def __init__(
        self,
        *,
        console: Console | None = None,
        is_tty: bool | None = None,
    ) -> None:
        self._console = Console() if console is None else console
        self._is_tty = sys.stdout.isatty() if is_tty is None else is_tty
        self._progress: Progress | None = None
        self._tasks: dict[str, TaskID] = {}
        self._last_pct: dict[str, int] = {}

    def __enter__(self) -> DownloadReporter:
        if self._is_tty:
            self._progress = Progress(
                TextColumn("[bold blue]{task.fields[label]}[/bold blue]"),
                TextColumn("[dim]{task.fields[backend]}[/dim]"),
                BarColumn(),
                DownloadColumn(),
                TransferSpeedColumn(),
                TimeRemainingColumn(),
                console=self._console,
            )
            self._progress.__enter__()
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        if self._progress is not None:
            self._progress.__exit__(exc_type, exc, tb)
            self._progress = None

    def add_stream(
        self,
        key: str,
        label: str,
        *,
        backend_name: str,
        total_bytes: int | None = None,
    ) -> None:
        if self._progress is not None:
            self._tasks[key] = self._progress.add_task(
                description=label,
                total=total_bytes,
                label=label,
                backend=f"[{backend_name}]",
            )
        else:
            self._last_pct[key] = -1
            self._console.print(
                f"Starting {label} via {backend_name} ({format_bytes(total_bytes)})",
                markup=False,
            )

    def update(self, key: str, completed_bytes: int, total_bytes: int | None = None) -> None:
        if self._progress is not None and key in self._tasks:
            task_id = self._tasks[key]
            if total_bytes is not None:
                self._progress.update(task_id, completed=completed_bytes, total=total_bytes)
            else:
                self._progress.update(task_id, completed=completed_bytes)
        elif total_bytes and total_bytes > 0:
            pct = int((completed_bytes / total_bytes) * 100)
            if pct >= self._last_pct.get(key, -1) + 25 or pct == 100:
                self._last_pct[key] = pct
                self._console.print(
                    f"{key}: {pct}% ({format_bytes(completed_bytes)} / {format_bytes(total_bytes)})",
                    markup=False,
                )

    def notice_fallback(self, failed_backend: str, next_backend: str, reason: str) -> None:
        msg = f"Fallback: {failed_backend} failed ({reason}); switching to {next_backend}"
        self._console.print(msg, markup=False)

    def notice_postprocess(self, message: str) -> None:
        self._console.print(message, markup=False)
