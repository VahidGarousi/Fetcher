"""Tests for logging verbosity configuration."""

import io
import logging

import pytest

from ytdl.logging_config import configure_logging, resolve_log_level


def test_mutually_exclusive_flags_raise() -> None:
    with pytest.raises(ValueError, match="mutually exclusive"):
        resolve_log_level(quiet=True, verbose=True)

    with pytest.raises(ValueError, match="mutually exclusive"):
        configure_logging(quiet=True, verbose=True)


def test_default_level_hides_debug_and_shows_info() -> None:
    buf = io.StringIO()
    logger = configure_logging(quiet=False, verbose=False, stream=buf)

    logger.debug("debug message")
    logger.info("info message")
    logger.error("error message")

    output = buf.getvalue()
    assert "debug message" not in output
    assert "info message" in output
    assert "error message" in output
    assert logger.level == logging.INFO


def test_verbose_level_emits_debug_logs() -> None:
    buf = io.StringIO()
    logger = configure_logging(quiet=False, verbose=True, stream=buf)

    logger.debug("debug detail")

    assert "debug detail" in buf.getvalue()
    assert logger.level == logging.DEBUG


def test_quiet_level_suppresses_info_and_debug_but_keeps_errors() -> None:
    buf = io.StringIO()
    logger = configure_logging(quiet=True, verbose=False, stream=buf)

    logger.debug("hidden debug")
    logger.info("hidden info")
    logger.warning("hidden warning")
    logger.error("visible error")

    output = buf.getvalue()
    assert "hidden debug" not in output
    assert "hidden info" not in output
    assert "hidden warning" not in output
    assert "visible error" in output
    assert logger.level == logging.ERROR


def test_reconfiguring_replaces_handlers_without_duplication() -> None:
    buf = io.StringIO()
    configure_logging(stream=buf)
    logger = configure_logging(stream=buf)

    logger.info("single line")

    assert buf.getvalue().count("single line") == 1
    assert len(logger.handlers) == 1
