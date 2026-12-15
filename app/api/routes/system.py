"""Service identification, health and version endpoints."""

from fastapi import APIRouter

from app import __version__
from app.api.dependencies import SettingsDep
from app.models.system import HealthStatus, ServiceInfo, VersionInfo

router = APIRouter(tags=["system"])

SERVICE_DESCRIPTION = "Enterprise application modernization and intelligence platform."


@router.get("/", response_model=ServiceInfo, summary="Identify the service")
def read_root(settings: SettingsDep) -> ServiceInfo:
    return ServiceInfo(
        name=settings.app_name,
        service=settings.service_name,
        version=__version__,
        environment=settings.environment,
        description=SERVICE_DESCRIPTION,
        docs_url="/docs" if settings.docs_enabled else None,
    )


@router.get("/health", response_model=HealthStatus, summary="Liveness check")
def read_health(settings: SettingsDep) -> HealthStatus:
    # Liveness only: deliberately independent of optional data sources so that a
    # missing analytics snapshot or LLM outage does not restart the container.
    return HealthStatus(status="healthy", service=settings.service_name)


@router.get("/version", response_model=VersionInfo, summary="Application version")
def read_version() -> VersionInfo:
    return VersionInfo(version=__version__)
