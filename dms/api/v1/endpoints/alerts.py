"""Alert endpoints — list alerts and owner classification responses."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from dms.api.dependencies import get_db, get_event_bus
from dms.api.v1.schemas import AlertClassifyRequest, AlertClassifyResult, EventResponse
from dms.runtime.event_bus import EventBus
from dms.services.alert_service import AlertService

router = APIRouter(prefix="/alerts", tags=["Alerts"])


def _get_service(
    db: Session = Depends(get_db),
    event_bus: EventBus = Depends(get_event_bus),
) -> AlertService:
    return AlertService(db, event_bus=event_bus)


@router.get("", response_model=list[EventResponse], summary="List alerts")
async def list_alerts(
    limit: int = Query(default=50, ge=1, le=200),
    service: AlertService = Depends(_get_service),
):
    """List recent safety and authorization alerts."""
    return service.list_alerts(limit=limit)


@router.get("/{event_id}", response_model=EventResponse, summary="Alert details")
async def get_alert(
    event_id: int,
    service: AlertService = Depends(_get_service),
):
    """Get alert details including thumbnail URL."""
    return service.get_alert(event_id)


@router.post(
    "/{event_id}/classify",
    response_model=AlertClassifyResult,
    summary="Classify alert",
)
async def classify_alert(
    event_id: int,
    body: AlertClassifyRequest,
    service: AlertService = Depends(_get_service),
):
    """Owner responds to an alert: enroll as friend, mark as stranger, or dismiss."""
    return service.classify(event_id, body.action.value, body.name)
