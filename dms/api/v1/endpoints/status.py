"""Status and version endpoints."""

from __future__ import annotations

import sys
import time

import fastapi
from fastapi import APIRouter
from pydantic import BaseModel

from dms import __version__
from dms.config import get_settings

router = APIRouter(tags=["System"])

# Set when the server actually starts (via lifespan), not at import time
_start_time: float | None = None


def set_start_time() -> None:
    """Called by lifespan to mark server start."""
    global _start_time  # noqa: PLW0603
    _start_time = time.monotonic()


class StatusResponse(BaseModel):
    """System status response."""

    status: str
    platform: str
    uptime_s: float
    version: str


class VersionResponse(BaseModel):
    """Version information response."""

    version: str
    python: str
    fastapi: str


@router.get(
    "/status",
    response_model=StatusResponse,
    summary="System health check",
)
async def get_status() -> StatusResponse:
    """Return system health: platform, uptime, version."""
    settings = get_settings()
    return StatusResponse(
        status="running",
        platform=settings.platform,
        uptime_s=round(time.monotonic() - (_start_time or time.monotonic()), 1),
        version=__version__,
    )


@router.get(
    "/version",
    response_model=VersionResponse,
    summary="Application version",
)
async def get_version() -> VersionResponse:
    """Return version information."""
    return VersionResponse(
        version=__version__,
        python=sys.version.split()[0],
        fastapi=fastapi.__version__,
    )
