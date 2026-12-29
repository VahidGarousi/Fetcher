"""Protocol defining the pluggable backend provider contract."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from ytdl.models import ProbeResult, ResolvedStream, StreamRef, VideoInfo


@runtime_checkable
class BackendProvider(Protocol):
    """Interface implemented by every extraction backend (yt-dlp, Cobalt, etc.)."""

    name: str

    def resolve(self, url: str) -> VideoInfo:
        """Resolve full video metadata and normalized available formats."""

    def get_stream_url(self, url: str, format_id: str) -> ResolvedStream:
        """Resolve a fresh direct download URL for a specific format ID."""

    def probe(self, url: str, stream_ref: StreamRef | None = None) -> ProbeResult:
        """Perform a fast availability check for racing and health checks."""
