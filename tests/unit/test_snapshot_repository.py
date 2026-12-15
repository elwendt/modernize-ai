"""Tests for the snapshot-backed analytics repository."""

import json
from pathlib import Path
from typing import Any

import pytest

from app.config import DEFAULT_SNAPSHOT_PATH
from app.errors import DataSourceUnavailableError, NotFoundError
from app.repositories import analytics as analytics_module
from app.repositories.analytics import AnalyticsRepository, SnapshotAnalyticsRepository


def _snapshot_payload(**overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "snapshot_id": "test-snapshot",
        "generated_at": "2026-12-14T00:00:00Z",
        "source": "synthetic",
        "contract_status": "provisional",
        "metrics": [
            {
                "name": "applications_in_portfolio",
                "label": "Applications",
                "value": 3,
                "unit": "count",
                "description": "Test metric.",
            }
        ],
    }
    payload.update(overrides)
    return payload


def _write(path: Path, payload: object) -> Path:
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def test_bundled_demo_snapshot_is_valid_and_synthetic() -> None:
    snapshot = SnapshotAnalyticsRepository(DEFAULT_SNAPSHOT_PATH).get_snapshot()

    assert snapshot.source == "synthetic"
    assert snapshot.contract_status == "provisional"
    assert snapshot.metrics


def test_satisfies_repository_protocol() -> None:
    repository: AnalyticsRepository = SnapshotAnalyticsRepository(DEFAULT_SNAPSHOT_PATH)

    assert repository.get_snapshot() is not None


def test_get_metric_returns_named_metric(tmp_path: Path) -> None:
    repository = SnapshotAnalyticsRepository(_write(tmp_path / "s.json", _snapshot_payload()))

    metric = repository.get_metric("applications_in_portfolio")

    assert metric.value == 3
    assert metric.unit == "count"


def test_get_metric_raises_not_found(tmp_path: Path) -> None:
    repository = SnapshotAnalyticsRepository(_write(tmp_path / "s.json", _snapshot_payload()))

    with pytest.raises(NotFoundError, match="unknown_metric"):
        repository.get_metric("unknown_metric")


def test_snapshot_is_loaded_once_and_cached(tmp_path: Path) -> None:
    path = _write(tmp_path / "s.json", _snapshot_payload())
    repository = SnapshotAnalyticsRepository(path)

    first = repository.get_snapshot()
    path.unlink()

    assert repository.get_snapshot() is first


def test_missing_file_raises_data_source_unavailable(tmp_path: Path) -> None:
    repository = SnapshotAnalyticsRepository(tmp_path / "missing.json")

    with pytest.raises(DataSourceUnavailableError, match="not found"):
        repository.get_snapshot()


def test_invalid_json_raises_data_source_unavailable(tmp_path: Path) -> None:
    path = tmp_path / "s.json"
    path.write_text("{not json", encoding="utf-8")

    with pytest.raises(DataSourceUnavailableError, match="could not be read"):
        SnapshotAnalyticsRepository(path).get_snapshot()


@pytest.mark.parametrize(
    "overrides",
    [
        {"source": "unknown"},
        {
            "metrics": [
                {"name": "Bad Name", "label": "x", "value": 1, "unit": "u", "description": ""}
            ]
        },
        {"unexpected_field": True},
        {
            "metrics": [
                {"name": "dup", "label": "a", "value": 1, "unit": "u", "description": ""},
                {"name": "dup", "label": "b", "value": 2, "unit": "u", "description": ""},
            ]
        },
    ],
)
def test_schema_violations_raise_data_source_unavailable(
    tmp_path: Path, overrides: dict[str, Any]
) -> None:
    path = _write(tmp_path / "s.json", _snapshot_payload(**overrides))

    with pytest.raises(DataSourceUnavailableError, match="failed validation"):
        SnapshotAnalyticsRepository(path).get_snapshot()


def test_oversized_snapshot_is_rejected(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(analytics_module, "MAX_SNAPSHOT_BYTES", 10)
    path = _write(tmp_path / "s.json", _snapshot_payload())

    with pytest.raises(DataSourceUnavailableError, match="limit"):
        SnapshotAnalyticsRepository(path).get_snapshot()


def test_failed_load_is_retried_on_next_call(tmp_path: Path) -> None:
    path = tmp_path / "s.json"
    repository = SnapshotAnalyticsRepository(path)
    with pytest.raises(DataSourceUnavailableError):
        repository.get_snapshot()

    _write(path, _snapshot_payload())

    assert repository.get_snapshot().snapshot_id == "test-snapshot"
