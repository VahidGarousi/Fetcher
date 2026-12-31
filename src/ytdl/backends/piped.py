"""Piped API backend adapter."""

from __future__ import annotations

import time

import httpx

from ytdl.backends.registry import extract_youtube_video_id, request_json
from ytdl.errors import BackendError, FormatNotFoundError
from ytdl.models import (
    MediaFormat,
    ProbeResult,
    ResolvedStream,
    StreamRef,
    VideoInfo,
    match_fallback_format,
    normalize_acodec_family,
    normalize_vcodec_family,
)


class PipedBackend:
    """Backend adapter for Piped JSON API instances."""

    supports_adaptive = True
    supports_mp3_direct = False
    supports_range = True

    def __init__(
        self,
        instance_url: str,
        *,
        timeout: float = 8.0,
        proxy_url: str | None = None,
        client: httpx.Client | None = None,
    ) -> None:
        self.instance_url = instance_url.rstrip("/")
        self.timeout = timeout
        self.proxy_url = proxy_url.strip() if proxy_url else None
        self._client = client
        self.name = f"piped:{self.instance_url}"

    def resolve(self, url: str) -> VideoInfo:
        video_id = extract_youtube_video_id(url)
        payload = request_json(
            method="GET",
            url=f"{self.instance_url}/streams/{video_id}",
            backend=self.name,
            timeout=self.timeout,
            client=self._client,
            proxy_url=self.proxy_url,
        )
        if "error" in payload and payload["error"]:
            raise BackendError(f"{self.name} error: {payload['error']}", backend=self.name)

        formats: list[MediaFormat] = []
        for idx, raw in enumerate(payload.get("videoStreams") or []):  # type: ignore[arg-type]
            if not isinstance(raw, dict) or not raw.get("url"):
                continue
            video_only = bool(raw.get("videoOnly", False))
            fmt_ext = str(raw.get("format") or "mp4").lower()
            if fmt_ext == "mpeg_4":
                fmt_ext = "mp4"
            vcodec = str(raw["codec"]) if raw.get("codec") else None
            acodec = None if video_only else "aac"
            formats.append(
                MediaFormat(
                    format_id=f"piped-v-{raw.get('itag', idx)}",
                    ext=fmt_ext,
                    kind="video" if video_only else "progressive",
                    url=str(raw["url"]),
                    backend_name=self.name,
                    width=int(raw["width"]) if raw.get("width") is not None else None,
                    height=int(raw["height"]) if raw.get("height") is not None else None,
                    fps=float(raw["fps"]) if raw.get("fps") is not None else None,
                    vcodec=vcodec,
                    acodec=acodec,
                    tbr_kbps=(float(raw["bitrate"]) / 1000.0) if raw.get("bitrate") else None,
                    filesize=int(raw["contentLength"]) if raw.get("contentLength") else None,
                    vcodec_family=normalize_vcodec_family(vcodec),
                    acodec_family=normalize_acodec_family(acodec),
                )
            )

        for idx, raw in enumerate(payload.get("audioStreams") or []):  # type: ignore[arg-type]
            if not isinstance(raw, dict) or not raw.get("url"):
                continue
            fmt_ext = str(raw.get("format") or "m4a").lower()
            if fmt_ext == "m4a":
                fmt_ext = "m4a"
            bitrate_bps = raw.get("bitrate")
            acodec = str(raw["codec"]) if raw.get("codec") else None
            formats.append(
                MediaFormat(
                    format_id=f"piped-a-{raw.get('itag', idx)}",
                    ext=fmt_ext,
                    kind="audio",
                    url=str(raw["url"]),
                    backend_name=self.name,
                    acodec=acodec,
                    abr_kbps=(float(bitrate_bps) / 1000.0) if bitrate_bps else None,
                    filesize=int(raw["contentLength"]) if raw.get("contentLength") else None,
                    acodec_family=normalize_acodec_family(acodec),
                )
            )

        return VideoInfo(
            video_id=video_id,
            title=str(payload.get("title") or "Untitled"),
            url=url,
            formats=tuple(formats),
            backend_name=self.name,
            duration_seconds=(
                int(payload["duration"]) if payload.get("duration") is not None else None
            ),
            uploader=str(payload["uploader"]) if payload.get("uploader") else None,
            thumbnail_url=str(payload["thumbnailUrl"]) if payload.get("thumbnailUrl") else None,
        )

    def get_stream_url(self, url: str, format_id: str) -> ResolvedStream:
        info = self.resolve(url)
        for fmt in info.formats:
            if fmt.format_id == format_id:
                return ResolvedStream(
                    url=fmt.url,
                    backend_name=self.name,
                    format_id=fmt.format_id,
                    ext=fmt.ext,
                    filesize=fmt.filesize,
                )
        raise FormatNotFoundError(
            f"Format {format_id!r} not found by {self.name}", backend=self.name
        )

    def probe(self, url: str, stream_ref: StreamRef | None = None) -> ProbeResult:
        started = time.monotonic()
        try:
            info = self.resolve(url)
            elapsed_ms = (time.monotonic() - started) * 1000.0
            match = None
            if stream_ref is not None:
                match = match_fallback_format(info.formats, stream_ref)
            elif info.formats:
                match = info.formats[0]
            resolved = (
                ResolvedStream(
                    url=match.url,
                    backend_name=self.name,
                    format_id=match.format_id,
                    ext=match.ext,
                    filesize=match.filesize,
                )
                if match is not None
                else None
            )
            return ProbeResult(
                backend_name=self.name,
                available=match is not None,
                supports_range=self.supports_range,
                ttfb_ms=elapsed_ms,
                resolved_stream=resolved,
            )
        except BackendError as exc:
            return ProbeResult(backend_name=self.name, available=False, error=str(exc))
