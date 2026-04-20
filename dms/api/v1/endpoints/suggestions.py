"""Active suggestions endpoint."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from dms.api.dependencies import get_event_bus
from dms.api.v1.schemas import SuggestionResponse
from dms.runtime.event_bus import EventBus

router = APIRouter(prefix="/suggestions", tags=["Suggestions"])


@router.get(
    "",
    response_model=list[SuggestionResponse],
    summary="Active suggestions",
)
async def get_suggestions(event_bus: EventBus = Depends(get_event_bus)):
    """Get currently active analytics suggestions.

    Suggestions are computed by the AI pipeline's rule engine.
    For now, returns empty list — suggestions flow via WebSocket telemetry.
    """
    return []
