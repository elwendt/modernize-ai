"""FastAPI application factory.

Run locally with::

    uvicorn app.main:create_app --factory --reload

The factory avoids import-time side effects (reading configuration, configuring
logging), which keeps tests isolated and configuration explicit.
"""

import logging

from fastapi import FastAPI

from app import __version__
from app.api.error_handlers import register_exception_handlers
from app.api.middleware import RequestContextMiddleware
from app.api.router import api_router
from app.config import Settings, get_settings
from app.logging_config import configure_logging
from app.repositories.analytics import SnapshotAnalyticsRepository
from app.services.assessment import build_assessment_service

logger = logging.getLogger(__name__)


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build and configure the FastAPI application."""
    settings = settings or get_settings()
    configure_logging(settings.log_level, settings.log_format)

    app = FastAPI(
        title=settings.app_name,
        version=__version__,
        description="Enterprise application modernization and intelligence platform API.",
        docs_url="/docs" if settings.docs_enabled else None,
        redoc_url="/redoc" if settings.docs_enabled else None,
        openapi_url="/openapi.json" if settings.docs_enabled else None,
    )
    app.state.settings = settings
    app.state.analytics_repository = SnapshotAnalyticsRepository(settings.snapshot_path)
    app.state.assessment_runner = build_assessment_service(settings)

    app.add_middleware(RequestContextMiddleware)
    register_exception_handlers(app)
    app.include_router(api_router)

    logger.info(
        "Application created",
        extra={
            "context": {
                "service": settings.service_name,
                "version": __version__,
                "environment": settings.environment,
                "docs_enabled": settings.docs_enabled,
            }
        },
    )
    return app
