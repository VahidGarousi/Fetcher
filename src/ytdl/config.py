"""Persistent TOML user configuration and safe filename templating."""

from __future__ import annotations

from dataclasses import dataclass, field, replace
import os
from pathlib import Path
import re
import threading
import tomllib

from ytdl.backends.registry import BackendRegistryConfig
from ytdl.models import VideoInfo
from ytdl.paths import default_downloads_dir, resolve_paths
from ytdl.picker import OutputMode

CONFIG_FILENAME = "config.toml"
_INVALID_FILENAME_RE = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_WHITESPACE_RE = re.compile(r"\s+")


@dataclass(frozen=True)
class UserConfig:
    """User preferences loaded from ``<config_dir>/config.toml``."""

    output_dir: Path = field(default_factory=default_downloads_dir)
    filename_template: str = "{title} [{id}]"
    default_quality: str = "best"
    default_mp3_bitrate: int = 192
    default_output_mode: OutputMode = "merge"
    ytdlp_clients: tuple[str, ...] = ("default",)
    cobalt_instances: tuple[str, ...] = ()
    piped_instances: tuple[str, ...] = ()
    invidious_instances: tuple[str, ...] = ()
    race_timeout: float = 6.0
    no_race: bool = False
    cookies_from_browser: str | None = None
    cookies_file: str | None = None

    def to_registry_config(self) -> BackendRegistryConfig:
        return BackendRegistryConfig(
            enable_ytdlp=True,
            ytdlp_clients=self.ytdlp_clients,
            cobalt_instances=self.cobalt_instances,
            piped_instances=self.piped_instances,
            invidious_instances=self.invidious_instances,
            api_timeout=self.race_timeout,
            cookies_from_browser=self.cookies_from_browser,
            cookies_file=self.cookies_file,
        )

    def with_overrides(
        self,
        *,
        output_dir: Path | None = None,
        quality: str | None = None,
        mp3_bitrate: int | None = None,
        output_mode: OutputMode | None = None,
        no_race: bool | None = None,
        cookies_from_browser: str | None = None,
        cookies_file: str | None = None,
    ) -> UserConfig:
        updates: dict[str, object] = {}
        if output_dir is not None:
            updates["output_dir"] = output_dir
        if quality is not None:
            updates["default_quality"] = quality
        if mp3_bitrate is not None:
            updates["default_mp3_bitrate"] = mp3_bitrate
        if output_mode is not None:
            updates["default_output_mode"] = output_mode
        if no_race is not None:
            updates["no_race"] = no_race
        if cookies_from_browser is not None:
            updates["cookies_from_browser"] = cookies_from_browser or None
        if cookies_file is not None:
            updates["cookies_file"] = cookies_file or None
        return replace(self, **updates)  # type: ignore[arg-type]


def config_file_path(config_dir: Path | None = None) -> Path:
    base = resolve_paths().config_dir if config_dir is None else config_dir
    return base / CONFIG_FILENAME


def _tuple_of_strings(value: object, fallback: tuple[str, ...]) -> tuple[str, ...]:
    if isinstance(value, list):
        return tuple(str(v).strip() for v in value if str(v).strip())
    return fallback


def load_config(path: Path | None = None) -> UserConfig:
    """Load ``UserConfig`` from TOML, returning defaults if the file is missing."""
    target = config_file_path() if path is None else Path(path)
    if not target.exists():
        return UserConfig()

    raw = tomllib.loads(target.read_text(encoding="utf-8"))
    defaults = UserConfig()
    output_dir_raw = raw.get("output_dir")
    mode_raw = str(raw.get("default_output_mode") or defaults.default_output_mode)
    output_mode: OutputMode = (
        mode_raw if mode_raw in {"merge", "audio_only", "both", "audio_copy"} else "merge"  # type: ignore[assignment]
    )
    return UserConfig(
        output_dir=(
            Path(str(output_dir_raw)).expanduser() if output_dir_raw else defaults.output_dir
        ),
        filename_template=str(raw.get("filename_template") or defaults.filename_template),
        default_quality=str(raw.get("default_quality") or defaults.default_quality),
        default_mp3_bitrate=int(raw.get("default_mp3_bitrate", defaults.default_mp3_bitrate)),
        default_output_mode=output_mode,
        ytdlp_clients=_tuple_of_strings(raw.get("ytdlp_clients"), defaults.ytdlp_clients),
        cobalt_instances=_tuple_of_strings(raw.get("cobalt_instances"), defaults.cobalt_instances),
        piped_instances=_tuple_of_strings(raw.get("piped_instances"), defaults.piped_instances),
        invidious_instances=_tuple_of_strings(
            raw.get("invidious_instances"), defaults.invidious_instances
        ),
        race_timeout=float(raw.get("race_timeout", defaults.race_timeout)),
        no_race=bool(raw.get("no_race", defaults.no_race)),
        cookies_from_browser=(
            str(raw["cookies_from_browser"]).strip()
            if raw.get("cookies_from_browser")
            else None
        ),
        cookies_file=(
            str(raw["cookies_file"]).strip() if raw.get("cookies_file") else None
        ),
    )


def _toml_str(value: str) -> str:
    escaped = value.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'


def _toml_list(values: tuple[str, ...]) -> str:
    return "[" + ", ".join(_toml_str(v) for v in values) + "]"


def save_config(config: UserConfig, path: Path | None = None) -> Path:
    """Persist ``UserConfig`` atomically as TOML."""
    target = config_file_path() if path is None else Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        f"output_dir = {_toml_str(str(config.output_dir))}",
        f"filename_template = {_toml_str(config.filename_template)}",
        f"default_quality = {_toml_str(config.default_quality)}",
        f"default_mp3_bitrate = {config.default_mp3_bitrate}",
        f"default_output_mode = {_toml_str(config.default_output_mode)}",
        f"ytdlp_clients = {_toml_list(config.ytdlp_clients)}",
        f"cobalt_instances = {_toml_list(config.cobalt_instances)}",
        f"piped_instances = {_toml_list(config.piped_instances)}",
        f"invidious_instances = {_toml_list(config.invidious_instances)}",
        f"race_timeout = {config.race_timeout}",
        f"no_race = {'true' if config.no_race else 'false'}",
    ]
    if config.cookies_from_browser:
        lines.append(f"cookies_from_browser = {_toml_str(config.cookies_from_browser)}")
    if config.cookies_file:
        lines.append(f"cookies_file = {_toml_str(config.cookies_file)}")
    lines.append("")
    tmp = Path(f"{target}.{os.getpid()}.{threading.get_ident()}.tmp")
    tmp.write_text("\n".join(lines), encoding="utf-8")
    os.replace(tmp, target)
    return target


def sanitize_filename(name: str, *, max_length: int = 120) -> str:
    """Strip filesystem-unsafe characters from a filename stem."""
    cleaned = _INVALID_FILENAME_RE.sub("_", name)
    cleaned = _WHITESPACE_RE.sub(" ", cleaned).strip(" .")
    if not cleaned:
        return "download"
    return cleaned[:max_length].rstrip(" .")


def render_filename_stem(template: str, info: VideoInfo) -> str:
    """Render and sanitize a filename stem from ``VideoInfo`` metadata."""
    mapping = {
        "id": info.video_id or "video",
        "title": info.title or "Untitled",
        "uploader": info.uploader or "Unknown",
        "year": str(info.upload_year) if info.upload_year else "",
    }
    try:
        rendered = template.format(**mapping)
    except (KeyError, ValueError):
        rendered = f"{mapping['title']} [{mapping['id']}]"
    return sanitize_filename(rendered)


def resolve_download_stem(output_dir: Path, template: str, info: VideoInfo) -> Path:
    """Return ``<output_dir>/<name>/<name>`` so each download lives in its own folder."""
    name = render_filename_stem(template, info)
    folder = Path(output_dir) / name
    folder.mkdir(parents=True, exist_ok=True)
    return folder / name
