"""FCM device registration endpoints (Phase 2.5 placeholder)."""

from __future__ import annotations

import time
import uuid

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from dms.api.dependencies import get_db
from dms.api.exceptions import NotFoundError
from dms.api.v1.schemas import DeviceRegisterRequest, DeviceResponse
from dms.storage.models.token import FCMDeviceModel

router = APIRouter(prefix="/devices", tags=["Devices"])


@router.post(
    "/register",
    response_model=DeviceResponse,
    status_code=201,
    summary="Register FCM device",
)
async def register_device(
    body: DeviceRegisterRequest,
    db: Session = Depends(get_db),
):
    """Register a device for push notifications. Updates if token already exists."""
    # Check for duplicate token
    existing = db.scalars(
        select(FCMDeviceModel).where(FCMDeviceModel.fcm_token == body.fcm_token),
    ).first()

    if existing:
        existing.label = body.label or existing.label
        existing.last_seen_at = time.time()
        db.flush()
        return existing

    device = FCMDeviceModel(
        device_id=str(uuid.uuid4()),
        fcm_token=body.fcm_token,
        label=body.label,
        registered_at=time.time(),
    )
    db.add(device)
    db.flush()
    return device


@router.delete("/{device_id}", status_code=204, summary="Remove device")
async def remove_device(device_id: str, db: Session = Depends(get_db)):
    """Remove a registered device."""
    device = db.get(FCMDeviceModel, device_id)
    if not device:
        raise NotFoundError("Device", device_id)
    db.delete(device)
