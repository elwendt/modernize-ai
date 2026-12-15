"""Analytics repository interface and snapshot-backed implementation.

The public application reads analytics from a JSON snapshot so that it runs
independently of Databricks Free Edition availability (see ADR-0002). A
Databricks-backed implementation can be added later behind the same interface.
"""

import json
import logging
import threading
from pathlib import Path
from typing import Protocol

from pydantic import ValidationError

from app.errors import DataSourceUnavailableError, NotFoundError
from app.models.analytics import AnalyticsSnapshot, SnapshotMetric

logger = logging.getLogger(__name__)

# Snapshots are small summary exports; refuse anything unexpectedly large rather
# than reading it into memory.
MAX_SNAPSHOT_BYTES = 5 * 1024 * 1024


class AnalyticsRepository(Protocol):
    """Read-only access to analytical metrics."""

    def get_snapshot(self) -> AnalyticsSnapshot:
        """Return the current analytics snapshot."""
        ...

    def get_metric(self, name: str) -> SnapshotMetric:
        """Return a single metric by name, or raise :class:`NotFoundError`."""
        ...


class SnapshotAnalyticsRepository:
    """Analytics repository backed by a validated JSON snapshot file.

    The file is read lazily on first use and cached for the lifetime of the
    repository, so the application can start even if the snapshot is missing;
    affected endpoints then report the data source as unavailable.
    """

    def __init__(self, snapshot_path: Path) -> None:
        self._snapshot_path = snapshot_path
        self._snapshot: AnalyticsSnapshot | None = None
        self._lock = threading.Lock()

    def get_snapshot(self) -> AnalyticsSnapshot:
        if self._snapshot is None:
            with self._lock:
                if self._snapshot is None:
                    self._snapshot = self._load()
        return self._snapshot

    def get_metric(self, name: str) -> SnapshotMetric:
        for metric in self.get_snapshot().metrics:
            if metric.name == name:
                return metric
        raise NotFoundError(f"Metric '{name}' was not found in the analytics snapshot.")

    def _load(self) -> AnalyticsSnapshot:
        path = self._snapshot_path
        try:
            size = path.stat().st_size
            if size > MAX_SNAPSHOT_BYTES:
                raise DataSourceUnavailableError(
                    f"Analytics snapshot exceeds the {MAX_SNAPSHOT_BYTES}-byte limit."
                )
            raw = json.loads(path.read_text(encoding="utf-8"))
            snapshot = AnalyticsSnapshot.model_validate(raw)
        except FileNotFoundError as exc:
            raise DataSourceUnavailableError("Analytics snapshot file was not found.") from exc
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise DataSourceUnavailableError("Analytics snapshot could not be read.") from exc
        except ValidationError as exc:
            raise DataSourceUnavailableError("Analytics snapshot failed validation.") from exc

        logger.info(
            "Loaded analytics snapshot",
            extra={
                "context": {
                    "snapshot_id": snapshot.snapshot_id,
                    "source": snapshot.source,
                    "metric_count": len(snapshot.metrics),
                }
            },
        )
        return snapshot
