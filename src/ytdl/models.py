"""Normalized domain models shared across backends, picker, downloader, and racer."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

FormatKind = Literal["video", "audio", "progressive"]


@dataclass(frozen=True)
class MediaFormat:
    """A single downloadable media stream returned by a backend."""

    format_id: str
    ext: str
    kind: FormatKind
    url: str
    backend_name: str
    width: int | None = None
    height: int | None = None
    fps: float | None = None
    vcodec: str | None = None
    acodec: str | None = None
    abr_kbps: float | None = None
    tbr_kbps: float | None = None
    filesize: int | None = None
    language: str | None = None
    note: str | None = None
    player_client: str | None = None
    http_headers: dict[str, str] = field(default_factory=dict)

    @property
    def resolution_label(self) -> str:
        if self.height:
            fps_suffix = f"{int(round(self.fps))}fps" if self.fps and self.fps > 30 else ""
            return f"{self.height}p{fps_suffix}"
        if self.kind == "audio":
            return "audio"
        return "unknown"

    @property
    def codec_label(self) -> str:
        parts = []
        if self.vcodec and self.vcodec != "none":
            parts.append(self.vcodec.split(".")[0])
        if self.acodec and self.acodec != "none":
            parts.append(self.acodec.split(".")[0])
        return "+".join(parts) if parts else "unknown"

    def to_stream_ref(self, source_url: str) -> StreamRef:
        return StreamRef(
            source_url=source_url,
            format_id=self.format_id,
            backend_name=self.backend_name,
            ext=self.ext,
            kind=self.kind,
            height=self.height,
            fps=self.fps,
            vcodec=self.vcodec,
            acodec=self.acodec,
            abr_kbps=self.abr_kbps,
            filesize=self.filesize,
            player_client=self.player_client,
        )


@dataclass(frozen=True)
class VideoInfo:
    """Normalized metadata and available streams for a single video."""

    video_id: str
    title: str
    url: str
    formats: tuple[MediaFormat, ...]
    backend_name: str
    duration_seconds: int | None = None
    uploader: str | None = None
    upload_year: int | None = None
    thumbnail_url: str | None = None

    @property
    def video_formats(self) -> list[MediaFormat]:
        return sorted(
            [f for f in self.formats if f.kind == "video"],
            key=lambda f: (f.height or 0, f.fps or 0, f.tbr_kbps or 0),
            reverse=True,
        )

    @property
    def audio_formats(self) -> list[MediaFormat]:
        return sorted(
            [f for f in self.formats if f.kind == "audio"],
            key=lambda f: (f.abr_kbps or f.tbr_kbps or 0, f.filesize or 0),
            reverse=True,
        )

    @property
    def progressive_formats(self) -> list[MediaFormat]:
        return sorted(
            [f for f in self.formats if f.kind == "progressive"],
            key=lambda f: (f.height or 0, f.fps or 0, f.tbr_kbps or 0),
            reverse=True,
        )


@dataclass(frozen=True)
class StreamRef:
    """Stable fingerprint used for resuming downloads and refreshing expired URLs."""

    source_url: str
    format_id: str
    backend_name: str
    ext: str
    kind: FormatKind
    height: int | None = None
    fps: float | None = None
    vcodec: str | None = None
    acodec: str | None = None
    abr_kbps: float | None = None
    filesize: int | None = None
    player_client: str | None = None

    def to_dict(self) -> dict[str, object]:
        return {
            "source_url": self.source_url,
            "format_id": self.format_id,
            "backend_name": self.backend_name,
            "ext": self.ext,
            "kind": self.kind,
            "height": self.height,
            "fps": self.fps,
            "vcodec": self.vcodec,
            "acodec": self.acodec,
            "abr_kbps": self.abr_kbps,
            "filesize": self.filesize,
            "player_client": self.player_client,
        }

    @classmethod
    def from_dict(cls, data: dict[str, object]) -> StreamRef:
        return cls(
            source_url=str(data["source_url"]),
            format_id=str(data["format_id"]),
            backend_name=str(data["backend_name"]),
            ext=str(data["ext"]),
            kind=str(data["kind"]),  # type: ignore[arg-type]
            height=int(data["height"]) if data.get("height") is not None else None,
            fps=float(data["fps"]) if data.get("fps") is not None else None,
            vcodec=str(data["vcodec"]) if data.get("vcodec") is not None else None,
            acodec=str(data["acodec"]) if data.get("acodec") is not None else None,
            abr_kbps=float(data["abr_kbps"]) if data.get("abr_kbps") is not None else None,
            filesize=int(data["filesize"]) if data.get("filesize") is not None else None,
            player_client=(
                str(data["player_client"]) if data.get("player_client") is not None else None
            ),
        )


@dataclass(frozen=True)
class ResolvedStream:
    """Freshly resolved downloadable URL with request headers."""

    url: str
    backend_name: str
    format_id: str
    ext: str
    filesize: int | None = None
    headers: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class ProbeResult:
    """Outcome of probing a backend for availability, Range support, and speed."""

    backend_name: str
    available: bool
    supports_range: bool = False
    ttfb_ms: float | None = None
    bytes_per_sec: float | None = None
    error: str | None = None
    resolved_stream: ResolvedStream | None = None
