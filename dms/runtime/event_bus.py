"""Thread-safe in-process pub/sub event bus.

Decouples the AI pipeline (publisher) from the API layer (consumer).
All events flow through this bus — telemetry, safety alerts, auth events,
suggestions. WebSocket hub and SQLite writer are both consumers.
"""

from __future__ import annotations

import logging
import threading
from collections import defaultdict
from collections.abc import Callable
from typing import Any

logger = logging.getLogger(__name__)

EventHandler = Callable[[str, Any], None]


class EventBus:
    """Thread-safe publish/subscribe event bus.

    Publishers (AI modules) don't know about consumers (WS hub, DB writer).
    Each handler runs in the publisher's thread with error isolation.
    """

    def __init__(self) -> None:
        self._handlers: dict[str, list[EventHandler]] = defaultdict(list)
        self._lock = threading.Lock()

    def subscribe(self, event_type: str, handler: EventHandler) -> None:
        """Register a handler for an event type."""
        with self._lock:
            self._handlers[event_type].append(handler)
            logger.debug("Subscribed to '%s': %s", event_type, handler.__name__)

    def unsubscribe(self, event_type: str, handler: EventHandler) -> None:
        """Remove a handler for an event type."""
        with self._lock:
            handlers = self._handlers.get(event_type, [])
            if handler in handlers:
                handlers.remove(handler)

    def publish(self, event_type: str, data: Any = None) -> None:
        """Publish an event to all subscribed handlers.

        Each handler is called in the publisher's thread.
        Errors in one handler don't affect others.
        """
        with self._lock:
            handlers = list(self._handlers.get(event_type, []))

        for handler in handlers:
            try:
                handler(event_type, data)
            except Exception:
                logger.exception(
                    "Error in event handler %s for '%s'",
                    handler.__name__,
                    event_type,
                )

    def clear(self) -> None:
        """Remove all handlers."""
        with self._lock:
            self._handlers.clear()
