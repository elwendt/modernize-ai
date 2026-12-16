"""Unit tests for the frontend API client using mocked HTTP transports."""

from collections.abc import Callable

import httpx
import pytest

from frontend.api_client import BackendError, ModernizeApiClient

Handler = Callable[[httpx.Request], httpx.Response]


def _client(handler: Handler) -> ModernizeApiClient:
    transport = httpx.MockTransport(handler)
    return ModernizeApiClient(httpx.Client(base_url="http://backend:8000", transport=transport))


def _healthy_backend(request: httpx.Request) -> httpx.Response:
    routes = {
        "/health": {"status": "healthy", "service": "modernize-ai"},
        "/version": {"version": "0.1.0"},
    }
    if request.url.path in routes:
        return httpx.Response(200, json=routes[request.url.path])
    return httpx.Response(404, json={"error": {"code": "not_found", "message": "Not Found"}})


def test_get_status_reports_healthy_backend() -> None:
    with _client(_healthy_backend) as client:
        status = client.get_status()

    assert status.reachable is True
    assert status.healthy is True
    assert status.version == "0.1.0"
    assert status.service == "modernize-ai"
    assert status.error is None


def test_get_status_handles_connection_failure() -> None:
    def refuse(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused", request=request)

    with _client(refuse) as client:
        status = client.get_status()

    assert status.reachable is False
    assert status.healthy is False
    assert "unreachable" in (status.error or "")


def test_get_status_handles_timeout() -> None:
    def slow(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timed out", request=request)

    with _client(slow) as client:
        status = client.get_status()

    assert status.reachable is False
    assert "timed out" in (status.error or "")


def test_server_error_raises_backend_error() -> None:
    with (
        _client(lambda request: httpx.Response(503)) as client,
        pytest.raises(BackendError, match="HTTP 503"),
    ):
        client.get_health()


def test_invalid_json_raises_backend_error() -> None:
    with (
        _client(lambda request: httpx.Response(200, text="<html>")) as client,
        pytest.raises(BackendError, match="invalid JSON"),
    ):
        client.get_health()


def test_non_object_payload_raises_backend_error() -> None:
    with (
        _client(lambda request: httpx.Response(200, json=[1, 2])) as client,
        pytest.raises(BackendError, match="unexpected payload"),
    ):
        client.get_health()


def test_missing_version_field_raises_backend_error() -> None:
    with (
        _client(lambda request: httpx.Response(200, json={})) as client,
        pytest.raises(BackendError, match="version"),
    ):
        client.get_version()
