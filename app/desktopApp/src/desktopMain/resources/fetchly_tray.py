#!/usr/bin/env python3
"""Native Linux StatusNotifierItem tray helper for Fetchly Desktop.

Uses AyatanaAppIndicator3 (GTK 3) when available so Fetchly appears in Wayland
compositors such as Omarchy/Hyprland (quickshell StatusNotifierWatcher), KDE,
Waybar, and GNOME — where Java AWT's legacy XEmbed SystemTray is unavailable.

Protocol:
  stdin  (from Fetchly JVM):
    status <active> <done>
    quit
  stdout (to Fetchly JVM):
    open
    downloads
    quit
Exits automatically when stdin reaches EOF so it never orphans.
"""

from __future__ import annotations

import os
import sys
import threading

import gi

gi.require_version("Gtk", "3.0")
try:
    gi.require_version("AyatanaAppIndicator3", "0.1")
    from gi.repository import AyatanaAppIndicator3 as AppIndicator
except ValueError:
    gi.require_version("AppIndicator3", "0.1")
    from gi.repository import AppIndicator3 as AppIndicator

from gi.repository import GLib, Gtk


def _send(cmd: str) -> None:
    try:
        sys.stdout.write(cmd + "\n")
        sys.stdout.flush()
    except BrokenPipeError:
        GLib.idle_add(Gtk.main_quit)


def main() -> int:
    icon_path = sys.argv[1] if len(sys.argv) > 1 and os.path.isfile(sys.argv[1]) else ""
    open_label = sys.argv[2] if len(sys.argv) > 2 else "Open Fetchly"
    downloads_label = sys.argv[3] if len(sys.argv) > 3 else "Open Downloads"
    quit_label = sys.argv[4] if len(sys.argv) > 4 else "Quit Fetchly"

    indicator = AppIndicator.Indicator.new(
        "fetchly-desktop",
        icon_path or "folder-download",
        AppIndicator.IndicatorCategory.APPLICATION_STATUS,
    )
    if icon_path:
        indicator.set_icon_full(icon_path, "Fetchly")
    indicator.set_status(AppIndicator.IndicatorStatus.ACTIVE)
    indicator.set_title("Fetchly")

    menu = Gtk.Menu()

    item_open = Gtk.MenuItem(label=open_label)
    item_open.connect("activate", lambda _w: _send("open"))
    menu.append(item_open)

    item_queue = Gtk.MenuItem(label="Queue: 0 downloading · 0 done")
    item_queue.connect("activate", lambda _w: _send("open"))
    menu.append(item_queue)

    item_downloads = Gtk.MenuItem(label=downloads_label)
    item_downloads.connect("activate", lambda _w: _send("downloads"))
    menu.append(item_downloads)

    menu.append(Gtk.SeparatorMenuItem())

    item_quit = Gtk.MenuItem(label=quit_label)
    item_quit.connect("activate", lambda _w: _send("quit"))
    menu.append(item_quit)

    menu.show_all()
    indicator.set_menu(menu)

    def _apply_status(active: int, done: int) -> bool:
        item_queue.set_label(f"Queue: {active} downloading · {done} done")
        title = f"Fetchly — {active} downloading" if active > 0 else "Fetchly"
        indicator.set_title(title)
        return False

    def _stdin_loop() -> None:
        try:
            for raw in sys.stdin:
                line = raw.strip()
                if not line:
                    continue
                if line == "quit":
                    break
                if line.startswith("status "):
                    parts = line.split()
                    if len(parts) >= 3:
                        try:
                            active = max(0, int(parts[1]))
                            done = max(0, int(parts[2]))
                            GLib.idle_add(_apply_status, active, done)
                        except ValueError:
                            pass
        finally:
            GLib.idle_add(Gtk.main_quit)

    t = threading.Thread(target=_stdin_loop, daemon=True)
    t.start()

    Gtk.main()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
