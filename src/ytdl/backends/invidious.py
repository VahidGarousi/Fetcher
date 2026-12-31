"""Invidious API backend adapter."""

from __future__ import annotations

import time

import httpx

from ytdl.backends.registry import extract_youtube_video_id, request_json
from ytdl.errors import BackendError, FormatNotFoundError
from ytdl.models import (
    FormatKind,
    MediaFormat,
    ProbeResult,
    ResolvedStream,
    StreamRef,
    VideoInfo,
    match_fallback_format,
    normalize_acodec_family,
    normalize_vcodec_family,
)


def _parse_height(resolution: str | None) -> int | None:
    if not resolution:
        return None
    digits = "".join(ch for ch in resolution if ch.isdigit())
    return int(digits) if digits else None


def _ext_from_mime(mime_type: str | None, fallback: str) -> str:
    if not mime_type:
        return fallback
    base = mime_type.split(";", 1)[0].strip()
    if "/" in base:
        subtype = base.split("/", 1)[1].lower()
        return "m4a" if subtype == "mp4" and base.startswith("audio/") else subtype
    return fallback


class InvidiousBackend:
    """Backend adapter for Invidious ``/api/v1/videos`` instances."""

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
        self.name = f"invidious:{self.instance_url}"

    def resolve(self, url: str) -> VideoInfo:
        video_id = extract_youtube_video_id(url)
        payload = request_json(
            method="GET",
            url=f"{self.instance_url}/api/v1/videos/{video_id}",
            backend=self.name,
            timeout=self.timeout,
            client=self._client,
            proxy_url=self.proxy_url,
        )
        if "error" in payload and payload["error"]:
            raise BackendError(f"{self.name} error: {payload['error']}", backend=self.name)

        formats: list[MediaFormat] = []
        for idx, raw in enumerate(payload.get("adaptiveFormats") or []):  # type: ignore[arg-type]
            if not isinstance(raw, dict) or not raw.get("url"):
                continue
            mime = str(raw.get("type") or "")
            is_audio = mime.startswith("audio/")
            kind: FormatKind = "audio" if is_audio else "video"
            bitrate_bps = float(raw["bitrate"]) if raw.get("bitrate") else None
            vcodec = None if is_audio else str(raw.get("encoding") or "")
            acodec = str(raw.get("encoding") or "") if is_audio else None
            formats.append(
                MediaFormat(
                    format_id=f"inv-adapt-{raw.get('itag', idx)}",
                    ext=_ext_from_mime(mime, "m4a" if is_audio else "mp4"),
                    kind=kind,
                    url=str(raw["url"]),
                    backend_name=self.name,
                    height=None if is_audio else _parse_height(raw.get("resolution")),
                    fps=float(raw["fps"]) if raw.get("fps") is not None else None,
                    vcodec=vcodec,
                    acodec=acodec,
                    abr_kbps=(bitrate_bps / 1000.0) if is_audio and bitrate_bps else None,
                    tbr_kbps=(bitrate_bps / 1000.0) if not is_audio and bitrate_bps else None,
                    filesize=int(raw["clen"]) if str(raw.get("clen", "")).isdigit() else None,
                    vcodec_family=normalize_vcodec_family(vcodec),
                    acodec_family=normalize_acodec_family(acodec),
                )
            )

        for idx, raw in enumerate(payload.get("formatStreams") or []):  # type: ignore[arg-type]
            if not isinstance(raw, dict) or not raw.get("url"):
                continue
            mime = str(raw.get("type") or "")
            formats.append(
                MediaFormat(
                    format_id=f"inv-prog-{raw.get('itag', idx)}",
                    ext=_ext_from_mime(mime, "mp4"),
                    kind="progressive",
                    url=str(raw["url"]),
                    backend_name=self.name,
                    height=_parse_height(raw.get("resolution") or raw.get("qualityLabel")),
                    fps=float(raw["fps"]) if raw.get("fps") is not None else None,
                    vcodec="h264",
                    acodec="aac",
                )
            )

        return VideoInfo(
            video_id=video_id,
            title=str(payload.get("title") or "Untitled"),
            url=url,
            formats=tuple(formats),
            backend_name=self.name,
            duration_seconds=(
                int(payload["lengthSeconds"]) if payload.get("lengthSeconds") is not None else None
            ),
            uploader=str(payload["author"]) if payload.get("author") else None,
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
