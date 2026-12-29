"""Pluggable extraction backends."""

from ytdl.backends.base import BackendProvider
from ytdl.backends.cobalt import CobaltBackend
from ytdl.backends.invidious import InvidiousBackend
from ytdl.backends.piped import PipedBackend
from ytdl.backends.registry import (
    BackendRegistryConfig,
    build_backends,
    extract_youtube_video_id,
)
from ytdl.backends.ytdlp import VALID_PLAYER_CLIENTS, YtDlpBackend

__all__ = [
    "BackendProvider",
    "BackendRegistryConfig",
    "CobaltBackend",
    "InvidiousBackend",
    "PipedBackend",
    "VALID_PLAYER_CLIENTS",
    "YtDlpBackend",
    "build_backends",
    "extract_youtube_video_id",
]
