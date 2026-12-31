"""Cobalt JSON API backend adapter."""

from __future__ import annotations

import time

import httpx

from ytdl.backends.registry import request_json
from ytdl.errors import BackendError, FormatNotFoundError
from ytdl.models import MediaFormat, ProbeResult, ResolvedStream, StreamRef, VideoInfo


class CobaltBackend:
    """Backend adapter for self-hosted or configured Cobalt API instances."""

    supports_adaptive = False
    supports_mp3_direct = True
    supports_range = True

    def __init__(
        self,
        instance_url: str,
        *,
        timeout: float = 8.0,
        video_quality: str = "1080",
        audio_format: str = "mp3",
        proxy_url: str | None = None,
        client: httpx.Client | None = None,
    ) -> None:
        self.instance_url = instance_url.rstrip("/")
        self.timeout = timeout
        self.video_quality = video_quality
        self.audio_format = audio_format
        self.proxy_url = proxy_url.strip() if proxy_url else None
        self._client = client
        self.name = f"cobalt:{self.instance_url}"

    def _request_media(self, url: str, *, audio_only: bool = False) -> dict[str, object]:
        body: dict[str, object] = {
            "url": url,
            "videoQuality": self.video_quality,
            "audioFormat": self.audio_format,
        }
        if audio_only:
            body["downloadMode"] = "audio"
        payload = request_json(
            method="POST",
            url=f"{self.instance_url}/",
            backend=self.name,
            timeout=self.timeout,
            client=self._client,
            json_body=body,
            headers={"Accept": "application/json", "Content-Type": "application/json"},
            proxy_url=self.proxy_url,
        )
        status = str(payload.get("status") or "")
        if status == "error":
            err_info = payload.get("error")
            raise BackendError(f"{self.name} error: {err_info}", backend=self.name)
        return payload

    def resolve(self, url: str) -> VideoInfo:
        payload = self._request_media(url, audio_only=False)
        status = str(payload.get("status") or "")
        formats: list[MediaFormat] = []

        if status in {"tunnel", "redirect"} and payload.get("url"):
            stream_url = str(payload["url"])
            filename = str(payload.get("filename") or "video.mp4")
            ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else "mp4"
            formats.append(
                MediaFormat(
                    format_id="cobalt-video",
                    ext=ext,
                    kind="progressive",
                    url=stream_url,
                    backend_name=self.name,
                    height=int(self.video_quality) if self.video_quality.isdigit() else None,
                    vcodec="h264",
                    acodec="aac",
                )
            )
        elif status == "picker" and isinstance(payload.get("picker"), list):
            for idx, item in enumerate(payload["picker"]):
                if isinstance(item, dict) and item.get("url"):
                    kind = "audio" if item.get("type") == "audio" else "progressive"
                    formats.append(
                        MediaFormat(
                            format_id=f"cobalt-picker-{idx}",
                            ext="mp3" if kind == "audio" else "mp4",
                            kind=kind,
                            url=str(item["url"]),
                            backend_name=self.name,
                        )
                    )
        else:
            raise BackendError(f"{self.name} returned unsupported status {status!r}", backend=self.name)

        return VideoInfo(
            video_id="",
            title=str(payload.get("filename") or "Untitled"),
            url=url,
            formats=tuple(formats),
            backend_name=self.name,
        )

    def get_stream_url(self, url: str, format_id: str) -> ResolvedStream:
        audio_only = "audio" in format_id or "mp3" in format_id
        payload = self._request_media(url, audio_only=audio_only)
        stream_url = payload.get("url")
        if stream_url:
            return ResolvedStream(
                url=str(stream_url),
                backend_name=self.name,
                format_id=format_id,
                ext=self.audio_format if audio_only else "mp4",
            )
        raise FormatNotFoundError(
            f"{self.name} could not resolve stream for {format_id!r}",
            backend=self.name,
        )

    def probe(self, url: str, stream_ref: StreamRef | None = None) -> ProbeResult:
        started = time.monotonic()
        try:
            info = self.resolve(url)
            elapsed_ms = (time.monotonic() - started) * 1000.0
            match = info.formats[0] if info.formats else None
            resolved = (
                ResolvedStream(
                    url=match.url,
                    backend_name=self.name,
                    format_id=stream_ref.format_id if stream_ref else match.format_id,
                    ext=match.ext,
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
