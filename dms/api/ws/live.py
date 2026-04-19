"""/ws/live WebSocket endpoint for live telemetry streaming."""

from __future__ import annotations

import contextlib
import logging

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from starlette.websockets import WebSocketState

logger = logging.getLogger(__name__)

router = APIRouter()


@router.websocket("/ws/live")
async def websocket_live(websocket: WebSocket) -> None:
    """Stream live telemetry to dashboard clients.

    Clients connect and receive JSON telemetry at the configured
    downsample rate (default 10 Hz). No messages from client expected.
    """
    app = websocket.app
    manager = app.state.connection_manager

    await manager.connect(websocket)
    try:
        while True:
            # Keep connection alive by waiting for client messages
            # (client doesn't need to send anything, but we need to
            # detect disconnection)
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
    except Exception:
        logger.debug("WebSocket error", exc_info=True)
    finally:
        await manager.disconnect(websocket)
        if websocket.client_state == WebSocketState.CONNECTED:
            with contextlib.suppress(Exception):
                await websocket.close()
