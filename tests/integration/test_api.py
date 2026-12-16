"""API endpoint and error-handling tests using FastAPI's TestClient."""

from collections.abc import Callable
from pathlib import Path

from fastapi import APIRouter
from fastapi.testclient import TestClient

from app import __version__
from app.config import Settings
from app.main import create_app

SettingsFactory = Callable[..., Settings]


# ------------------------------------------------------------------ system endpoints
def test_root_identifies_service(client: TestClient) -> None:
    response = client.get("/")

    assert response.status_code == 200
    body = response.json()
    assert body["name"] == "ModernizeAI"
    assert body["service"] == "modernize-ai"
    assert body["version"] == __version__
    assert body["environment"] == "test"
    assert body["docs_url"] == "/docs"


def test_health_returns_healthy(client: TestClient) -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "healthy", "service": "modernize-ai"}


def test_health_does_not_depend_on_snapshot(make_settings: SettingsFactory, tmp_path: Path) -> None:
    app = create_app(make_settings(snapshot_path=tmp_path / "missing.json"))

    with TestClient(app) as client:
        assert client.get("/health").status_code == 200


def test_version_returns_current_version(client: TestClient) -> None:
    response = client.get("/version")

    assert response.status_code == 200
    assert response.json() == {"version": "0.1.0"}


def test_openapi_documentation_is_served(client: TestClient) -> None:
    schema = client.get("/openapi.json")

    assert schema.status_code == 200
    assert schema.json()["info"]["version"] == __version__
    assert {"/", "/health", "/version"} <= set(schema.json()["paths"])
    assert client.get("/docs").status_code == 200
    assert client.get("/redoc").status_code == 200


def test_documentation_can_be_disabled(make_settings: SettingsFactory) -> None:
    with TestClient(create_app(make_settings(docs_enabled=False))) as client:
        assert client.get("/docs").status_code == 404
        assert client.get("/openapi.json").status_code == 404
        assert client.get("/").json()["docs_url"] is None


# ------------------------------------------------------------------ analytics endpoints
def test_analytics_snapshot_returns_synthetic_data(client: TestClient) -> None:
    response = client.get("/api/v1/analytics/snapshot")

    assert response.status_code == 200
    body = response.json()
    assert body["source"] == "synthetic"
    assert body["contract_status"] == "provisional"
    assert len(body["metrics"]) > 0


def test_analytics_metric_returns_single_metric(client: TestClient) -> None:
    response = client.get("/api/v1/analytics/metrics/applications_in_portfolio")

    assert response.status_code == 200
    assert response.json()["name"] == "applications_in_portfolio"


# ------------------------------------------------------------------ error handling
def test_unknown_metric_returns_404_envelope(client: TestClient) -> None:
    response = client.get("/api/v1/analytics/metrics/does_not_exist")

    assert response.status_code == 404
    error = response.json()["error"]
    assert error["code"] == "not_found"
    assert "does_not_exist" in error["message"]
    assert error["request_id"] == response.headers["X-Request-ID"]


def test_invalid_metric_name_returns_422_without_echoing_input(client: TestClient) -> None:
    response = client.get("/api/v1/analytics/metrics/Bad-Name")

    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "validation_error"
    assert error["details"][0]["loc"] == ["path", "metric_name"]
    assert "input" not in error["details"][0]


def test_unknown_route_returns_404_envelope(client: TestClient) -> None:
    response = client.get("/no/such/route")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_wrong_method_returns_405_with_allow_header(client: TestClient) -> None:
    response = client.post("/health")

    assert response.status_code == 405
    assert response.json()["error"]["code"] == "method_not_allowed"
    assert "GET" in response.headers["allow"]


def test_missing_snapshot_returns_503(make_settings: SettingsFactory, tmp_path: Path) -> None:
    app = create_app(make_settings(snapshot_path=tmp_path / "missing.json"))

    with TestClient(app) as client:
        response = client.get("/api/v1/analytics/snapshot")

    assert response.status_code == 503
    error = response.json()["error"]
    assert error["code"] == "data_source_unavailable"
    # Internal file paths must not leak to clients.
    assert str(tmp_path) not in response.text


def test_unexpected_exception_returns_generic_500(settings: Settings) -> None:
    app = create_app(settings)
    failing = APIRouter()

    @failing.get("/_test/boom")
    def boom() -> None:
        raise RuntimeError("secret internal detail")

    app.include_router(failing)

    with TestClient(app, raise_server_exceptions=False) as client:
        response = client.get("/_test/boom", headers={"X-Request-ID": "req-500"})

    assert response.status_code == 500
    error = response.json()["error"]
    assert error == {
        "code": "internal_error",
        "message": "An unexpected error occurred.",
        "request_id": "req-500",
    }
    assert "secret internal detail" not in response.text


# ------------------------------------------------------------------ request context
def test_request_id_is_generated_when_absent(client: TestClient) -> None:
    response = client.get("/health")

    assert len(response.headers["X-Request-ID"]) == 32


def test_safe_request_id_is_propagated(client: TestClient) -> None:
    response = client.get("/health", headers={"X-Request-ID": "trace-abc_123"})

    assert response.headers["X-Request-ID"] == "trace-abc_123"


def test_unsafe_request_id_is_replaced(client: TestClient) -> None:
    response = client.get("/health", headers={"X-Request-ID": "x" * 200})

    assert response.headers["X-Request-ID"] != "x" * 200
