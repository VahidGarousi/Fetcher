"""Centralized logging configuration for ytdl."""

from __future__ import annotations

import logging
import sys
from typing import TextIO

LOGGER_NAME = "ytdl"


def resolve_log_level(quiet: bool = False, verbose: bool = False) -> int:
    """Return the effective logging level for quiet/verbose flags.

    Raises:
        ValueError: If both ``quiet`` and ``verbose`` are enabled.
    """
    if quiet and verbose:
        raise ValueError("Options --quiet and --verbose are mutually exclusive.")
    if verbose:
        return logging.DEBUG
    if quiet:
        return logging.ERROR
    return logging.INFO


def configure_logging(
    quiet: bool = False,
    verbose: bool = False,
    stream: TextIO | None = None,
) -> logging.Logger:
    """Configure the ``ytdl`` logger to write to stderr (or ``stream``)."""
    level = resolve_log_level(quiet=quiet, verbose=verbose)
    logger = logging.getLogger(LOGGER_NAME)
    logger.setLevel(level)
    logger.propagate = False

    # Replace existing handlers so repeated CLI invocations don't duplicate lines.
    logger.handlers.clear()
    handler = logging.StreamHandler(sys.stderr if stream is None else stream)
    handler.setLevel(level)
    handler.setFormatter(logging.Formatter("%(levelname)s: %(message)s"))
    logger.addHandler(handler)
    return logger
