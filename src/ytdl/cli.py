"""Command-line interface entrypoint for ytdl."""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path
import shlex
import subprocess
import sys
from typing import Annotated

from rich.console import Console
from rich.table import Table
import typer

from ytdl import __version__
from ytdl.auth import (
    COOKIES_GUIDE_URL,
    YOUTUBE_LOGIN_URL,
    detect_installed_browsers,
    open_url,
    validate_cookies_file,
)
from ytdl.backends import (
    BackendProvider,
    CobaltBackend,
    InvidiousBackend,
    PipedBackend,
    YtDlpBackend,
    build_backends,
)
from ytdl.config import (
    UserConfig,
    config_file_path,
    load_config,
    resolve_download_stem,
    save_config,
)
from ytdl.doctor import ToolCheckResult, has_required_failures, run_doctor
from ytdl.downloader import list_incomplete_states, resume_from_state
from ytdl.errors import AuthRequiredError
from ytdl.history import HistoryStore, pick_incomplete_state, render_history_table
from ytdl.logging_config import LOGGER_NAME, configure_logging
from ytdl.media import MediaMetadata, SubtitleInput, process_outputs
from ytdl.paths import resolve_paths
from ytdl.models import RankingProfile, ResolvedStream
from ytdl.subtitles import (
    SubtitleDownloadError,
    SubtitleFormat,
    download_subtitle_track,
    export_subtitles,
    merge_dual_language_srt,
    select_subtitle_tracks,
)
from ytdl.picker import (
    OutputMode,
    SelectionCancelled,
    pick_format,
    select_by_preset,
)
from ytdl.playlist import BatchItemResult, expand_urls, run_batch
from ytdl.progress import DownloadReporter
from ytdl.racer import download_with_fallback, race_backends, render_race_table

app = typer.Typer(
    name="ytdl",
    help="Resumable terminal CLI & TUI for YouTube video and MP3 downloads.",
    invoke_without_command=True,
)
config_app = typer.Typer(help="Inspect or edit persistent ytdl configuration.")
app.add_typer(config_app, name="config")


def _launch_tui(initial_url: str = "") -> None:
    from ytdl.tui import YtdlApp

    YtdlApp(initial_url=initial_url).run()


def _launch_web(
    initial_url: str = "",
    *,
    port: int = 0,
    browser: str | None = None,
    auto_open: bool = True,
) -> None:
    from ytdl.web_server import serve_web_ui

    serve_web_ui(
        initial_url=initial_url,
        port=port,
        preferred_browser=browser,
        auto_open=auto_open,
    )


def _version_callback(value: bool) -> None:
    if value:
        typer.echo(f"ytdl {__version__}")
        raise typer.Exit(code=0)


@app.callback()
def main(
    ctx: typer.Context,
    version: Annotated[
        bool | None,
        typer.Option(
            "--version",
            help="Show the ytdl version and exit.",
            callback=_version_callback,
            is_eager=True,
        ),
    ] = None,
    quiet: Annotated[
        bool,
        typer.Option("--quiet", "-q", help="Suppress informational and debug logs."),
    ] = False,
    verbose: Annotated[
        bool,
        typer.Option("--verbose", "-v", help="Enable debug diagnostics on stderr."),
    ] = False,
) -> None:
    """Global options applied before any subcommand runs."""
    del version  # handled eagerly by _version_callback
    try:
        configure_logging(quiet=quiet, verbose=verbose)
    except ValueError as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(code=2) from exc

    logging.getLogger(LOGGER_NAME).debug("Initialized CLI (version %s)", __version__)
    if ctx.invoked_subcommand is None:
        if sys.stdin.isatty() and sys.stdout.isatty():
            if Path(sys.argv[0]).name == "fetchly":
                _run_menu()
            else:
                _launch_web()
        else:
            typer.echo(ctx.get_help())


def _run_menu() -> None:
    from ytdl.interactive_cli import run_interactive_menu

    def _dispatch(args: list[str]) -> None:
        try:
            app(args=args, standalone_mode=False)
        except typer.Exit as exc:
            if exc.exit_code not in (0, None):
                Console().print(f"[yellow]Exited with status {exc.exit_code}[/yellow]")

    run_interactive_menu(_dispatch)


def _render_doctor_table(results: list[ToolCheckResult]) -> None:
    console = Console()
    table = Table(title="Environment Diagnostics")
    table.add_column("Tool", style="bold")
    table.add_column("Type")
    table.add_column("Status")
    table.add_column("Path")
    table.add_column("Version")

    hints: list[tuple[str, bool, str]] = []
    for result in results:
        kind = "required" if result.required else "optional"
        if result.status == "ok":
            status_cell = "[green]ok[/green]"
        elif result.required:
            status_cell = f"[red]{result.status}[/red]"
        else:
            status_cell = f"[yellow]optional/{result.status}[/yellow]"

        table.add_row(
            result.name,
            kind,
            status_cell,
            result.path or "-",
            result.version or "-",
        )
        if result.hint:
            hints.append((result.name, result.required, result.hint))

    console.print(table)
    if hints:
        console.print("\nHints:")
        for name, required, hint in hints:
            tag = "required" if required else "optional"
            console.print(f"  - {name} ({tag}): {hint}")


@app.command()
def doctor(
    json_output: Annotated[
        bool,
        typer.Option("--json", help="Emit dependency checks as JSON to stdout."),
    ] = False,
) -> None:
    """Inspect required and optional system tools needed by ytdl."""
    logger = logging.getLogger(LOGGER_NAME)
    logger.debug("Running environment doctor checks")
    results = run_doctor()

    if json_output:
        typer.echo(json.dumps([result.to_dict() for result in results], indent=2))
    else:
        _render_doctor_table(results)

    if has_required_failures(results):
        raise typer.Exit(code=1)


def _select_backends(config: UserConfig, backend_spec: str | None) -> list[BackendProvider]:
    if not backend_spec:
        return build_backends(config.to_registry_config())
    spec = backend_spec.strip()
    if spec.startswith("yt-dlp:"):
        return [
            YtDlpBackend(
                player_client=spec.split(":", 1)[1],
                cookies_from_browser=config.cookies_from_browser,
                cookies_file=config.cookies_file,
            )
        ]
    if spec == "yt-dlp":
        return [
            YtDlpBackend(
                cookies_from_browser=config.cookies_from_browser,
                cookies_file=config.cookies_file,
            )
        ]
    if spec.startswith("cobalt:"):
        return [CobaltBackend(spec.split(":", 1)[1], timeout=config.race_timeout)]
    if spec.startswith("piped:"):
        return [PipedBackend(spec.split(":", 1)[1], timeout=config.race_timeout)]
    if spec.startswith("invidious:"):
        return [InvidiousBackend(spec.split(":", 1)[1], timeout=config.race_timeout)]
    raise typer.BadParameter(f"Unknown backend spec: {backend_spec}")


def _history_store() -> HistoryStore:
    return HistoryStore(resolve_paths().state_dir / "history.json")


def _download_single_url(
    url: str,
    *,
    backends: list[BackendProvider],
    config: UserConfig,
    interactive: bool,
    show_race: bool,
    quality_override: str | None,
    mp3_mode: bool,
    audio_copy_mode: bool = False,
    ranking_profile: RankingProfile = "quality",
    bitrate_override: int | None,
    output_mode_override: OutputMode | None,
    subs: bool = False,
    sub_langs: list[str] | None = None,
    sub_format: SubtitleFormat = "srt",
    dual_subs: bool = False,
    embed_subs: bool = False,
    embed_chapters: bool = False,
    sub_bom: bool = False,
    console: Console,
) -> BatchItemResult:
    race_report = None
    active_backend = backends[0]
    if not config.no_race and len(backends) > 1:
        race_report = race_backends(
            backends,
            url,
            timeout=config.race_timeout,
            measure_throughput=False,
        )
        if show_race:
            render_race_table(race_report, console=console)
        if race_report.winner is not None:
            for b in backends:
                if b.name == race_report.winner.backend_name:
                    active_backend = b
                    break

    info = active_backend.resolve(url)
    if interactive and quality_override is None and not mp3_mode and not audio_copy_mode:
        selection = pick_format(info, console=console)
    else:
        if audio_copy_mode:
            preset = "audio-copy"
        elif mp3_mode:
            preset = "mp3"
        else:
            preset = quality_override or config.default_quality
        mode: OutputMode | None = output_mode_override
        if audio_copy_mode:
            mode = "audio_copy"
        elif mp3_mode:
            mode = "audio_only"
        elif mode is None:
            mode = config.default_output_mode
        selection = select_by_preset(
            info,
            preset,
            output_mode=mode,
            mp3_bitrate_kbps=bitrate_override or config.default_mp3_bitrate,
            profile=ranking_profile,
        )

    stem = resolve_download_stem(config.output_dir, config.filename_template, info)
    metadata = MediaMetadata(title=info.title, artist=info.uploader, year=info.upload_year)

    video_path: Path | None = None
    audio_path: Path | None = None
    progressive_path: Path | None = None
    total_bytes = 0
    winning_backend = active_backend.name

    with DownloadReporter(console=console) as reporter:
        if selection.video is not None:
            video_path = Path(f"{stem}.video.{selection.video.ext}")
            ref = selection.video.to_stream_ref(info.url)
            reporter.add_stream(
                "video",
                f"Video {selection.video.resolution_label}",
                backend_name=active_backend.name,
                total_bytes=selection.video.filesize,
            )
            res, winning_backend = download_with_fallback(
                backends,
                info.url,
                video_path,
                ref,
                prefetched_stream=ResolvedStream(
                    url=selection.video.url,
                    backend_name=selection.video.backend_name,
                    format_id=selection.video.format_id,
                    ext=selection.video.ext,
                    filesize=selection.video.filesize,
                    headers=dict(selection.video.http_headers),
                ),
                on_fallback=lambda f, n, e: reporter.notice_fallback(f, n, str(e)),
                progress_cb=lambda c, t: reporter.update("video", c, t),
                measure_throughput=not config.no_race,
                timeout=config.race_timeout,
            )
            total_bytes += res.bytes_downloaded

        if selection.audio is not None:
            audio_path = Path(f"{stem}.audio.{selection.audio.ext}")
            ref = selection.audio.to_stream_ref(info.url)
            reporter.add_stream(
                "audio",
                f"Audio {int(round(selection.audio.abr_kbps or 0))}k",
                backend_name=winning_backend,
                total_bytes=selection.audio.filesize,
            )
            res, winning_backend = download_with_fallback(
                backends,
                info.url,
                audio_path,
                ref,
                prefetched_stream=ResolvedStream(
                    url=selection.audio.url,
                    backend_name=selection.audio.backend_name,
                    format_id=selection.audio.format_id,
                    ext=selection.audio.ext,
                    filesize=selection.audio.filesize,
                    headers=dict(selection.audio.http_headers),
                ),
                on_fallback=lambda f, n, e: reporter.notice_fallback(f, n, str(e)),
                progress_cb=lambda c, t: reporter.update("audio", c, t),
                measure_throughput=not config.no_race,
                timeout=config.race_timeout,
            )
            total_bytes += res.bytes_downloaded

        if selection.progressive is not None:
            progressive_path = Path(f"{stem}.{selection.progressive.ext}")
            ref = selection.progressive.to_stream_ref(info.url)
            reporter.add_stream(
                "media",
                f"Media {selection.progressive.resolution_label}",
                backend_name=winning_backend,
                total_bytes=selection.progressive.filesize,
            )
            res, winning_backend = download_with_fallback(
                backends,
                info.url,
                progressive_path,
                ref,
                prefetched_stream=ResolvedStream(
                    url=selection.progressive.url,
                    backend_name=selection.progressive.backend_name,
                    format_id=selection.progressive.format_id,
                    ext=selection.progressive.ext,
                    filesize=selection.progressive.filesize,
                    headers=dict(selection.progressive.http_headers),
                ),
                on_fallback=lambda f, n, e: reporter.notice_fallback(f, n, str(e)),
                progress_cb=lambda c, t: reporter.update("media", c, t),
                measure_throughput=not config.no_race,
                timeout=config.race_timeout,
            )
            total_bytes += res.bytes_downloaded

        subtitle_paths: list[Path] = []
        embedded_subs: list[SubtitleInput] = []
        if subs or embed_subs or dual_subs:
            langs = sub_langs or ["en"]
            selected_tracks, missing_langs = select_subtitle_tracks(info, langs)
            if missing_langs:
                console.print(
                    f"[yellow]Warning: subtitles unavailable for: {', '.join(missing_langs)}[/yellow]"
                )
            fetched_cues: list[tuple[str, list]] = []
            for idx, sel in enumerate(selected_tracks):
                try:
                    cues = download_subtitle_track(sel)
                except SubtitleDownloadError as exc:
                    console.print(f"[yellow]Warning: {exc}[/yellow]")
                    continue
                fetched_cues.append((sel.track.lang, cues))
                if subs:
                    sub_out = Path(f"{stem}.{sel.track.lang}.{sub_format}")
                    export_subtitles(
                        cues, sub_out, fmt=sub_format, lang=sel.track.lang, bom=sub_bom
                    )
                    subtitle_paths.append(sub_out)
                if embed_subs:
                    embed_srt = Path(f"{stem}.{sel.track.lang}.srt")
                    if not embed_srt.exists():
                        export_subtitles(cues, embed_srt, fmt="srt", lang=sel.track.lang, bom=sub_bom)
                        subtitle_paths.append(embed_srt)
                    embedded_subs.append(
                        SubtitleInput(
                            path=embed_srt,
                            lang=sel.track.lang,
                            title=sel.track.name,
                            is_default=(idx == 0),
                        )
                    )
            if dual_subs and len(fetched_cues) >= 2:
                (lang1, cues1), (lang2, cues2) = fetched_cues[0], fetched_cues[1]
                dual_path = Path(f"{stem}.{lang1}+{lang2}.srt")
                dual_text = merge_dual_language_srt(
                    cues1, cues2, primary_lang=lang1, secondary_lang=lang2
                )
                dual_path.parent.mkdir(parents=True, exist_ok=True)
                dual_path.write_text(dual_text, encoding="utf-8-sig" if sub_bom else "utf-8")
                subtitle_paths.append(dual_path)

        reporter.notice_postprocess("Processing final output(s) with ffmpeg...")
        outputs = process_outputs(
            output_mode=selection.output_mode,
            output_stem=stem,
            video_path=video_path,
            audio_path=audio_path,
            progressive_path=progressive_path,
            mp3_bitrate_kbps=selection.mp3_bitrate_kbps,
            metadata=metadata,
            subtitles=embedded_subs,
            chapters=info.chapters if embed_chapters else (),
        )
        outputs = [*outputs, *subtitle_paths]

    _history_store().record(
        source_url=info.url,
        title=info.title,
        output_paths=outputs,
        backend_name=winning_backend,
        status="completed",
        bytes_downloaded=total_bytes,
        total_size=total_bytes,
    )
    return BatchItemResult(
        url=info.url,
        ok=True,
        outputs=tuple(str(p) for p in outputs),
        backend=winning_backend,
    )


@app.command()
def download(
    urls: Annotated[list[str], typer.Argument(help="One or more YouTube video or playlist URLs.")],
    mp3: Annotated[bool, typer.Option("--mp3", help="Download audio only and convert to MP3.")] = False,
    audio_copy: Annotated[
        bool,
        typer.Option("--audio-copy", help="Download native audio losslessly without re-encoding."),
    ] = False,
    profile: Annotated[
        str,
        typer.Option("--profile", help="Format ranking profile: quality or compatibility."),
    ] = "quality",
    quality: Annotated[
        str | None,
        typer.Option("--quality", help="Preset quality (e.g. best, 1080p, 720p, mp3-320)."),
    ] = None,
    audio_bitrate: Annotated[
        int | None,
        typer.Option("--audio-bitrate", help="MP3 bitrate in kbps (128, 192, 320)."),
    ] = None,
    merge: Annotated[
        bool,
        typer.Option("--merge", help="Merge video and audio into a single file."),
    ] = False,
    separate: Annotated[
        bool,
        typer.Option("--separate", "--both", help="Save merged video AND a separate MP3 file."),
    ] = False,
    output: Annotated[
        Path | None,
        typer.Option("--output", "-o", help="Target output directory."),
    ] = None,
    no_race: Annotated[
        bool,
        typer.Option("--no-race", help="Skip backend speed racing and use the first backend."),
    ] = False,
    show_race: Annotated[
        bool,
        typer.Option("--show-race", help="Display backend race timings table."),
    ] = False,
    backend: Annotated[
        str | None,
        typer.Option("--backend", help="Force a specific backend (e.g. yt-dlp:ios)."),
    ] = None,
    cookies_from_browser: Annotated[
        str | None,
        typer.Option(
            "--cookies-from-browser",
            help="Load YouTube auth cookies from a signed-in browser (e.g. firefox, chrome, brave).",
        ),
    ] = None,
    cookies: Annotated[
        Path | None,
        typer.Option("--cookies", help="Path to a Netscape-format cookies.txt file."),
    ] = None,
    playlist_start: Annotated[
        int | None,
        typer.Option("--playlist-start", help="1-based start index for playlists."),
    ] = None,
    playlist_end: Annotated[
        int | None,
        typer.Option("--playlist-end", help="1-based inclusive end index for playlists."),
    ] = None,
    json_output: Annotated[
        bool,
        typer.Option("--json", help="Emit structured JSON summary to stdout."),
    ] = False,
    subs: Annotated[
        bool,
        typer.Option("--subs", help="Download sidecar subtitle/transcript files."),
    ] = False,
    sub_lang: Annotated[
        str | None,
        typer.Option("--sub-lang", help="Comma-separated subtitle languages (e.g. fa,en)."),
    ] = None,
    sub_format: Annotated[
        str,
        typer.Option("--sub-format", help="Subtitle export format: srt, vtt, or txt."),
    ] = "srt",
    dual_subs: Annotated[
        bool,
        typer.Option("--dual-subs", help="Merge first two selected languages into dual SRT."),
    ] = False,
    embed_subs: Annotated[
        bool,
        typer.Option(
            "--embed-subs",
            help="Soft-mux downloaded SRT subtitles (MKV recommended for Persian/RTL).",
        ),
    ] = False,
    embed_chapters: Annotated[
        bool,
        typer.Option("--embed-chapters", help="Embed video chapters into output container."),
    ] = False,
    sub_bom: Annotated[
        bool,
        typer.Option("--sub-bom", help="Write UTF-8 BOM in subtitle files for legacy players."),
    ] = False,
) -> None:
    """Download one or more YouTube videos/playlists with racing and resumability."""
    if merge and separate:
        typer.echo("Error: Options --merge and --separate are mutually exclusive.", err=True)
        raise typer.Exit(code=2)
    if mp3 and audio_copy:
        typer.echo("Error: Options --mp3 and --audio-copy are mutually exclusive.", err=True)
        raise typer.Exit(code=2)
    if profile not in {"quality", "compatibility"}:
        typer.echo("Error: --profile must be 'quality' or 'compatibility'.", err=True)
        raise typer.Exit(code=2)
    if sub_format not in {"srt", "vtt", "txt"}:
        typer.echo("Error: --sub-format must be 'srt', 'vtt', or 'txt'.", err=True)
        raise typer.Exit(code=2)
    parsed_sub_langs = [s.strip() for s in (sub_lang or "en").split(",") if s.strip()]

    output_mode_override: OutputMode | None = None
    if separate:
        output_mode_override = "both"
    elif merge:
        output_mode_override = "merge"
    elif audio_copy:
        output_mode_override = "audio_copy"

    cfg = load_config().with_overrides(
        output_dir=output,
        no_race=True if no_race else None,
        cookies_from_browser=cookies_from_browser,
        cookies_file=str(cookies) if cookies is not None else None,
    )
    backends = _select_backends(cfg, backend)
    expanded = expand_urls(
        urls,
        start=playlist_start,
        end=playlist_end,
        cookies_from_browser=cfg.cookies_from_browser,
        cookies_file=cfg.cookies_file,
    )
    console = Console(stderr=json_output)
    interactive = (
        not json_output
        and quality is None
        and not mp3
        and not audio_copy
        and len(expanded) == 1
    )

    def _handle(target_url: str) -> BatchItemResult:
        try:
            return _download_single_url(
                target_url,
                backends=backends,
                config=cfg,
                interactive=interactive,
                show_race=show_race,
                quality_override=quality,
                mp3_mode=mp3,
                audio_copy_mode=audio_copy,
                ranking_profile=profile,  # type: ignore[arg-type]
                bitrate_override=audio_bitrate,
                output_mode_override=output_mode_override,
                subs=subs,
                sub_langs=parsed_sub_langs,
                sub_format=sub_format,  # type: ignore[arg-type]
                dual_subs=dual_subs,
                embed_subs=embed_subs,
                embed_chapters=embed_chapters,
                sub_bom=sub_bom,
                console=console,
            )
        except SelectionCancelled:
            return BatchItemResult(url=target_url, ok=False, error="Cancelled by user.")
        except AuthRequiredError as exc:
            return BatchItemResult(
                url=target_url,
                ok=False,
                error=(
                    f"{exc}\n"
                    "Hint: Run `ytdl auth` (or pass `--cookies-from-browser firefox` / `--cookies cookies.txt`)."
                ),
            )

    results = run_batch(expanded, _handle)
    if json_output:
        typer.echo(json.dumps([r.to_dict() for r in results], indent=2))
    else:
        for item in results:
            if item.ok:
                console.print(f"OK {item.url} -> {', '.join(item.outputs)}", markup=False)
            else:
                console.print(f"FAILED {item.url}: {item.error}", markup=False)

    if any(not r.ok for r in results):
        raise typer.Exit(code=1)


@app.command()
def web(
    url: Annotated[
        str | None,
        typer.Argument(help="Optional YouTube URL to prefill and fetch immediately."),
    ] = None,
    browser: Annotated[
        str | None,
        typer.Option("--browser", help="Open in a specific browser (firefox, chrome, chromium, brave)."),
    ] = None,
    port: Annotated[
        int,
        typer.Option("--port", help="Local port to bind on 127.0.0.1 (0 picks a free port)."),
    ] = 0,
    no_open: Annotated[
        bool,
        typer.Option("--no-open", help="Do not automatically open the browser tab."),
    ] = False,
) -> None:
    """Open the Light & Dark ytdl Web Studio in Firefox or Chrome."""
    _launch_web(
        initial_url=url or "",
        port=port,
        browser=browser,
        auto_open=not no_open,
    )


@app.command()
def tui(
    url: Annotated[
        str | None,
        typer.Argument(help="Optional YouTube URL to prefill and fetch immediately."),
    ] = None,
) -> None:
    """Launch the full-screen terminal GUI (single-step video + audio/MP3 picker)."""
    _launch_tui(initial_url=url or "")


@app.command()
def menu() -> None:
    """Open the Omarchy-style interactive CLI menu (arrow keys via gum)."""
    _run_menu()


@app.command()
def playlist(
    url: Annotated[
        str | None,
        typer.Argument(help="YouTube playlist URL to browse and select videos from."),
    ] = None,
) -> None:
    """Interactively pick videos from a playlist and download them."""
    from ytdl.interactive_cli import interactive_playlist_download

    args = interactive_playlist_download(url)
    if args:
        app(args=args, standalone_mode=False)


@app.command()
def update(
    check_only: Annotated[
        bool,
        typer.Option("--check-only", help="Check GitHub Releases without downloading."),
    ] = False,
    pre_release: Annotated[
        bool,
        typer.Option("--pre-release", help="Include pre-release versions."),
    ] = False,
    proxy: Annotated[
        str | None,
        typer.Option("--proxy", help="HTTP/SOCKS5 proxy URL for GitHub requests."),
    ] = None,
) -> None:
    """Check or update Fetchly and yt-dlp directly from GitHub Releases."""
    from ytdl.updater import run_updates

    cfg = load_config()
    status = run_updates(
        app_prerelease=pre_release,
        engine_prerelease=pre_release,
        install=not check_only,
        proxy_url=proxy,
        cookies_from_browser=cfg.cookies_from_browser,
    )
    console = Console()
    console.print(f"[bold]Fetchly:[/bold] {status.get('app_status_text')}")
    console.print(f"[bold]yt-dlp:[/bold]  {status.get('engine_status_text')}")
    console.print(f"[bold]Packs:[/bold]   {status.get('packs_status_text')}")


@app.command()
def codecs(
    install: Annotated[
        str | None,
        typer.Option("--install", help="Install a missing component (mpv, ffmpeg, dav1d) after confirmation."),
    ] = None,
) -> None:
    """Inspect playback codecs/players and optionally install missing ones with confirmation."""
    from ytdl.interactive_cli import confirm, render_codecs_table
    from ytdl.updater import detect_media_environment, install_media_component

    env = detect_media_environment()
    render_codecs_table(env)
    if install:
        if confirm(f"Install '{install}' using your OS package manager?"):
            receipt = install_media_component(install, confirmed=True)
            Console().print(receipt["message"])
            if receipt["status"] != "verified":
                raise typer.Exit(code=1)
        else:
            Console().print("Cancelled.")


@app.command()
def auth(
    browser: Annotated[
        str | None,
        typer.Option("--browser", help="Save a signed-in browser for cookies (e.g. firefox, chrome)."),
    ] = None,
    cookies: Annotated[
        Path | None,
        typer.Option("--cookies", help="Validate and save a cookies.txt file path."),
    ] = None,
    open_login: Annotated[
        bool,
        typer.Option("--open", help="Open YouTube in your default browser."),
    ] = False,
    clear: Annotated[
        bool,
        typer.Option("--clear", help="Clear saved cookie/auth settings."),
    ] = False,
) -> None:
    """Configure YouTube authentication cookies for yt-dlp."""
    cfg = load_config()
    if clear:
        save_config(cfg.with_overrides(cookies_from_browser="", cookies_file=""))
        typer.echo("Cleared saved YouTube auth settings.")
        return
    if open_login:
        open_url(YOUTUBE_LOGIN_URL)
        typer.echo(f"Opened {YOUTUBE_LOGIN_URL}")
        typer.echo(f"Cookie guide: {COOKIES_GUIDE_URL}")
    if browser is not None:
        save_config(cfg.with_overrides(cookies_from_browser=browser.strip(), cookies_file=""))
        typer.echo(f"Saved cookies_from_browser = {browser.strip()}")
        return
    if cookies is not None:
        resolved = validate_cookies_file(str(cookies))
        save_config(cfg.with_overrides(cookies_from_browser="", cookies_file=str(resolved)))
        typer.echo(f"Saved cookies_file = {resolved}")
        return
    if not open_login:
        browsers = detect_installed_browsers()
        typer.echo(f"Detected browsers: {', '.join(browsers) if browsers else 'none'}")
        typer.echo(f"Current cookies_from_browser: {cfg.cookies_from_browser or 'none'}")
        typer.echo(f"Current cookies_file: {cfg.cookies_file or 'none'}")
        typer.echo("Examples: `ytdl auth --browser firefox` or `ytdl auth --open`")


@app.command()
def resume(
    directory: Annotated[
        Path | None,
        typer.Option("--dir", help="Directory to scan for incomplete .ytdl.json jobs."),
    ] = None,
) -> None:
    """List and interactively resume incomplete downloads."""
    cfg = load_config()
    target_dir = cfg.output_dir if directory is None else directory
    items = list_incomplete_states(target_dir)
    if not items:
        typer.echo(f"No incomplete downloads found in {target_dir}.")
        return
    try:
        state_path = pick_incomplete_state(items)
    except SelectionCancelled:
        typer.echo("Cancelled.")
        return
    backends = build_backends(cfg.to_registry_config())
    refresh_fn = (
        (lambda ref: backends[0].get_stream_url(ref.source_url, ref.format_id))
        if backends
        else None
    )
    result = resume_from_state(state_path, refresh_fn=refresh_fn)
    typer.echo(f"Resumed {result.target_path} ({result.status}).")


@app.command()
def history(
    clear: Annotated[bool, typer.Option("--clear", help="Clear recorded history.")] = False,
    json_output: Annotated[
        bool,
        typer.Option("--json", help="Emit history entries as JSON."),
    ] = False,
) -> None:
    """Display or clear local download history."""
    store = _history_store()
    if clear:
        store.clear()
        typer.echo("History cleared.")
        return
    entries = store.list_entries()
    if json_output:
        typer.echo(json.dumps([e.to_dict() for e in entries], indent=2))
    else:
        render_history_table(entries)


@config_app.command("path")
def config_path() -> None:
    """Print the resolved config.toml path."""
    typer.echo(str(config_file_path()))


@config_app.command("show")
def config_show() -> None:
    """Print the effective configuration as JSON."""
    cfg = load_config()
    payload = {
        "output_dir": str(cfg.output_dir),
        "filename_template": cfg.filename_template,
        "default_quality": cfg.default_quality,
        "default_mp3_bitrate": cfg.default_mp3_bitrate,
        "default_output_mode": cfg.default_output_mode,
        "ytdlp_clients": list(cfg.ytdlp_clients),
        "cobalt_instances": list(cfg.cobalt_instances),
        "piped_instances": list(cfg.piped_instances),
        "invidious_instances": list(cfg.invidious_instances),
        "race_timeout": cfg.race_timeout,
        "no_race": cfg.no_race,
        "cookies_from_browser": cfg.cookies_from_browser,
        "cookies_file": cfg.cookies_file,
    }
    typer.echo(json.dumps(payload, indent=2))


@config_app.command("edit")
def config_edit() -> None:
    """Create config.toml if missing and open it in $EDITOR."""
    path = config_file_path()
    if not path.exists():
        save_config(UserConfig(), path)
    editor = os.environ.get("EDITOR", "vi")
    subprocess.run([*shlex.split(editor), str(path)], check=False)


@app.command()
def daemon(
    socket_path: Annotated[
        Path | None,
        typer.Option("--socket", help="Unix domain socket path (defaults to $XDG_RUNTIME_DIR/ytdl.sock)."),
    ] = None,
    tcp: Annotated[
        str | None,
        typer.Option("--tcp", help="Optional TCP bind host:port (e.g. 127.0.0.1:47890)."),
    ] = None,
    db_path: Annotated[
        Path | None,
        typer.Option("--db", help="Path to SQLite queue database."),
    ] = None,
) -> None:
    """Run the headless NDJSON RPC daemon for desktop/mobile clients and bar plugins."""
    from ytdl.daemon import (
        DaemonService,
        QueueWorker,
        default_queue_db_path,
        default_socket_path,
        serve_tcp,
        serve_unix,
    )
    from ytdl.queue_store import QueueStore

    import socketserver
    import threading

    store = QueueStore(db_path or default_queue_db_path(), recover_inflight=True)
    server_ref: list[object] = []

    def _trigger_shutdown() -> None:
        if server_ref:
            threading.Thread(target=server_ref[0].shutdown, daemon=True).start()  # type: ignore[attr-defined]

    service = DaemonService(store, on_shutdown=_trigger_shutdown)
    worker = QueueWorker(store)
    worker.start()
    unix_target: Path | None = None
    if tcp is None and not hasattr(socketserver, "UnixStreamServer"):
        tcp = "127.0.0.1:47890"
    if tcp:
        host, port_s = tcp.rsplit(":", 1)
        server = serve_tcp(host.strip(), int(port_s.strip()), service)
        typer.echo(f"ytdl daemon listening on tcp://{host.strip()}:{port_s.strip()}")
    else:
        unix_target = socket_path or default_socket_path()
        server = serve_unix(unix_target, service)
        typer.echo(f"ytdl daemon listening on unix://{unix_target}")
    server_ref.append(server)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        worker.stop()
        server.server_close()
        if unix_target is not None:
            unix_target.unlink(missing_ok=True)
        store.close()


def run(argv: list[str] | None = None) -> None:
    """Console entrypoint routing bare URLs straight into the Web Studio."""
    args = list(sys.argv[1:] if argv is None else argv)
    if args and args[0].startswith(("http://", "https://")):
        _launch_web(initial_url=args[0])
        return
    app()
