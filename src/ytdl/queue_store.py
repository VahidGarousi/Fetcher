"""WAL-mode SQLite persistent queue, segments, archive, and daemon settings."""

from __future__ import annotations

from dataclasses import dataclass, field
import json
from pathlib import Path
import sqlite3
import threading
import time
from typing import Any, Literal
import uuid

JobStatus = Literal[
    "queued",
    "resolving",
    "downloading",
    "waiting_network",
    "merging",
    "verifying",
    "completed",
    "paused",
    "failed",
    "cancelled",
]

INFLIGHT_STATUSES = ("resolving", "downloading", "merging", "verifying")
VALID_STATUSES = {
    "queued",
    "resolving",
    "downloading",
    "waiting_network",
    "merging",
    "verifying",
    "completed",
    "paused",
    "failed",
    "cancelled",
}


@dataclass(frozen=True)
class QueuedJob:
    """Serialized view of a persistent download job."""

    job_id: str
    url: str
    title: str
    category: str
    status: JobStatus
    output_dir: str
    quality: str = "best"
    output_mode: str = "merge"
    ranking_profile: str = "quality"
    mp3_bitrate_kbps: int = 192
    sub_langs: tuple[str, ...] = ()
    sub_format: str = "srt"
    dual_subs: bool = False
    embed_subs: bool = False
    embed_chapters: bool = False
    sub_bom: bool = False
    media_id: str | None = None
    backend_name: str | None = None
    downloaded_bytes: int = 0
    total_bytes: int | None = None
    speed_bps: float = 0.0
    error: str | None = None
    output_paths: tuple[str, ...] = ()
    created_at: float = 0.0
    updated_at: float = 0.0

    def to_dict(self) -> dict[str, object]:
        return {
            "job_id": self.job_id,
            "url": self.url,
            "title": self.title,
            "category": self.category,
            "status": self.status,
            "output_dir": self.output_dir,
            "quality": self.quality,
            "output_mode": self.output_mode,
            "ranking_profile": self.ranking_profile,
            "mp3_bitrate_kbps": self.mp3_bitrate_kbps,
            "sub_langs": list(self.sub_langs),
            "sub_format": self.sub_format,
            "dual_subs": self.dual_subs,
            "embed_subs": self.embed_subs,
            "embed_chapters": self.embed_chapters,
            "sub_bom": self.sub_bom,
            "media_id": self.media_id,
            "backend_name": self.backend_name,
            "downloaded_bytes": self.downloaded_bytes,
            "total_bytes": self.total_bytes,
            "speed_bps": self.speed_bps,
            "error": self.error,
            "output_paths": list(self.output_paths),
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }


@dataclass(frozen=True)
class SegmentRecord:
    """Persisted byte-range segment checkpoint for a job."""

    job_id: str
    segment_index: int
    start_byte: int
    end_byte: int
    downloaded_bytes: int = 0
    completed: bool = False

    def to_dict(self) -> dict[str, object]:
        return {
            "job_id": self.job_id,
            "segment_index": self.segment_index,
            "start_byte": self.start_byte,
            "end_byte": self.end_byte,
            "downloaded_bytes": self.downloaded_bytes,
            "completed": self.completed,
        }


DEFAULT_SETTINGS: dict[str, Any] = {
    "language": "system",
    "ranking_profile": "quality",
    "max_concurrent_jobs": 2,
    "max_connections": 4,
    "speed_limit_bps": 0,
    "proxy_url": "",
    "post_action": "notify",
    "post_action_only_if_all_succeeded": True,
    "sub_langs": ["fa", "en"],
    "sub_bom": False,
    "auto_resume_on_start": False,
}


class QueueStore:
    """Thread-safe SQLite store backing the daemon download queue."""

    def __init__(self, db_path: Path, *, recover_inflight: bool = True) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        with self._lock:
            self._conn.execute("PRAGMA journal_mode=WAL;")
            self._conn.execute("PRAGMA foreign_keys=ON;")
            self._init_schema()
            if recover_inflight:
                self._recover_inflight_locked()

    def close(self) -> None:
        with self._lock:
            self._conn.close()

    def _init_schema(self) -> None:
        self._conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS jobs (
                job_id TEXT PRIMARY KEY,
                url TEXT NOT NULL,
                title TEXT NOT NULL,
                category TEXT NOT NULL,
                status TEXT NOT NULL,
                output_dir TEXT NOT NULL,
                quality TEXT NOT NULL DEFAULT 'best',
                output_mode TEXT NOT NULL DEFAULT 'merge',
                ranking_profile TEXT NOT NULL DEFAULT 'quality',
                mp3_bitrate_kbps INTEGER NOT NULL DEFAULT 192,
                sub_langs_json TEXT NOT NULL DEFAULT '[]',
                sub_format TEXT NOT NULL DEFAULT 'srt',
                dual_subs INTEGER NOT NULL DEFAULT 0,
                embed_subs INTEGER NOT NULL DEFAULT 0,
                embed_chapters INTEGER NOT NULL DEFAULT 0,
                sub_bom INTEGER NOT NULL DEFAULT 0,
                media_id TEXT,
                backend_name TEXT,
                downloaded_bytes INTEGER NOT NULL DEFAULT 0,
                total_bytes INTEGER,
                speed_bps REAL NOT NULL DEFAULT 0.0,
                error TEXT,
                output_paths_json TEXT NOT NULL DEFAULT '[]',
                created_at REAL NOT NULL,
                updated_at REAL NOT NULL
            );

            CREATE TABLE IF NOT EXISTS segments (
                job_id TEXT NOT NULL,
                segment_index INTEGER NOT NULL,
                start_byte INTEGER NOT NULL,
                end_byte INTEGER NOT NULL,
                downloaded_bytes INTEGER NOT NULL DEFAULT 0,
                completed INTEGER NOT NULL DEFAULT 0,
                PRIMARY KEY (job_id, segment_index),
                FOREIGN KEY (job_id) REFERENCES jobs(job_id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS archive (
                media_id TEXT PRIMARY KEY,
                title TEXT,
                source_url TEXT,
                archived_at REAL NOT NULL
            );

            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value_json TEXT NOT NULL
            );
            """
        )
        self._conn.commit()

    def _recover_inflight_locked(self) -> int:
        placeholders = ",".join("?" for _ in INFLIGHT_STATUSES)
        now = time.time()
        cursor = self._conn.execute(
            f"UPDATE jobs SET status = 'paused', speed_bps = 0.0, updated_at = ? "
            f"WHERE status IN ({placeholders})",
            (now, *INFLIGHT_STATUSES),
        )
        self._conn.commit()
        return cursor.rowcount

    def _row_to_job(self, row: sqlite3.Row) -> QueuedJob:
        return QueuedJob(
            job_id=str(row["job_id"]),
            url=str(row["url"]),
            title=str(row["title"]),
            category=str(row["category"]),
            status=str(row["status"]),  # type: ignore[arg-type]
            output_dir=str(row["output_dir"]),
            quality=str(row["quality"]),
            output_mode=str(row["output_mode"]),
            ranking_profile=str(row["ranking_profile"]),
            mp3_bitrate_kbps=int(row["mp3_bitrate_kbps"]),
            sub_langs=tuple(json.loads(row["sub_langs_json"] or "[]")),
            sub_format=str(row["sub_format"]),
            dual_subs=bool(row["dual_subs"]),
            embed_subs=bool(row["embed_subs"]),
            embed_chapters=bool(row["embed_chapters"]),
            sub_bom=bool(row["sub_bom"]),
            media_id=row["media_id"],
            backend_name=row["backend_name"],
            downloaded_bytes=int(row["downloaded_bytes"]),
            total_bytes=int(row["total_bytes"]) if row["total_bytes"] is not None else None,
            speed_bps=float(row["speed_bps"]),
            error=row["error"],
            output_paths=tuple(json.loads(row["output_paths_json"] or "[]")),
            created_at=float(row["created_at"]),
            updated_at=float(row["updated_at"]),
        )

    def add_job(
        self,
        *,
        url: str,
        title: str = "",
        category: str = "video",
        output_dir: str,
        quality: str = "best",
        output_mode: str = "merge",
        ranking_profile: str = "quality",
        mp3_bitrate_kbps: int = 192,
        sub_langs: tuple[str, ...] = (),
        sub_format: str = "srt",
        dual_subs: bool = False,
        embed_subs: bool = False,
        embed_chapters: bool = False,
        sub_bom: bool = False,
        media_id: str | None = None,
        status: JobStatus = "queued",
    ) -> QueuedJob:
        if status not in VALID_STATUSES:
            raise ValueError(f"Invalid job status: {status!r}")
        now = time.time()
        job_id = uuid.uuid4().hex[:12]
        label = title.strip() or url
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO jobs (
                    job_id, url, title, category, status, output_dir,
                    quality, output_mode, ranking_profile, mp3_bitrate_kbps,
                    sub_langs_json, sub_format, dual_subs, embed_subs,
                    embed_chapters, sub_bom, media_id, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    job_id,
                    url,
                    label,
                    category,
                    status,
                    output_dir,
                    quality,
                    output_mode,
                    ranking_profile,
                    mp3_bitrate_kbps,
                    json.dumps(list(sub_langs)),
                    sub_format,
                    int(dual_subs),
                    int(embed_subs),
                    int(embed_chapters),
                    int(sub_bom),
                    media_id,
                    now,
                    now,
                ),
            )
            self._conn.commit()
            row = self._conn.execute("SELECT * FROM jobs WHERE job_id = ?", (job_id,)).fetchone()
        return self._row_to_job(row)

    def get_job(self, job_id: str) -> QueuedJob | None:
        with self._lock:
            row = self._conn.execute("SELECT * FROM jobs WHERE job_id = ?", (job_id,)).fetchone()
        return self._row_to_job(row) if row is not None else None

    def list_jobs(
        self, *, status: str | None = None, category: str | None = None
    ) -> list[QueuedJob]:
        clauses: list[str] = []
        params: list[object] = []
        if status:
            clauses.append("status = ?")
            params.append(status)
        if category:
            clauses.append("category = ?")
            params.append(category)
        where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
        with self._lock:
            rows = self._conn.execute(
                f"SELECT * FROM jobs {where} ORDER BY created_at DESC", params
            ).fetchall()
        return [self._row_to_job(r) for r in rows]

    def update_job(self, job_id: str, **fields: object) -> QueuedJob:
        allowed = {
            "title",
            "category",
            "status",
            "media_id",
            "backend_name",
            "downloaded_bytes",
            "total_bytes",
            "speed_bps",
            "error",
            "output_paths",
        }
        updates: list[str] = []
        params: list[object] = []
        for key, value in fields.items():
            if key not in allowed:
                raise ValueError(f"Unsupported job field: {key!r}")
            if key == "status" and value not in VALID_STATUSES:
                raise ValueError(f"Invalid job status: {value!r}")
            if key == "output_paths":
                updates.append("output_paths_json = ?")
                params.append(json.dumps(list(value)))  # type: ignore[arg-type]
            else:
                updates.append(f"{key} = ?")
                params.append(value)
        updates.append("updated_at = ?")
        params.append(time.time())
        params.append(job_id)
        with self._lock:
            cur = self._conn.execute(
                f"UPDATE jobs SET {', '.join(updates)} WHERE job_id = ?", params
            )
            if cur.rowcount == 0:
                raise KeyError(f"Job not found: {job_id}")
            self._conn.commit()
            row = self._conn.execute("SELECT * FROM jobs WHERE job_id = ?", (job_id,)).fetchone()
        return self._row_to_job(row)

    def remove_job(self, job_id: str) -> bool:
        with self._lock:
            cur = self._conn.execute("DELETE FROM jobs WHERE job_id = ?", (job_id,))
            self._conn.commit()
            return cur.rowcount > 0

    def upsert_segment(self, record: SegmentRecord) -> None:
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO segments (job_id, segment_index, start_byte, end_byte, downloaded_bytes, completed)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(job_id, segment_index) DO UPDATE SET
                    start_byte = excluded.start_byte,
                    end_byte = excluded.end_byte,
                    downloaded_bytes = excluded.downloaded_bytes,
                    completed = excluded.completed
                """,
                (
                    record.job_id,
                    record.segment_index,
                    record.start_byte,
                    record.end_byte,
                    record.downloaded_bytes,
                    int(record.completed),
                ),
            )
            self._conn.commit()

    def list_segments(self, job_id: str) -> list[SegmentRecord]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM segments WHERE job_id = ? ORDER BY segment_index ASC",
                (job_id,),
            ).fetchall()
        return [
            SegmentRecord(
                job_id=str(r["job_id"]),
                segment_index=int(r["segment_index"]),
                start_byte=int(r["start_byte"]),
                end_byte=int(r["end_byte"]),
                downloaded_bytes=int(r["downloaded_bytes"]),
                completed=bool(r["completed"]),
            )
            for r in rows
        ]

    def mark_archived(self, media_id: str, *, title: str = "", source_url: str = "") -> None:
        if not media_id:
            return
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO archive (media_id, title, source_url, archived_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(media_id) DO UPDATE SET
                    title = excluded.title,
                    source_url = excluded.source_url,
                    archived_at = excluded.archived_at
                """,
                (media_id, title, source_url, time.time()),
            )
            self._conn.commit()

    def is_archived(self, media_id: str) -> bool:
        if not media_id:
            return False
        with self._lock:
            row = self._conn.execute(
                "SELECT 1 FROM archive WHERE media_id = ?", (media_id,)
            ).fetchone()
        return row is not None

    def get_settings(self) -> dict[str, Any]:
        merged = dict(DEFAULT_SETTINGS)
        with self._lock:
            rows = self._conn.execute("SELECT key, value_json FROM settings").fetchall()
        for row in rows:
            merged[str(row["key"])] = json.loads(row["value_json"])
        return merged

    def update_settings(self, updates: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            for key, value in updates.items():
                self._conn.execute(
                    """
                    INSERT INTO settings (key, value_json)
                    VALUES (?, ?)
                    ON CONFLICT(key) DO UPDATE SET value_json = excluded.value_json
                    """,
                    (str(key), json.dumps(value)),
                )
            self._conn.commit()
        return self.get_settings()
