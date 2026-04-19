"""WebSocket connection manager with sync→async bridge.

Manages connected clients and broadcasts telemetry data.
Includes a thread-safe enqueue method for the AI pipeline thread
and a background broadcast loop with downsampling.
"""

from __future__ import annotations

import asyncio
import logging
import time

from fastapi import WebSocket

logger = logging.getLogger(__name__)


class ConnectionManager:
    """Manages WebSocket connections and broadcasts telemetry."""

    def __init__(self, downsample_hz: float = 10.0) -> None:
        self._connections: set[WebSocket] = set()
        self._lock = asyncio.Lock()
        self._queue: asyncio.Queue[dict] = asyncio.Queue(maxsize=2)
        self._downsample_interval = 1.0 / downsample_hz if downsample_hz > 0 else 0
        self._last_broadcast_time: float = 0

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
        async with self._lock:
            snapshot = set(self._connections)

        if not snapshot:
            return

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

    def enqueue_from_thread(
        self, data: dict, loop: asyncio.AbstractEventLoop,
    ) -> None:
        """Called from sync AI thread. Thread-safe enqueue to async broadcast."""
        try:
            # Drop old data if full (keep only latest)
            while not self._queue.empty():
                try:
                    self._queue.get_nowait()
                except asyncio.QueueEmpty:
                    break
            loop.call_soon_threadsafe(self._queue.put_nowait, data)
        except Exception:
            pass  # Best-effort — don't crash AI thread

    async def start_broadcast_loop(self) -> None:
        """Background task that consumes the queue and broadcasts."""
        logger.info(
            "Broadcast loop started (interval: %.0fms)",
            self._downsample_interval * 1000,
        )
        while True:
            try:
                data = await self._queue.get()

                # Downsample: skip if too soon since last broadcast
                now = time.monotonic()
                if now - self._last_broadcast_time < self._downsample_interval:
                    continue

                self._last_broadcast_time = now
                await self.broadcast(data)
            except asyncio.CancelledError:
                logger.info("Broadcast loop cancelled")
                break
            except Exception:
                logger.exception("Error in broadcast loop")

    @property
    def client_count(self) -> int:
        """Number of connected clients."""
        return len(self._connections)
