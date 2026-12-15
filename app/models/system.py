"""Response models for service identification and health endpoints."""

from typing import Literal

from pydantic import BaseModel


class ServiceInfo(BaseModel):
    """Basic application identification returned by ``GET /``."""

    name: str
    service: str
    version: str
    environment: str
    description: str
    docs_url: str | None


class HealthStatus(BaseModel):
    """Liveness status returned by ``GET /health``."""

    status: Literal["healthy"]
    service: str


class VersionInfo(BaseModel):
    """Application version returned by ``GET /version``."""

    version: str
