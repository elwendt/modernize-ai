"""Top-level API router composition."""

from fastapi import APIRouter

from app.api.routes import analytics, assessments, system

API_V1_PREFIX = "/api/v1"

api_router = APIRouter()
# Operational endpoints stay at the root so health checks and probes use stable paths.
api_router.include_router(system.router)
# Versioned resource endpoints.
api_router.include_router(analytics.router, prefix=API_V1_PREFIX)
api_router.include_router(assessments.router, prefix=API_V1_PREFIX)
