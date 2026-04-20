"""/ws/live WebSocket endpoint for live telemetry streaming."""

from __future__ import annotations

import contextlib
import hashlib
import logging

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from starlette.websockets import WebSocketState

logger = logging.getLogger(__name__)

router = APIRouter()


def _validate_ws_token(websocket: WebSocket) -> bool:
    """Validate token from ?token= query param against DB."""
    token = websocket.query_params.get("token")
    if not token:
        return False

    token_hash = hashlib.sha256(token.encode()).hexdigest()

    # Use a fresh DB session for validation
    app = websocket.app
    if not hasattr(app.state, "engine"):
        return False

    from sqlalchemy.orm import Session

    from dms.repositories.token_repository import TokenRepository
    from dms.storage.database import create_session_factory

    factory = create_session_factory(app.state.engine)
    db: Session = factory()
    try:
        repo = TokenRepository(db)
        valid = repo.validate_token(token_hash) is not None
        db.commit()
        return valid
    except Exception:
        db.rollback()
        return False
    finally:
        db.close()


@router.websocket("/ws/live")
async def websocket_live(websocket: WebSocket) -> None:
    """Stream live telemetry to dashboard clients.

    Requires token as query param: /ws/live?token=<bearer_token>
    """
    # Validate token before accepting connection
    if not _validate_ws_token(websocket):
        await websocket.close(code=4001, reason="Invalid or missing token")
        return

    app = websocket.app
    manager = app.state.connection_manager

    await manager.connect(websocket)
    try:
        while True:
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
