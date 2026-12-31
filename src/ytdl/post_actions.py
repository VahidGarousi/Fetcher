"""Cross-platform notifications, folder opening, and safe post-queue power actions."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
import shutil
import subprocess
import sys
from typing import Literal

PostAction = Literal["none", "notify", "suspend", "hibernate", "shutdown"]
NotificationUrgency = Literal["low", "normal", "critical"]
POWER_ACTIONS = {"suspend", "hibernate", "shutdown"}
CommandRunner = Callable[[list[str]], object]

DEFAULT_FETCHLY_GLYPH = "\U000f01da"  # Material Design download glyph (󰇚)


def build_notification_command(
    title: str,
    body: str,
    *,
    platform: str | None = None,
    urgency: NotificationUrgency = "normal",
    glyph: str | None = DEFAULT_FETCHLY_GLYPH,
    app_name: str = "Fetchly",
    open_path: Path | None = None,
    image_path: Path | None = None,
    icon_path: Path | None = None,
) -> list[str] | None:
    """Build a platform-native desktop notification command when available.

    On Omarchy Linux, prefers ``omarchy-notification-send`` so notifications
    pick up the Fetchly glyph, app name, urgency, optional thumbnail preview,
    and click-to-open action (via discrete ``--exec`` argv). Falls back to
    ``notify-send`` on other Linux desktops and ``osascript`` on macOS.
    """
    plat = platform or sys.platform
    if plat == "darwin":
        safe_title = title.replace('"', '\\"')
        safe_body = body.replace('"', '\\"')
        return ["osascript", "-e", f'display notification "{safe_body}" with title "{safe_title}"']

    if shutil.which("omarchy-notification-send"):
        cmd = [
            "omarchy-notification-send",
            "--app-name",
            app_name,
            "-u",
            urgency,
        ]
        if glyph:
            cmd.extend(["-g", glyph])
        if icon_path is not None and icon_path.is_file():
            cmd.extend(["-i", str(icon_path)])
        if image_path is not None and image_path.is_file():
            cmd.extend(["--image", str(image_path)])
        cmd.extend([title, body])
        if open_path is not None:
            cmd.extend(["--exec", "xdg-open", str(open_path)])
        return cmd

    if shutil.which("notify-send"):
        cmd = ["notify-send", "-a", app_name, "-u", urgency]
        if icon_path is not None and icon_path.is_file():
            cmd.extend(["-i", str(icon_path)])
        cmd.extend([title, body])
        return cmd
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
    urgency: NotificationUrgency = "normal",
    open_path: Path | None = None,
    image_path: Path | None = None,
    icon_path: Path | None = None,
    cancel_check: Callable[[], bool] | None = None,
    runner: CommandRunner | None = None,
    platform: str | None = None,
) -> bool:
    """Run a post-queue action safely. Returns True if an action command ran."""
    if action == "none":
        return False

    run = runner or (lambda cmd: subprocess.run(cmd, check=False, capture_output=True))
    if action == "notify":
        cmd = build_notification_command(
            title,
            body,
            platform=platform,
            urgency=urgency,
            open_path=open_path,
            image_path=image_path,
            icon_path=icon_path,
        )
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
