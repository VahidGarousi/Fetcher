"""Tests for OS/XDG directory resolution."""

from pathlib import Path

from ytdl.paths import default_downloads_dir, ensure_dirs, resolve_paths


def test_default_posix_paths(tmp_path: Path) -> None:
    paths = resolve_paths(env={}, home=tmp_path)

    assert paths.config_dir == tmp_path / ".config" / "ytdl"
    assert paths.state_dir == tmp_path / ".local" / "state" / "ytdl"
    assert paths.log_dir == tmp_path / ".local" / "state" / "ytdl" / "logs"


def test_xdg_env_vars_are_honored(tmp_path: Path) -> None:
    env = {
        "XDG_CONFIG_HOME": str(tmp_path / "cfg"),
        "XDG_STATE_HOME": str(tmp_path / "st"),
    }
    paths = resolve_paths(env=env, home=tmp_path)

    assert paths.config_dir == tmp_path / "cfg" / "ytdl"
    assert paths.state_dir == tmp_path / "st" / "ytdl"
    assert paths.log_dir == tmp_path / "st" / "ytdl" / "logs"


def test_ytdl_overrides_take_precedence_over_xdg(tmp_path: Path) -> None:
    env = {
        "XDG_CONFIG_HOME": str(tmp_path / "xdg-cfg"),
        "XDG_STATE_HOME": str(tmp_path / "xdg-st"),
        "YTDL_CONFIG_DIR": str(tmp_path / "custom-cfg"),
        "YTDL_STATE_DIR": str(tmp_path / "custom-st"),
    }
    paths = resolve_paths(env=env, home=tmp_path)

    assert paths.config_dir == tmp_path / "custom-cfg"
    assert paths.state_dir == tmp_path / "custom-st"
    assert paths.log_dir == tmp_path / "custom-st" / "logs"


def test_blank_env_values_fall_back_to_defaults(tmp_path: Path) -> None:
    env = {
        "YTDL_CONFIG_DIR": "   ",
        "XDG_CONFIG_HOME": "",
        "YTDL_STATE_DIR": "",
        "XDG_STATE_HOME": "  ",
    }
    paths = resolve_paths(env=env, home=tmp_path)

    assert paths.config_dir == tmp_path / ".config" / "ytdl"
    assert paths.state_dir == tmp_path / ".local" / "state" / "ytdl"


def test_ensure_dirs_creates_and_is_idempotent(tmp_path: Path) -> None:
    paths = resolve_paths(
        env={
            "YTDL_CONFIG_DIR": str(tmp_path / "a" / "config"),
            "YTDL_STATE_DIR": str(tmp_path / "b" / "state"),
        },
        home=tmp_path,
    )

    assert not paths.config_dir.exists()
    assert not paths.state_dir.exists()
    assert not paths.log_dir.exists()

    first = ensure_dirs(paths)
    second = ensure_dirs(paths)

    assert first == second == paths
    assert paths.config_dir.is_dir()
    assert paths.state_dir.is_dir()
    assert paths.log_dir.is_dir()


def test_default_downloads_dir(tmp_path: Path) -> None:
    assert default_downloads_dir(env={}, home=tmp_path) == tmp_path / "Downloads"
    custom = tmp_path / "Videos"
    assert default_downloads_dir(env={"XDG_DOWNLOAD_DIR": str(custom)}, home=tmp_path) == custom
    assert default_downloads_dir(env={"XDG_DOWNLOAD_DIR": "  "}, home=tmp_path) == (
        tmp_path / "Downloads"
    )
