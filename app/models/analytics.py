"""Analytics snapshot models.

PROVISIONAL: these models describe the Day 1 synthetic snapshot only. They will be
revised to match ``docs/data-contract.md`` once the project owner approves the
shared data contract. Application, assessment and finding models are
intentionally not defined yet.
"""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

METRIC_NAME_PATTERN = r"^[a-z][a-z0-9_]{0,63}$"


class SnapshotMetric(BaseModel):
    """A single named portfolio-level metric."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    name: str = Field(pattern=METRIC_NAME_PATTERN)
    label: str = Field(min_length=1, max_length=120)
    value: int | float
    unit: str = Field(min_length=1, max_length=40)
    description: str = Field(max_length=500)


class AnalyticsSnapshot(BaseModel):
    """A point-in-time export of analytical metrics."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    snapshot_id: str = Field(min_length=1, max_length=100)
    generated_at: datetime
    source: Literal["synthetic", "databricks_export"]
    contract_status: Literal["provisional", "approved"]
    metrics: list[SnapshotMetric]

    @model_validator(mode="after")
    def _metric_names_are_unique(self) -> "AnalyticsSnapshot":
        names = [metric.name for metric in self.metrics]
        duplicates = sorted({name for name in names if names.count(name) > 1})
        if duplicates:
            raise ValueError(f"duplicate metric names: {', '.join(duplicates)}")
        return self
