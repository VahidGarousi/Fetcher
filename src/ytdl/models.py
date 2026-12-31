"""Normalized domain models shared across backends, picker, downloader, and racer."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Literal

FormatKind = Literal["video", "audio", "progressive", "image"]
RankingProfile = Literal["quality", "compatibility"]

_VIDEO_CODEC_RANK_QUALITY = {"av1": 4, "vp9": 3, "hevc": 2, "h264": 1}
_VIDEO_CODEC_RANK_COMPAT = {"h264": 4, "hevc": 3, "vp9": 2, "av1": 1}
_AUDIO_CODEC_RANK_QUALITY = {"flac": 4, "opus": 3, "aac": 2, "vorbis": 1, "mp3": 0}
_AUDIO_CODEC_RANK_COMPAT = {"aac": 4, "mp3": 3, "opus": 2, "vorbis": 1, "flac": 0}


def normalize_vcodec_family(codec: str | None) -> str | None:
    """Map raw codec strings (e.g. ``av01.0.05M.08``) to canonical family names."""
    if not codec:
        return None
    raw = codec.strip().lower()
    if not raw or raw == "none":
        return None
    if raw.startswith("av01") or raw == "av1":
        return "av1"
    if raw.startswith(("vp09", "vp9")):
        return "vp9"
    if raw.startswith(("hev1", "hvc1", "hevc", "h265")):
        return "hevc"
    if raw.startswith(("avc1", "avc", "h264")):
        return "h264"
    return raw.split(".", 1)[0]


def normalize_acodec_family(codec: str | None) -> str | None:
    """Map raw audio codec strings (e.g. ``mp4a.40.2``) to canonical family names."""
    if not codec:
        return None
    raw = codec.strip().lower()
    if not raw or raw == "none":
        return None
    if raw.startswith("opus"):
        return "opus"
    if raw.startswith(("mp4a", "aac")):
        return "aac"
    if raw.startswith("vorbis"):
        return "vorbis"
    if raw.startswith("flac"):
        return "flac"
    if raw.startswith("mp3"):
        return "mp3"
    return raw.split(".", 1)[0]


def normalize_dynamic_range(value: str | None) -> str | None:
    """Normalize dynamic range labels (``SDR``, ``HDR10``, ``HLG``, etc.)."""
    if not value:
        return None
    upper = value.strip().upper()
    if not upper or upper == "NONE":
        return None
    if upper == "HDR":
        return "HDR10"
    return upper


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
    vcodec_family: str | None = None
    acodec_family: str | None = None
    dynamic_range: str | None = None
    bit_depth: int | None = None
    sample_rate_hz: int | None = None
    channels: int | None = None
    is_original_audio: bool = False
    is_drc: bool = False
    has_drm: bool = False

    def __post_init__(self) -> None:
        if self.vcodec_family is None and self.vcodec is not None:
            object.__setattr__(self, "vcodec_family", normalize_vcodec_family(self.vcodec))
        if self.acodec_family is None and self.acodec is not None:
            object.__setattr__(self, "acodec_family", normalize_acodec_family(self.acodec))
        if self.dynamic_range is not None:
            object.__setattr__(self, "dynamic_range", normalize_dynamic_range(self.dynamic_range))

    @property
    def is_hdr(self) -> bool:
        return bool(self.dynamic_range and self.dynamic_range.upper() != "SDR")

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
            vcodec_family=self.vcodec_family,
            acodec_family=self.acodec_family,
            dynamic_range=self.dynamic_range,
            bit_depth=self.bit_depth,
            sample_rate_hz=self.sample_rate_hz,
            channels=self.channels,
            language=self.language,
            is_original_audio=self.is_original_audio,
            is_drc=self.is_drc,
            has_drm=self.has_drm,
        )


def _video_sort_key(
    fmt: MediaFormat, profile: RankingProfile
) -> tuple[bool, int, float, bool, int, float, int]:
    codec_ranks = (
        _VIDEO_CODEC_RANK_COMPAT if profile == "compatibility" else _VIDEO_CODEC_RANK_QUALITY
    )
    family = fmt.vcodec_family or normalize_vcodec_family(fmt.vcodec) or ""
    hdr_pref = (not fmt.is_hdr) if profile == "compatibility" else fmt.is_hdr
    return (
        not fmt.has_drm,
        fmt.height or 0,
        fmt.fps or 0.0,
        hdr_pref,
        codec_ranks.get(family, 0),
        fmt.tbr_kbps or 0.0,
        fmt.filesize or 0,
    )


def _audio_sort_key(
    fmt: MediaFormat, profile: RankingProfile
) -> tuple[bool, bool, bool, int, float, int]:
    codec_ranks = (
        _AUDIO_CODEC_RANK_COMPAT if profile == "compatibility" else _AUDIO_CODEC_RANK_QUALITY
    )
    family = fmt.acodec_family or normalize_acodec_family(fmt.acodec) or ""
    return (
        not fmt.has_drm,
        fmt.is_original_audio,
        not fmt.is_drc,
        codec_ranks.get(family, 0),
        fmt.abr_kbps or fmt.tbr_kbps or 0.0,
        fmt.filesize or 0,
    )


def rank_video_formats(
    formats: Sequence[MediaFormat], profile: RankingProfile = "quality"
) -> list[MediaFormat]:
    """Rank video (or progressive) streams according to ``quality`` or ``compatibility``."""
    return sorted(formats, key=lambda f: _video_sort_key(f, profile), reverse=True)


def rank_audio_formats(
    formats: Sequence[MediaFormat], profile: RankingProfile = "quality"
) -> list[MediaFormat]:
    """Rank audio streams preferring non-DRM, original non-DRC tracks and profile codec."""
    return sorted(formats, key=lambda f: _audio_sort_key(f, profile), reverse=True)


def match_fallback_format(
    formats: Sequence[MediaFormat], stream_ref: StreamRef
) -> MediaFormat | None:
    """Find the exact or closest attribute-preserving fallback format for ``stream_ref``."""
    exact = next((f for f in formats if f.format_id == stream_ref.format_id), None)
    if exact is not None:
        return exact

    candidates = [f for f in formats if f.kind == stream_ref.kind]
    if not candidates:
        return None

    if stream_ref.kind == "audio":
        ref_lang = (stream_ref.language or "").strip().lower()
        ref_family = stream_ref.acodec_family or normalize_acodec_family(stream_ref.acodec)

        def audio_score(fmt: MediaFormat) -> tuple[bool, bool, bool, bool, bool, float, float]:
            fmt_lang = (fmt.language or "").strip().lower()
            lang_match = bool(ref_lang and fmt_lang == ref_lang)
            orig_match = (
                fmt.is_original_audio
                if stream_ref.is_original_audio
                else fmt.is_original_audio
            )
            drc_match = (not fmt.is_drc) if not stream_ref.is_drc else True
            fmt_family = fmt.acodec_family or normalize_acodec_family(fmt.acodec)
            codec_match = bool(ref_family and fmt_family == ref_family)
            abr = fmt.abr_kbps or fmt.tbr_kbps or 0.0
            abr_tie = (
                -abs(abr - stream_ref.abr_kbps) if stream_ref.abr_kbps is not None else abr
            )
            return (
                not fmt.has_drm,
                lang_match,
                orig_match,
                drc_match,
                codec_match,
                abr_tie,
                float(fmt.filesize or 0),
            )

        return max(candidates, key=audio_score)

    ref_family = stream_ref.vcodec_family or normalize_vcodec_family(stream_ref.vcodec)
    ref_dr = normalize_dynamic_range(stream_ref.dynamic_range)

    def video_score(fmt: MediaFormat) -> tuple[bool, bool, int, bool, bool, float, float]:
        height_match = stream_ref.height is not None and fmt.height == stream_ref.height
        height_delta = (
            -abs((fmt.height or 0) - stream_ref.height)
            if stream_ref.height is not None
            else (fmt.height or 0)
        )
        fmt_family = fmt.vcodec_family or normalize_vcodec_family(fmt.vcodec)
        codec_match = bool(ref_family and fmt_family == ref_family)
        if ref_dr is not None:
            dr_match = normalize_dynamic_range(fmt.dynamic_range) == ref_dr
        else:
            dr_match = not fmt.is_hdr
        fps_tie = (
            -abs((fmt.fps or 0.0) - stream_ref.fps)
            if stream_ref.fps is not None
            else (fmt.fps or 0.0)
        )
        return (
            not fmt.has_drm,
            height_match,
            height_delta,
            codec_match,
            dr_match,
            fps_tie,
            fmt.tbr_kbps or 0.0,
        )

    return max(candidates, key=video_score)


@dataclass(frozen=True)
class SubtitleVariant:
    """A single downloadable subtitle representation (e.g. vtt, srt, json3)."""

    ext: str
    url: str
    name: str | None = None


@dataclass(frozen=True)
class SubtitleTrack:
    """Normalized manual or auto-generated subtitle track for a language."""

    lang: str
    is_auto: bool
    variants: tuple[SubtitleVariant, ...]
    name: str | None = None


@dataclass(frozen=True)
class Chapter:
    """Normalized media chapter marker."""

    start_seconds: float
    end_seconds: float
    title: str


@dataclass(frozen=True)
class ImageAsset:
    """A single downloadable image (e.g. Instagram photo post or carousel slide)."""

    url: str
    ext: str = "jpg"
    width: int | None = None
    height: int | None = None
    index: int = 1
    http_headers: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class VideoInfo:
    """Normalized metadata and available streams for a single video or media post."""

    video_id: str
    title: str
    url: str
    formats: tuple[MediaFormat, ...]
    backend_name: str
    duration_seconds: int | None = None
    uploader: str | None = None
    upload_year: int | None = None
    thumbnail_url: str | None = None
    subtitles: tuple[SubtitleTrack, ...] = ()
    automatic_captions: tuple[SubtitleTrack, ...] = ()
    chapters: tuple[Chapter, ...] = ()
    platform: str = "generic"
    images: tuple[ImageAsset, ...] = ()

    @property
    def video_formats(self) -> list[MediaFormat]:
        return rank_video_formats(
            [f for f in self.formats if f.kind == "video"], profile="quality"
        )

    @property
    def audio_formats(self) -> list[MediaFormat]:
        return rank_audio_formats(
            [f for f in self.formats if f.kind == "audio"], profile="quality"
        )

    @property
    def progressive_formats(self) -> list[MediaFormat]:
        return rank_video_formats(
            [f for f in self.formats if f.kind == "progressive"], profile="quality"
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
    vcodec_family: str | None = None
    acodec_family: str | None = None
    dynamic_range: str | None = None
    bit_depth: int | None = None
    sample_rate_hz: int | None = None
    channels: int | None = None
    language: str | None = None
    is_original_audio: bool = False
    is_drc: bool = False
    has_drm: bool = False

    def __post_init__(self) -> None:
        if self.vcodec_family is None and self.vcodec is not None:
            object.__setattr__(self, "vcodec_family", normalize_vcodec_family(self.vcodec))
        if self.acodec_family is None and self.acodec is not None:
            object.__setattr__(self, "acodec_family", normalize_acodec_family(self.acodec))
        if self.dynamic_range is not None:
            object.__setattr__(self, "dynamic_range", normalize_dynamic_range(self.dynamic_range))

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
            "vcodec_family": self.vcodec_family,
            "acodec_family": self.acodec_family,
            "dynamic_range": self.dynamic_range,
            "bit_depth": self.bit_depth,
            "sample_rate_hz": self.sample_rate_hz,
            "channels": self.channels,
            "language": self.language,
            "is_original_audio": self.is_original_audio,
            "is_drc": self.is_drc,
            "has_drm": self.has_drm,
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
            vcodec_family=(
                str(data["vcodec_family"]) if data.get("vcodec_family") is not None else None
            ),
            acodec_family=(
                str(data["acodec_family"]) if data.get("acodec_family") is not None else None
            ),
            dynamic_range=(
                str(data["dynamic_range"]) if data.get("dynamic_range") is not None else None
            ),
            bit_depth=int(data["bit_depth"]) if data.get("bit_depth") is not None else None,
            sample_rate_hz=(
                int(data["sample_rate_hz"]) if data.get("sample_rate_hz") is not None else None
            ),
            channels=int(data["channels"]) if data.get("channels") is not None else None,
            language=str(data["language"]) if data.get("language") is not None else None,
            is_original_audio=bool(data.get("is_original_audio", False)),
            is_drc=bool(data.get("is_drc", False)),
            has_drm=bool(data.get("has_drm", False)),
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
