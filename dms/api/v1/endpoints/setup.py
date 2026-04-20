"""Device pairing setup endpoint — public (no auth required)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session

from dms.api.dependencies import get_db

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


@router.get("/status", summary="Check pairing status")
async def pairing_status(request: Request):
    """Check if a setup code is available (for dashboard pairing screen)."""
    pairing_service = request.app.state.pairing_service
    code = pairing_service.setup_code
    return {
        "pairing_required": code is not None,
        "code_available": code is not None,
    }
