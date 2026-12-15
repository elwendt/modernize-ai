"""Shared pytest fixtures.

Tests never read a developer's ``.env`` file or ``MODERNIZE_*`` shell variables, and
never require Databricks or LLM credentials.
"""

import os
from collections.abc import Callable, Iterator

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app

SettingsFactory = Callable[..., Settings]


@pytest.fixture(autouse=True)
def _isolate_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in list(os.environ):
        if name.startswith("MODERNIZE_"):
            monkeypatch.delenv(name)


@pytest.fixture
def make_settings() -> SettingsFactory:
    """Return a factory that builds test settings without reading any ``.env`` file."""

    def factory(**overrides: object) -> Settings:
        values: dict[str, object] = {"environment": "test", "log_format": "text"}
        values.update(overrides)
        return Settings(_env_file=None, **values)

    return factory


@pytest.fixture
def settings(make_settings: SettingsFactory) -> Settings:
    return make_settings()


@pytest.fixture
def app(settings: Settings) -> FastAPI:
    return create_app(settings)


@pytest.fixture
def client(app: FastAPI) -> Iterator[TestClient]:
    with TestClient(app, raise_server_exceptions=False) as test_client:
        yield test_client
