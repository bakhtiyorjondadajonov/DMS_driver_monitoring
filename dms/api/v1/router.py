"""V1 API router — mounts all v1 endpoints."""

from fastapi import APIRouter

from dms.api.v1.endpoints import status

v1_router = APIRouter(prefix="/api/v1")
v1_router.include_router(status.router)
