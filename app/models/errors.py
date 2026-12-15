"""Standard error envelope returned by every API error response."""

from typing import Any

from pydantic import BaseModel


class ErrorDetail(BaseModel):
    """Machine-readable error description."""

    code: str
    message: str
    request_id: str | None = None
    details: list[dict[str, Any]] | None = None


class ErrorResponse(BaseModel):
    """Top-level error response body: ``{"error": {...}}``."""

    error: ErrorDetail
