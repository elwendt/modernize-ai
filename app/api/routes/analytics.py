"""Read-only analytics endpoints backed by the analytics repository."""

from typing import Annotated

from fastapi import APIRouter, Path

from app.api.dependencies import AnalyticsRepositoryDep
from app.models.analytics import METRIC_NAME_PATTERN, AnalyticsSnapshot, SnapshotMetric
from app.models.errors import ErrorResponse

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get(
    "/snapshot",
    response_model=AnalyticsSnapshot,
    summary="Current analytics snapshot",
    responses={503: {"model": ErrorResponse, "description": "Snapshot unavailable"}},
)
def read_snapshot(repository: AnalyticsRepositoryDep) -> AnalyticsSnapshot:
    return repository.get_snapshot()


@router.get(
    "/metrics/{metric_name}",
    response_model=SnapshotMetric,
    summary="A single snapshot metric",
    responses={
        404: {"model": ErrorResponse, "description": "Metric not found"},
        503: {"model": ErrorResponse, "description": "Snapshot unavailable"},
    },
)
def read_metric(
    metric_name: Annotated[str, Path(pattern=METRIC_NAME_PATTERN)],
    repository: AnalyticsRepositoryDep,
) -> SnapshotMetric:
    return repository.get_metric(metric_name)
