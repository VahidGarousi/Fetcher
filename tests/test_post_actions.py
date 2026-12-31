"""Tests for safe post-queue actions, notifications, and folder commands."""

from pathlib import Path

from ytdl.post_actions import (
    build_notification_command,
    build_open_folder_command,
    build_power_command,
    execute_post_action,
)


def test_command_builders_by_platform(monkeypatch, tmp_path: Path) -> None:
    assert build_open_folder_command(Path("/tmp/x"), platform="linux") == ["xdg-open", "/tmp/x"]
    assert build_open_folder_command(Path("/tmp/x"), platform="darwin") == ["open", "/tmp/x"]
    assert build_power_command("shutdown", platform="linux") == ["systemctl", "poweroff"]
    assert build_power_command("suspend", platform="darwin") == ["pmset", "sleepnow"]
    assert build_notification_command("Done", "All good", platform="darwin") is not None

    img = tmp_path / "shot.jpg"
    img.write_bytes(b"img")
    monkeypatch.setattr(
        "ytdl.post_actions.shutil.which",
        lambda name: f"/usr/share/omarchy/bin/{name}" if name == "omarchy-notification-send" else None,
    )
    omarchy_cmd = build_notification_command(
        "Fetchly",
        "Completed: Demo",
        platform="linux",
        urgency="normal",
        open_path=img,
        image_path=img,
    )
    assert omarchy_cmd is not None
    assert omarchy_cmd[:5] == ["omarchy-notification-send", "--app-name", "Fetchly", "-u", "normal"]
    assert "--image" in omarchy_cmd and str(img) in omarchy_cmd
    assert omarchy_cmd[-3:] == ["--exec", "xdg-open", str(img)]

    monkeypatch.setattr(
        "ytdl.post_actions.shutil.which",
        lambda name: f"/usr/bin/{name}" if name == "notify-send" else None,
    )
    fallback_cmd = build_notification_command("Fetchly", "Completed: Demo", platform="linux", urgency="critical")
    assert fallback_cmd == ["notify-send", "-a", "Fetchly", "-u", "critical", "Fetchly", "Completed: Demo"]


def test_power_action_skipped_on_failure_and_cancellation() -> None:
    ran: list[list[str]] = []

    assert (
        execute_post_action(
            "shutdown",
            has_failures=True,
            only_if_all_succeeded=True,
            runner=ran.append,
            platform="linux",
        )
        is False
    )
    assert (
        execute_post_action(
            "shutdown",
            has_failures=False,
            cancel_check=lambda: True,
            runner=ran.append,
            platform="linux",
        )
        is False
    )
    assert (
        execute_post_action(
            "shutdown",
            has_failures=False,
            cancel_check=lambda: False,
            runner=ran.append,
            platform="linux",
        )
        is True
    )
    assert ran == [["systemctl", "poweroff"]]
