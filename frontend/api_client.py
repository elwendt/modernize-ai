"""HTTP client for the ModernizeAI backend API.

The frontend talks to the backend only through this client (no direct database or
business-logic access). Network and protocol failures are converted into
:class:`BackendError` so pages can degrade gracefully.
"""

import logging
from dataclasses import dataclass
from typing import Any, Self

import httpx

logger = logging.getLogger(__name__)


class BackendError(Exception):
    """The backend could not be reached or returned an unusable response."""


@dataclass(frozen=True)
class BackendStatus:
    """Summary of backend availability for display."""

    reachable: bool
    healthy: bool
    service: str | None = None
    version: str | None = None
    error: str | None = None


class ModernizeApiClient:
    """Thin, synchronous wrapper around the backend REST API."""

    def __init__(self, http_client: httpx.Client) -> None:
        self._http = http_client

    @classmethod
    def from_base_url(cls, base_url: str, timeout_seconds: float = 5.0) -> Self:
        """Create a client with its own connection pool."""
        return cls(httpx.Client(base_url=base_url, timeout=timeout_seconds))

    def close(self) -> None:
        self._http.close()

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.close()

    def _get_json(self, path: str) -> dict[str, Any]:
        try:
            response = self._http.get(path)
            response.raise_for_status()
            payload = response.json()
        except httpx.HTTPStatusError as exc:
            raise BackendError(
                f"Backend returned HTTP {exc.response.status_code} for {path}."
            ) from exc
        except httpx.TimeoutException as exc:
            raise BackendError(f"Backend request to {path} timed out.") from exc
        except httpx.RequestError as exc:
            raise BackendError(f"Backend is unreachable ({type(exc).__name__}).") from exc
        except ValueError as exc:
            raise BackendError(f"Backend returned invalid JSON for {path}.") from exc
        if not isinstance(payload, dict):
            raise BackendError(f"Backend returned an unexpected payload for {path}.")
        return payload

    def get_health(self) -> dict[str, Any]:
        return self._get_json("/health")

    def get_version(self) -> str:
        version = self._get_json("/version").get("version")
        if not isinstance(version, str):
            raise BackendError("Backend version response is missing 'version'.")
        return version

    def get_analytics_snapshot(self) -> dict[str, Any]:
        return self._get_json("/api/v1/analytics/snapshot")

    def get_status(self) -> BackendStatus:
        """Return backend availability without raising."""
        try:
            health = self.get_health()
            version = self.get_version()
        except BackendError as exc:
            logger.warning("Backend status check failed: %s", exc)
            return BackendStatus(reachable=False, healthy=False, error=str(exc))
        return BackendStatus(
            reachable=True,
            healthy=health.get("status") == "healthy",
            service=health.get("service"),
            version=version,
        )
