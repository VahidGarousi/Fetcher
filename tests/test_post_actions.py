"""Tests for safe post-queue actions, notifications, and folder commands."""

from pathlib import Path

from ytdl.post_actions import (
    build_notification_command,
    build_open_folder_command,
    build_power_command,
    execute_post_action,
)


def test_command_builders_by_platform() -> None:
    assert build_open_folder_command(Path("/tmp/x"), platform="linux") == ["xdg-open", "/tmp/x"]
    assert build_open_folder_command(Path("/tmp/x"), platform="darwin") == ["open", "/tmp/x"]
    assert build_power_command("shutdown", platform="linux") == ["systemctl", "poweroff"]
    assert build_power_command("suspend", platform="darwin") == ["pmset", "sleepnow"]
    assert build_notification_command("Done", "All good", platform="darwin") is not None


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
