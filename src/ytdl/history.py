"""Persistent download history ledger and interactive resume picker."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import json
import os
from pathlib import Path
from typing import Literal
import uuid

from rich.console import Console
from rich.table import Table

from ytdl.downloader import DownloadState
from ytdl.picker import SelectionCancelled, format_bytes

HistoryStatus = Literal["completed", "paused", "failed"]


@dataclass(frozen=True)
class HistoryEntry:
    """Single download attempt recorded in the local history ledger."""

    entry_id: str
    source_url: str
    title: str
    output_paths: tuple[str, ...]
    backend_name: str
    status: HistoryStatus
    bytes_downloaded: int
    total_size: int | None
    timestamp_iso: str

    def to_dict(self) -> dict[str, object]:
        payload = asdict(self)
        payload["output_paths"] = list(self.output_paths)
        return payload

    @classmethod
    def from_dict(cls, data: dict[str, object]) -> HistoryEntry:
        raw_paths = data.get("output_paths") or []
        return cls(
            entry_id=str(data["entry_id"]),
            source_url=str(data["source_url"]),
            title=str(data["title"]),
            output_paths=tuple(str(p) for p in raw_paths),  # type: ignore[union-attr]
            backend_name=str(data.get("backend_name") or "unknown"),
            status=str(data.get("status") or "completed"),  # type: ignore[arg-type]
            bytes_downloaded=int(data.get("bytes_downloaded") or 0),
            total_size=int(data["total_size"]) if data.get("total_size") is not None else None,
            timestamp_iso=str(data.get("timestamp_iso") or ""),
        )


class HistoryStore:
    """Atomic JSON ledger persisting completed and incomplete download entries."""

    def __init__(self, path: Path, *, max_entries: int = 200) -> None:
        self.path = Path(path)
        self.max_entries = max_entries

    def list_entries(self) -> list[HistoryEntry]:
        if not self.path.exists():
            return []
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return []
        if not isinstance(raw, list):
            return []
        entries: list[HistoryEntry] = []
        for item in raw:
            if isinstance(item, dict):
                try:
                    entries.append(HistoryEntry.from_dict(item))
                except (KeyError, ValueError, TypeError):
                    continue
        return entries

    def record(
        self,
        *,
        source_url: str,
        title: str,
        output_paths: list[Path] | tuple[Path, ...],
        backend_name: str,
        status: HistoryStatus,
        bytes_downloaded: int,
        total_size: int | None = None,
    ) -> HistoryEntry:
        entry = HistoryEntry(
            entry_id=uuid.uuid4().hex[:8],
            source_url=source_url,
            title=title,
            output_paths=tuple(str(p) for p in output_paths),
            backend_name=backend_name,
            status=status,
            bytes_downloaded=bytes_downloaded,
            total_size=total_size,
            timestamp_iso=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        )
        entries = [entry, *self.list_entries()][: self.max_entries]
        self._save(entries)
        return entry

    def incomplete_entries(self) -> list[HistoryEntry]:
        return [e for e in self.list_entries() if e.status != "completed"]

    def clear(self) -> None:
        self._save([])

    def _save(self, entries: list[HistoryEntry]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = Path(f"{self.path}.tmp")
        tmp.write_text(
            json.dumps([e.to_dict() for e in entries], indent=2),
            encoding="utf-8",
        )
        os.replace(tmp, self.path)


def render_history_table(entries: list[HistoryEntry], console: Console | None = None) -> None:
    """Render download history entries as a Rich table."""
    out = Console() if console is None else console
    table = Table(title="Download History")
    table.add_column("When")
    table.add_column("Status")
    table.add_column("Title")
    table.add_column("Backend")
    table.add_column("Size")
    table.add_column("Outputs")

    for entry in entries:
        table.add_row(
            entry.timestamp_iso,
            entry.status,
            entry.title,
            entry.backend_name,
            format_bytes(entry.total_size or entry.bytes_downloaded),
            ", ".join(Path(p).name for p in entry.output_paths) or "-",
        )
    out.print(table)


def pick_incomplete_state(
    items: list[tuple[Path, DownloadState]],
    *,
    console: Console | None = None,
    input_fn: Callable[[str], str] = input,
) -> Path:
    """Interactively select an incomplete ``.ytdl.json`` state path to resume."""
    if not items:
        raise ValueError("No incomplete downloads found.")

    out = Console() if console is None else console
    table = Table(title="Incomplete Downloads")
    table.add_column("#", style="bold")
    table.add_column("File")
    table.add_column("Progress")
    table.add_column("Backend")
    table.add_column("Status")

    for idx, (_, state) in enumerate(items, start=1):
        if state.total_size and state.total_size > 0:
            pct = f"{(state.downloaded_bytes / state.total_size) * 100:.1f}%"
            size_text = f"{format_bytes(state.downloaded_bytes)} / {format_bytes(state.total_size)} ({pct})"
        else:
            size_text = format_bytes(state.downloaded_bytes)
        table.add_row(
            str(idx),
            state.target_path.name,
            size_text,
            state.stream_ref.backend_name,
            state.status,
        )
    out.print(table)

    while True:
        try:
            raw = input_fn(f"Select job to resume [1-{len(items)}, q to cancel]: ").strip()
        except (KeyboardInterrupt, EOFError) as exc:
            raise SelectionCancelled("Resume cancelled.") from exc
        if raw.lower() in {"q", "quit", "cancel"}:
            raise SelectionCancelled("Resume cancelled.")
        if raw.isdigit() and 1 <= int(raw) <= len(items):
            return items[int(raw) - 1][0]
