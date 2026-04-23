"""Device pairing setup endpoint — public (no auth required)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session

from dms.api.dependencies import get_db
from dms.repositories.user_repository import UserRepository

router = APIRouter(prefix="/setup", tags=["Setup"])


class PairRequest(BaseModel):
    """Request to exchange setup code for a token."""

    code: str
    label: str | None = None


class PairResponse(BaseModel):
    """Response with issued token."""

    token: str
    token_id: str


@router.post("/pair", response_model=PairResponse, summary="Exchange setup code for token")
async def pair_device(
    body: PairRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    """Exchange the setup code for a long-lived bearer token.

    The setup code is printed to the server console on first boot.
    """
    pairing_service = request.app.state.pairing_service
    result = pairing_service.exchange_code(body.code, db, body.label)
    return PairResponse(**result)


@router.get("/status", summary="Check setup status")
async def setup_status(request: Request, db: Session = Depends(get_db)):
    """Check pairing, enrollment, and pipeline status."""
    pairing_service = request.app.state.pairing_service
    code = pairing_service.setup_code
    pipeline_runner = request.app.state.pipeline_runner
    has_users = UserRepository(db).has_any_users()
    pairing_required = code is not None
    return {
        "pairing_required": pairing_required,
        "code_available": code is not None,
        "has_enrolled_users": has_users,
        "pipeline_running": pipeline_runner.is_running,
        "onboarding_complete": (not pairing_required) and has_users,
    }
