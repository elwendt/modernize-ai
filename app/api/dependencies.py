"""FastAPI dependency providers.

Concrete implementations are created once in :func:`app.main.create_app` and
stored on ``app.state``; routes receive them through these providers, which tests
can replace with ``app.dependency_overrides``.
"""

from typing import Annotated

from fastapi import Depends, Request

from app.config import Settings
from app.repositories.analytics import AnalyticsRepository


def get_app_settings(request: Request) -> Settings:
    """Return the settings the application was created with."""
    return request.app.state.settings


def get_analytics_repository(request: Request) -> AnalyticsRepository:
    """Return the configured analytics repository."""
    return request.app.state.analytics_repository


SettingsDep = Annotated[Settings, Depends(get_app_settings)]
AnalyticsRepositoryDep = Annotated[AnalyticsRepository, Depends(get_analytics_repository)]
