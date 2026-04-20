"""Permit management endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from dms.api.dependencies import get_db
from dms.api.v1.schemas import PermitCreateRequest, PermitResponse
from dms.services.permit_service import PermitService

router = APIRouter(prefix="/permits", tags=["Permits"])


def _get_service(db: Session = Depends(get_db)) -> PermitService:
    return PermitService(db)


@router.get("", response_model=list[PermitResponse], summary="List permits")
async def list_permits(service: PermitService = Depends(_get_service)):
    """List all permits (active and expired)."""
    return service.list_permits()


@router.post("", response_model=PermitResponse, status_code=201, summary="Grant permit")
async def grant_permit(
    body: PermitCreateRequest,
    service: PermitService = Depends(_get_service),
):
    """Grant a new time-limited driving permit."""
    return service.grant(body.user_id, body.duration_label, body.granted_by)


@router.delete("/{permit_id}", summary="Revoke permit")
async def revoke_permit(
    permit_id: str,
    service: PermitService = Depends(_get_service),
):
    """Revoke an active permit."""
    return service.revoke(permit_id)
