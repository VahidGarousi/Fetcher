"""Shared pytest fixtures keeping offline localhost tests isolated from host proxies."""

from __future__ import annotations

import pytest

_PROXY_ENV_VARS = (
    "HTTP_PROXY",
    "HTTPS_PROXY",
    "ALL_PROXY",
    "http_proxy",
    "https_proxy",
    "all_proxy",
)


@pytest.fixture(autouse=True)
def _isolate_host_proxy_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """Prevent host proxy env vars from intercepting local 127.0.0.1 test servers."""
    for var in _PROXY_ENV_VARS:
        monkeypatch.delenv(var, raising=False)
