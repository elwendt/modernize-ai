"""Map exceptions to the standard JSON error envelope.

Every error response has the shape ``{"error": {"code", "message", "request_id",
"details"}}``. Unexpected exceptions are logged with a traceback but only a
generic message is returned to the client.
"""

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.errors import DataSourceUnavailableError, NotFoundError
from app.models.errors import ErrorDetail, ErrorResponse

logger = logging.getLogger(__name__)

_HTTP_STATUS_CODES = {
    400: "bad_request",
    401: "unauthorized",
    403: "forbidden",
    404: "not_found",
    405: "method_not_allowed",
    413: "payload_too_large",
    429: "too_many_requests",
}


def _error_response(
    request: Request,
    status_code: int,
    code: str,
    message: str,
    details: list[dict] | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    body = ErrorResponse(
        error=ErrorDetail(
            code=code,
            message=message,
            request_id=getattr(request.state, "request_id", None),
            details=details,
        )
    )
    return JSONResponse(
        status_code=status_code,
        content=body.model_dump(exclude_none=True),
        headers=headers,
    )


async def handle_http_exception(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    code = _HTTP_STATUS_CODES.get(exc.status_code, "http_error")
    message = exc.detail if isinstance(exc.detail, str) else "HTTP error."
    return _error_response(request, exc.status_code, code, message, headers=exc.headers)


async def handle_validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
    # Return only location, message and type: never echo raw input values back.
    details = [
        {"loc": list(error.get("loc", ())), "msg": error.get("msg"), "type": error.get("type")}
        for error in exc.errors()
    ]
    return _error_response(request, 422, "validation_error", "Request validation failed.", details)


async def handle_not_found(request: Request, exc: NotFoundError) -> JSONResponse:
    return _error_response(request, 404, "not_found", str(exc))


async def handle_data_source_unavailable(
    request: Request, exc: DataSourceUnavailableError
) -> JSONResponse:
    logger.warning("Data source unavailable: %s", exc, exc_info=exc.__cause__ is not None)
    return _error_response(
        request, 503, "data_source_unavailable", "A required data source is unavailable."
    )


async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
    logger.error("Unhandled exception", exc_info=exc)
    return _error_response(request, 500, "internal_error", "An unexpected error occurred.")


def register_exception_handlers(app: FastAPI) -> None:
    """Attach all exception handlers to ``app``."""
    app.add_exception_handler(StarletteHTTPException, handle_http_exception)
    app.add_exception_handler(RequestValidationError, handle_validation_error)
    app.add_exception_handler(NotFoundError, handle_not_found)
    app.add_exception_handler(DataSourceUnavailableError, handle_data_source_unavailable)
    app.add_exception_handler(Exception, handle_unexpected_error)
