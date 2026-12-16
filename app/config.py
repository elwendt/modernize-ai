"""Environment-based application settings.

All configuration is externalized through environment variables prefixed with
``MODERNIZE_`` (optionally loaded from a local, untracked ``.env`` file). See
``.env.example`` for the documented variables.
"""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_SNAPSHOT_PATH = (
    Path(__file__).parent / "data" / "snapshots" / "demo_analytics_snapshot.json"
)
# Repository samples/ directory when running from a source checkout. Containers set
# MODERNIZE_SAMPLES_DIR explicitly.
DEFAULT_SAMPLES_DIR = Path(__file__).resolve().parents[1] / "samples"

Environment = Literal["development", "test", "production"]
LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
LogFormat = Literal["json", "text"]


class Settings(BaseSettings):
    """Backend configuration resolved from the environment."""

    model_config = SettingsConfigDict(
        env_prefix="MODERNIZE_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        frozen=True,
    )

    app_name: str = "ModernizeAI"
    service_name: str = "modernize-ai"
    environment: Environment = "development"
    log_level: LogLevel = "INFO"
    log_format: LogFormat = "json"
    docs_enabled: bool = True
    snapshot_path: Path = Field(
        default=DEFAULT_SNAPSHOT_PATH,
        description="Analytics snapshot JSON consumed by the snapshot analytics repository.",
    )
    samples_dir: Path = Field(
        default=DEFAULT_SAMPLES_DIR,
        description="Root of the approved bundled samples; only registered subdirectories "
        "are ever analyzed.",
    )
    bandit_timeout_seconds: int = Field(default=60, ge=5, le=600)


@lru_cache
def get_settings() -> Settings:
    """Return process-wide settings, read once from the environment."""
    return Settings()
