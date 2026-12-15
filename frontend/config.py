"""Frontend configuration resolved from ``MODERNIZE_*`` environment variables."""

from functools import lru_cache

from pydantic import Field, HttpUrl
from pydantic_settings import BaseSettings, SettingsConfigDict


class FrontendSettings(BaseSettings):
    """Settings used by the Streamlit frontend. Holds no secrets."""

    model_config = SettingsConfigDict(
        env_prefix="MODERNIZE_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        frozen=True,
    )

    api_base_url: HttpUrl = HttpUrl("http://localhost:8000")
    api_timeout_seconds: float = Field(default=5.0, gt=0, le=60)


@lru_cache
def get_frontend_settings() -> FrontendSettings:
    """Return process-wide frontend settings."""
    return FrontendSettings()
