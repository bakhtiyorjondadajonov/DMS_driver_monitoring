"""WebSocket connection manager for live telemetry broadcasting.

Foundation for Phase 2.2 — manages connected clients and broadcasts
telemetry data to all of them.
"""

from __future__ import annotations

import asyncio
import logging

from fastapi import WebSocket

logger = logging.getLogger(__name__)


class ConnectionManager:
    """Manages WebSocket connections and broadcasts messages."""

    def __init__(self) -> None:
        self._connections: set[WebSocket] = set()
        self._lock = asyncio.Lock()

    async def connect(self, websocket: WebSocket) -> None:
        """Accept and register a WebSocket connection."""
        await websocket.accept()
        async with self._lock:
            self._connections.add(websocket)
        logger.info("WebSocket connected. Total: %d", len(self._connections))

    async def disconnect(self, websocket: WebSocket) -> None:
        """Remove a WebSocket connection."""
        async with self._lock:
            self._connections.discard(websocket)
        logger.info("WebSocket disconnected. Total: %d", len(self._connections))

    async def broadcast(self, data: dict) -> None:
        """Send data to all connected clients. Drops dead connections."""
        # Snapshot under lock, release before sending (avoid head-of-line blocking)
        async with self._lock:
            snapshot = set(self._connections)

        dead: list[WebSocket] = []
        for ws in snapshot:
            try:
                await asyncio.wait_for(ws.send_json(data), timeout=0.5)
            except Exception:
                dead.append(ws)

        if dead:
            async with self._lock:
                for ws in dead:
                    self._connections.discard(ws)

    @property
    def client_count(self) -> int:
        """Number of connected clients."""
        return len(self._connections)
