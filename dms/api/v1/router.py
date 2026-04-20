"""V1 API router — mounts all v1 endpoints."""

from fastapi import APIRouter

from dms.api.v1.endpoints import alerts, devices, permits, sessions, status, suggestions, users

v1_router = APIRouter(prefix="/api/v1")
v1_router.include_router(status.router)
v1_router.include_router(users.router)
v1_router.include_router(permits.router)
v1_router.include_router(sessions.router)
v1_router.include_router(alerts.router)
v1_router.include_router(suggestions.router)
v1_router.include_router(devices.router)
