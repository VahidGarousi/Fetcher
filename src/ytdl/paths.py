"""OS/XDG-aware directory resolution for ytdl."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
import os
from pathlib import Path

APP_DIR_NAME = "ytdl"


@dataclass(frozen=True)
class AppPaths:
    """Resolved filesystem directories used by the CLI."""

    config_dir: Path
    state_dir: Path
    log_dir: Path


def _non_empty(env: Mapping[str, str], key: str) -> str | None:
    value = env.get(key)
    if value is None:
        return None
    stripped = value.strip()
    return stripped if stripped else None


def resolve_paths(
    env: Mapping[str, str] | None = None,
    home: Path | None = None,
) -> AppPaths:
    """Resolve config, state, and log directories without creating them.

    Precedence:
      1. Explicit ``YTDL_CONFIG_DIR`` / ``YTDL_STATE_DIR``
      2. ``XDG_CONFIG_HOME`` / ``XDG_STATE_HOME`` (+ ``/ytdl``)
      3. ``~/.config/ytdl`` / ``~/.local/state/ytdl``
    """
    environ = os.environ if env is None else env
    base_home = Path.home() if home is None else Path(home)

    explicit_config = _non_empty(environ, "YTDL_CONFIG_DIR")
    if explicit_config is not None:
        config_dir = Path(explicit_config).expanduser()
    else:
        xdg_config = _non_empty(environ, "XDG_CONFIG_HOME")
        if xdg_config is not None:
            config_dir = Path(xdg_config).expanduser() / APP_DIR_NAME
        else:
            config_dir = base_home / ".config" / APP_DIR_NAME

    explicit_state = _non_empty(environ, "YTDL_STATE_DIR")
    if explicit_state is not None:
        state_dir = Path(explicit_state).expanduser()
    else:
        xdg_state = _non_empty(environ, "XDG_STATE_HOME")
        if xdg_state is not None:
            state_dir = Path(xdg_state).expanduser() / APP_DIR_NAME
        else:
            state_dir = base_home / ".local" / "state" / APP_DIR_NAME

    return AppPaths(
        config_dir=config_dir,
        state_dir=state_dir,
        log_dir=state_dir / "logs",
    )


def ensure_dirs(paths: AppPaths) -> AppPaths:
    """Create config, state, and log directories idempotently."""
    for directory in (paths.config_dir, paths.state_dir, paths.log_dir):
        directory.mkdir(parents=True, exist_ok=True)
    return paths


def default_downloads_dir(
    env: Mapping[str, str] | None = None,
    home: Path | None = None,
) -> Path:
    """Resolve the default user Downloads directory without creating it."""
    environ = os.environ if env is None else env
    base_home = Path.home() if home is None else Path(home)

    explicit = _non_empty(environ, "XDG_DOWNLOAD_DIR")
    if explicit is not None:
        return Path(explicit).expanduser()
    return base_home / "Downloads"
