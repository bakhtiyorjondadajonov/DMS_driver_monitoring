"""V1 API router — mounts all v1 endpoints.

Public endpoints (no auth): status, version, setup/pair
Protected endpoints (require Bearer token): everything else
"""

from fastapi import APIRouter, Depends

from dms.api.dependencies import get_current_token
from dms.api.v1.endpoints import (
    alerts,
    devices,
    permits,
    sessions,
    setup,
    status,
    suggestions,
    users,
)

# Public router — no authentication required
v1_router = APIRouter(prefix="/api/v1")
v1_router.include_router(status.router)
v1_router.include_router(setup.router)

# Protected router — all endpoints require a valid Bearer token
protected_router = APIRouter(
    prefix="/api/v1",
    dependencies=[Depends(get_current_token)],
)
protected_router.include_router(users.router)
protected_router.include_router(permits.router)
protected_router.include_router(sessions.router)
protected_router.include_router(alerts.router)
protected_router.include_router(suggestions.router)
protected_router.include_router(devices.router)
