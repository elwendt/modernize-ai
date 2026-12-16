"""Tests for environment-based backend and frontend configuration."""

from pathlib import Path

import pytest
from pydantic import ValidationError

from app.config import DEFAULT_SNAPSHOT_PATH, Settings
from frontend.config import FrontendSettings


def test_backend_defaults() -> None:
    settings = Settings(_env_file=None)

    assert settings.app_name == "ModernizeAI"
    assert settings.service_name == "modernize-ai"
    assert settings.environment == "development"
    assert settings.log_level == "INFO"
    assert settings.log_format == "json"
    assert settings.docs_enabled is True
    assert settings.snapshot_path == DEFAULT_SNAPSHOT_PATH
    assert DEFAULT_SNAPSHOT_PATH.is_file()


def test_backend_reads_prefixed_environment_variables(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("MODERNIZE_ENVIRONMENT", "production")
    monkeypatch.setenv("MODERNIZE_LOG_LEVEL", "WARNING")
    monkeypatch.setenv("MODERNIZE_DOCS_ENABLED", "false")
    monkeypatch.setenv("MODERNIZE_SNAPSHOT_PATH", str(tmp_path / "snapshot.json"))

    settings = Settings(_env_file=None)

    assert settings.environment == "production"
    assert settings.log_level == "WARNING"
    assert settings.docs_enabled is False
    assert settings.snapshot_path == tmp_path / "snapshot.json"


def test_backend_ignores_unprefixed_variables(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ENVIRONMENT", "production")

    assert Settings(_env_file=None).environment == "development"


def test_backend_reads_env_file(tmp_path: Path) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text("MODERNIZE_LOG_LEVEL=DEBUG\n", encoding="utf-8")

    assert Settings(_env_file=env_file).log_level == "DEBUG"


@pytest.mark.parametrize(
    ("variable", "value"),
    [
        ("MODERNIZE_LOG_LEVEL", "VERBOSE"),
        ("MODERNIZE_ENVIRONMENT", "staging"),
        ("MODERNIZE_LOG_FORMAT", "xml"),
    ],
)
def test_backend_rejects_invalid_values(
    monkeypatch: pytest.MonkeyPatch, variable: str, value: str
) -> None:
    monkeypatch.setenv(variable, value)

    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_settings_are_immutable() -> None:
    settings = Settings(_env_file=None)

    with pytest.raises(ValidationError):
        settings.environment = "production"  # type: ignore[misc]


def test_frontend_defaults_and_overrides(monkeypatch: pytest.MonkeyPatch) -> None:
    assert str(FrontendSettings(_env_file=None).api_base_url) == "http://localhost:8000/"

    monkeypatch.setenv("MODERNIZE_API_BASE_URL", "http://backend:8000")
    monkeypatch.setenv("MODERNIZE_API_TIMEOUT_SECONDS", "2.5")
    settings = FrontendSettings(_env_file=None)

    assert settings.api_base_url.host == "backend"
    assert settings.api_timeout_seconds == 2.5


@pytest.mark.parametrize(
    ("variable", "value"),
    [("MODERNIZE_API_BASE_URL", "not-a-url"), ("MODERNIZE_API_TIMEOUT_SECONDS", "0")],
)
def test_frontend_rejects_invalid_values(
    monkeypatch: pytest.MonkeyPatch, variable: str, value: str
) -> None:
    monkeypatch.setenv(variable, value)

    with pytest.raises(ValidationError):
        FrontendSettings(_env_file=None)
