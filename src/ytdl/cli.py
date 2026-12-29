"""Command-line interface entrypoint for ytdl."""

from __future__ import annotations

import json
import logging
from typing import Annotated

from rich.console import Console
from rich.table import Table
import typer

from ytdl import __version__
from ytdl.doctor import ToolCheckResult, has_required_failures, run_doctor
from ytdl.logging_config import LOGGER_NAME, configure_logging

app = typer.Typer(
    name="ytdl",
    help="Resumable terminal CLI for YouTube video and MP3 downloads.",
    no_args_is_help=True,
)


def _version_callback(value: bool) -> None:
    if value:
        typer.echo(f"ytdl {__version__}")
        raise typer.Exit(code=0)


@app.callback()
def main(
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
