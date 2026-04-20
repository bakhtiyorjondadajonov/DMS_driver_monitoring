"""Custom exceptions and error response schema for the DMS API."""

from __future__ import annotations

from fastapi import Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel


class ErrorResponse(BaseModel):
    """Standard error response body."""

    error: str
    detail: str
    status_code: int


class DMSError(Exception):
    """Base exception for DMS domain errors."""

    def __init__(self, message: str, status_code: int = 500) -> None:
        self.message = message
        self.status_code = status_code
        super().__init__(message)


class NotFoundError(DMSError):
    def __init__(self, resource: str, resource_id: str) -> None:
        super().__init__(f"{resource} '{resource_id}' not found", status_code=404)


class DMSValidationError(DMSError):
    def __init__(self, message: str) -> None:
        super().__init__(message, status_code=400)


class UnauthorizedError(DMSError):
    def __init__(self, message: str = "Invalid or missing authentication token") -> None:
        super().__init__(message, status_code=401)


async def dms_error_handler(request: Request, exc: DMSError) -> JSONResponse:
    """Handle DMS domain errors."""
    return JSONResponse(
        status_code=exc.status_code,
        content=ErrorResponse(
            error=type(exc).__name__,
            detail=exc.message,
            status_code=exc.status_code,
        ).model_dump(),
    )


async def generic_error_handler(request: Request, exc: Exception) -> JSONResponse:
    """Catch-all for unexpected errors."""
    import logging

    logging.getLogger(__name__).exception("Unhandled error: %s", exc)
    return JSONResponse(
        status_code=500,
        content=ErrorResponse(
            error="InternalServerError",
            detail="An unexpected error occurred",
            status_code=500,
        ).model_dump(),
    )
