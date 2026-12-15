"""Frontend API client exercised against the real FastAPI application (in-process)."""

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app import __version__
from frontend.api_client import ModernizeApiClient


def test_api_client_reads_status_from_backend(app: FastAPI) -> None:
    with TestClient(app) as http_client:
        status = ModernizeApiClient(http_client).get_status()

    assert status.reachable is True
    assert status.healthy is True
    assert status.version == __version__


def test_api_client_reads_analytics_snapshot_from_backend(app: FastAPI) -> None:
    with TestClient(app) as http_client:
        snapshot = ModernizeApiClient(http_client).get_analytics_snapshot()

    assert snapshot["source"] == "synthetic"
    assert snapshot["metrics"]
