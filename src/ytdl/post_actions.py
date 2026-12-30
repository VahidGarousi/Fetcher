"""Cross-platform notifications, folder opening, and safe post-queue power actions."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
import shutil
import subprocess
import sys
from typing import Literal

PostAction = Literal["none", "notify", "suspend", "hibernate", "shutdown"]
POWER_ACTIONS = {"suspend", "hibernate", "shutdown"}
CommandRunner = Callable[[list[str]], object]


def build_notification_command(title: str, body: str, *, platform: str | None = None) -> list[str] | None:
    """Build a platform-native desktop notification command when available."""
    plat = platform or sys.platform
    if plat == "darwin":
        safe_title = title.replace('"', '\\"')
        safe_body = body.replace('"', '\\"')
        return ["osascript", "-e", f'display notification "{safe_body}" with title "{safe_title}"']
    if shutil.which("notify-send"):
        return ["notify-send", title, body]
    return None


def build_open_folder_command(path: Path, *, platform: str | None = None) -> list[str]:
    """Build the command that opens ``path`` in the OS file manager."""
    plat = platform or sys.platform
    opener = "open" if plat == "darwin" else "xdg-open"
    return [opener, str(path)]


def build_power_command(action: PostAction, *, platform: str | None = None) -> list[str] | None:
    """Build an OS suspend/hibernate/shutdown command for ``action``."""
    if action not in POWER_ACTIONS:
        return None
    plat = platform or sys.platform
    if plat == "darwin":
        if action == "shutdown":
            return ["osascript", "-e", 'tell app "System Events" to shut down']
        if action == "suspend":
            return ["pmset", "sleepnow"]
        return None
    if action == "shutdown":
        return ["systemctl", "poweroff"]
    if action == "suspend":
        return ["systemctl", "suspend"]
    if action == "hibernate":
        return ["systemctl", "hibernate"]
    return None


def execute_post_action(
    action: PostAction,
    *,
    has_failures: bool = False,
    only_if_all_succeeded: bool = True,
    title: str = "Downloads complete",
    body: str = "All queued downloads have finished.",
    cancel_check: Callable[[], bool] | None = None,
    runner: CommandRunner | None = None,
    platform: str | None = None,
) -> bool:
    """Run a post-queue action safely. Returns True if an action command ran."""
    if action == "none":
        return False

    run = runner or (lambda cmd: subprocess.run(cmd, check=False, capture_output=True))
    if action == "notify":
        cmd = build_notification_command(title, body, platform=platform)
        if cmd is None:
            return False
        run(cmd)
        return True

    if action in POWER_ACTIONS:
        if only_if_all_succeeded and has_failures:
            return False
        if cancel_check is not None and cancel_check():
            return False
        cmd = build_power_command(action, platform=platform)
        if cmd is None:
            return False
        run(cmd)
        return True

    raise ValueError(f"Unsupported post action: {action!r}")
