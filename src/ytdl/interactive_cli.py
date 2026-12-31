"""Omarchy-style interactive CLI menu powered by ``gum`` (with numbered fallback).

Matches Omarchy's keyboard-driven UX: clean header, arrow-key ``gum choose``,
multi-select ``gum choose --no-limit`` for playlists, ``gum input`` for URLs,
and ``gum confirm`` before any privileged codec install. Falls back gracefully
to plain numbered terminal prompts when ``gum`` is not installed.
"""

from __future__ import annotations

from collections.abc import Sequence
import shutil
import subprocess
import sys

from rich.console import Console
from rich.table import Table

from ytdl.config import load_config, save_config
from ytdl.playlist import expand_playlist_details
from ytdl.updater import (
    APP_VERSION,
    detect_browser_profiles,
    detect_media_environment,
    install_media_component,
    normalize_browser_cookie_spec,
    run_updates,
)

console = Console()


def has_gum() -> bool:
    return shutil.which("gum") is not None and sys.stdin.isatty() and sys.stdout.isatty()


def _gum_run(cmd: list[str], *, input_text: str | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        cmd,
        input=input_text,
        capture_output=True,
        text=True,
        check=False,
    )


def choose_one(header: str, options: Sequence[str], *, use_gum: bool | None = None) -> str | None:
    """Present a single-select menu and return the chosen option, or ``None`` if cancelled."""
    if not options:
        return None
    if (has_gum() if use_gum is None else use_gum):
        proc = _gum_run(
            ["gum", "choose", "--header", header, *options],
        )
        if proc.returncode != 0:
            return None
        choice = (proc.stdout or "").strip()
        return choice if choice in options else None

    console.print(f"\n[bold]{header}[/bold]")
    for idx, opt in enumerate(options, 1):
        console.print(f"  [cyan]{idx}[/cyan]) {opt}")
    console.print("  [dim]0) Cancel[/dim]")
    try:
        raw = input("> ").strip()
    except (EOFError, KeyboardInterrupt):
        return None
    if not raw or raw == "0":
        return None
    if raw.isdigit():
        pos = int(raw)
        if 1 <= pos <= len(options):
            return options[pos - 1]
    return raw if raw in options else None


def choose_many(header: str, options: Sequence[str], *, use_gum: bool | None = None) -> list[str]:
    """Present a multi-select menu (Space to toggle, Enter to confirm)."""
    if not options:
        return []
    if (has_gum() if use_gum is None else use_gum):
        proc = _gum_run(
            ["gum", "choose", "--no-limit", "--header", header, *options],
        )
        if proc.returncode != 0:
            return []
        picked = [line.strip() for line in (proc.stdout or "").splitlines() if line.strip()]
        return [p for p in picked if p in options]

    console.print(f"\n[bold]{header}[/bold] (comma-separated numbers, or 'all')")
    for idx, opt in enumerate(options, 1):
        console.print(f"  [cyan]{idx}[/cyan]) {opt}")
    try:
        raw = input("> ").strip().lower()
    except (EOFError, KeyboardInterrupt):
        return []
    if not raw:
        return []
    if raw == "all":
        return list(options)
    selected: list[str] = []
    for part in raw.split(","):
        tok = part.strip()
        if tok.isdigit():
            pos = int(tok)
            if 1 <= pos <= len(options):
                item = options[pos - 1]
                if item not in selected:
                    selected.append(item)
    return selected


def prompt_text(prompt: str, *, placeholder: str = "", use_gum: bool | None = None) -> str | None:
    """Prompt for a single line of text."""
    if (has_gum() if use_gum is None else use_gum):
        cmd = ["gum", "input", "--prompt", f"{prompt} "]
        if placeholder:
            cmd.extend(["--placeholder", placeholder])
        proc = _gum_run(cmd)
        if proc.returncode != 0:
            return None
        return (proc.stdout or "").strip() or None
    try:
        value = input(f"{prompt} ").strip()
        return value or None
    except (EOFError, KeyboardInterrupt):
        return None


def confirm(prompt: str, *, use_gum: bool | None = None) -> bool:
    """Ask an explicit yes/no confirmation."""
    if (has_gum() if use_gum is None else use_gum):
        proc = _gum_run(["gum", "confirm", prompt])
        return proc.returncode == 0
    try:
        ans = input(f"{prompt} [y/N] ").strip().lower()
        return ans in {"y", "yes"}
    except (EOFError, KeyboardInterrupt):
        return False


def render_codecs_table(env: dict[str, object]) -> None:
    table = Table(title="Playback & Codecs")
    table.add_column("Component", style="bold")
    table.add_column("Status")
    table.add_column("Package")
    table.add_column("Install command")
    for comp in env.get("components") or []:  # type: ignore[union-attr]
        if not isinstance(comp, dict):
            continue
        status = "[green]installed[/green]" if comp.get("installed") else "[yellow]missing[/yellow]"
        table.add_row(
            str(comp.get("label") or comp.get("id")),
            status,
            str(comp.get("package_name") or "-"),
            str(comp.get("install_command") or "-") if not comp.get("installed") else "-",
        )
    console.print(table)
    default_player = env.get("default_player")
    if default_player:
        console.print(f"Default video player: [cyan]{default_player}[/cyan]")


def _format_duration(seconds: object) -> str:
    if not isinstance(seconds, int) or seconds <= 0:
        return ""
    h = seconds // 3600
    m = (seconds % 3600) // 60
    s = seconds % 60
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def build_download_args(
    url: str,
    *,
    mode: str,
    profile: str,
    quality: str,
    subs: str,
    chapters: bool,
) -> list[str]:
    """Translate menu choices into ``fetchly download`` arguments."""
    args = ["download", url, "--profile", profile]
    if mode.startswith("Audio only"):
        args.append("--mp3")
    elif mode.startswith("Copy audio"):
        args.append("--audio-copy")
    else:
        if mode.startswith("Both"):
            args.append("--separate")
        q_tok = quality.split()[0]
        if q_tok in {"1080p", "720p", "480p", "best"}:
            args.extend(["--quality", q_tok])
    if subs == "EN":
        args.extend(["--subs", "--sub-lang", "en"])
    elif subs == "FA":
        args.extend(["--subs", "--sub-lang", "fa"])
    elif subs.startswith("EN + FA"):
        args.extend(["--subs", "--sub-lang", "fa,en", "--dual-subs"])
    if chapters:
        args.append("--embed-chapters")
    return args


def interactive_download_video(url: str | None = None) -> list[str] | None:
    target = url or prompt_text("YouTube URL:", placeholder="https://www.youtube.com/watch?v=...")
    if not target:
        return None
    mode = choose_one(
        "What do you want to save?",
        [
            "Video + Audio (MP4/MKV)",
            "Audio only (MP3)",
            "Copy audio (lossless original)",
            "Both (merged + separate files)",
        ],
    )
    if not mode:
        return None
    profile = "compatibility"
    quality = "1080p"
    if not mode.startswith("Audio") and not mode.startswith("Copy"):
        pri = choose_one(
            "Priority?",
            [
                "Compatible (MP4 / H.264 — plays everywhere)",
                "Max quality (AV1 / VP9 — best with mpv/VLC)",
            ],
        )
        if not pri:
            return None
        profile = "compatibility" if pri.startswith("Compatible") else "quality"
        q_choice = choose_one(
            "Quality?",
            [
                "1080p (Full HD — recommended)",
                "720p (HD — smaller & faster)",
                "480p (Compact)",
                "best (Highest available)",
            ],
        )
        if not q_choice:
            return None
        quality = q_choice
    subs = choose_one(
        "Subtitles?",
        ["None", "EN", "FA", "EN + FA (dual SRT)"],
    )
    if not subs:
        return None
    chapters = confirm("Embed video chapters?")
    return build_download_args(
        target,
        mode=mode,
        profile=profile,
        quality=quality,
        subs=subs,
        chapters=chapters,
    )


def interactive_playlist_download(url: str | None = None) -> list[str] | None:
    target = url or prompt_text("Playlist URL:", placeholder="https://www.youtube.com/playlist?list=...")
    if not target:
        return None
    cfg = load_config()
    console.print("[dim]Loading playlist items…[/dim]")
    details = expand_playlist_details(
        target,
        cookies_from_browser=cfg.cookies_from_browser,
        cookies_file=cfg.cookies_file,
    )
    items = details.get("items") or []
    if not isinstance(items, list) or not items:
        console.print("[yellow]No playable videos found in that playlist.[/yellow]")
        return None
    title = str(details.get("title") or "Playlist")
    label_to_url: dict[str, str] = {}
    labels: list[str] = []
    for idx, item in enumerate(items, 1):
        if not isinstance(item, dict):
            continue
        dur = _format_duration(item.get("duration_seconds"))
        suffix = f" ({dur})" if dur else ""
        label = f"{idx:02d}. {item.get('title')}{suffix}"
        labels.append(label)
        label_to_url[label] = str(item.get("url"))

    picked = choose_many(f"{title} — Space to toggle, Enter to confirm", labels)
    if not picked:
        return None
    preset = choose_one(
        "Format for selected videos?",
        ["1080p MP4 (H.264)", "720p MP4 (H.264)", "Audio only (MP3)"],
    )
    if not preset:
        return None
    subs = choose_one("Subtitles?", ["None", "EN", "FA", "EN + FA (dual SRT)"])
    if not subs:
        return None
    args = ["download", *[label_to_url[lbl] for lbl in picked], "--profile", "compatibility"]
    if preset.startswith("Audio"):
        args.append("--mp3")
    else:
        args.extend(["--quality", preset.split()[0]])
    if subs == "EN":
        args.extend(["--subs", "--sub-lang", "en"])
    elif subs == "FA":
        args.extend(["--subs", "--sub-lang", "fa"])
    elif subs.startswith("EN + FA"):
        args.extend(["--subs", "--sub-lang", "fa,en", "--dual-subs"])
    return args


def interactive_updates() -> None:
    action = choose_one(
        f"Fetchly v{APP_VERSION} — Updates & Engine",
        [
            "Check only (GitHub Releases)",
            "Check and update yt-dlp from GitHub (SHA-256 verified)",
            "Check and update (include pre-releases)",
            "Check playback & codecs (ffmpeg / dav1d / mpv)",
        ],
    )
    if not action:
        return
    if action.startswith("Check playback"):
        env = detect_media_environment()
        render_codecs_table(env)
        missing = [
            c for c in (env.get("components") or [])  # type: ignore[union-attr]
            if isinstance(c, dict) and c.get("can_install")
        ]
        if missing:
            pick = choose_one(
                "Install a missing component?",
                [f"{c['id']} — {c['label']} ({c['install_command']})" for c in missing],
            )
            if pick:
                comp_id = pick.split(" — ", 1)[0]
                if confirm(f"Confirm system install for '{comp_id}'?"):
                    receipt = install_media_component(comp_id, confirmed=True)
                    console.print(f"[{ 'green' if receipt['status']=='verified' else 'red' }]{receipt['message']}[/]")
        return

    install = "update" in action.lower()
    prerelease = "pre-release" in action.lower()
    cfg = load_config()
    status = run_updates(
        app_prerelease=prerelease,
        engine_prerelease=prerelease,
        install=install,
        cookies_from_browser=cfg.cookies_from_browser,
    )
    console.print(f"[bold]Fetchly:[/bold] {status.get('app_status_text')}")
    console.print(f"[bold]yt-dlp:[/bold]  {status.get('engine_status_text')}")
    console.print(f"[bold]Packs:[/bold]   {status.get('packs_status_text')}")


def interactive_cookies() -> None:
    cfg = load_config()
    current = cfg.cookies_from_browser or "none"
    profiles = detect_browser_profiles()
    label_to_spec: dict[str, str] = {"None (disable cookies)": ""}
    options = ["None (disable cookies)"]
    for prof in profiles:
        lbl = prof["label"]
        if lbl in label_to_spec:
            lbl = f"{lbl} ({prof['spec']})"
        label_to_spec[lbl] = prof["spec"]
        options.append(lbl)
    if len(options) == 1:
        for fallback in ("chrome", "firefox", "chromium", "brave", "edge"):
            spec = normalize_browser_cookie_spec(fallback)
            lbl = f"{fallback.title()} ({spec})"
            label_to_spec[lbl] = spec
            options.append(lbl)

    pick = choose_one(f"Browser cookies (current: {current})", options)
    if not pick:
        return
    chosen_spec = label_to_spec[pick]
    updated = cfg.with_overrides(cookies_from_browser=chosen_spec)
    save_config(updated)
    console.print(f"[green]Saved cookies_from_browser = {updated.cookies_from_browser or 'none'}[/green]")

    if chosen_spec and "+gnomekeyring" in chosen_spec:
        env = detect_media_environment()
        helper = next(
            (c for c in (env.get("components") or []) if isinstance(c, dict) and c.get("id") == "secretstorage"),
            None,
        )
        if helper and helper.get("can_install"):
            console.print(f"[yellow]Helper needed:[/yellow] {helper['reason']}")
            if confirm(f"Install {helper['package_name']} now? ({helper['install_command']})"):
                receipt = install_media_component("secretstorage", confirmed=True)
                color = "green" if receipt["status"] == "verified" else "red"
                console.print(f"[{color}]{receipt['message']}[/{color}]")


def run_interactive_menu(dispatch_args) -> None:
    """Main Omarchy-style interactive loop for ``fetchly menu``."""
    while True:
        choice = choose_one(
            f"Fetchly v{APP_VERSION}",
            [
                "Download video",
                "Download playlist",
                "Updates & engine",
                "Browser cookies",
                "History & resume",
                "Doctor (diagnostics)",
                "Open Web UI",
                "Quit",
            ],
        )
        if not choice or choice == "Quit":
            return
        if choice == "Download video":
            args = interactive_download_video()
            if args:
                dispatch_args(args)
        elif choice == "Download playlist":
            args = interactive_playlist_download()
            if args:
                dispatch_args(args)
        elif choice == "Updates & engine":
            interactive_updates()
        elif choice == "Browser cookies":
            interactive_cookies()
        elif choice == "History & resume":
            dispatch_args(["history"])
        elif choice == "Doctor (diagnostics)":
            dispatch_args(["doctor"])
        elif choice == "Open Web UI":
            dispatch_args(["web"])
            return
