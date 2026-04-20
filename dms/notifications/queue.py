"""Retry queue for push notifications with exponential backoff.

Handles the case where the DMS device has no internet — queues
notifications locally and retries with backoff.
"""

from __future__ import annotations

import contextlib
import logging
import queue
import threading
import time
from dataclasses import dataclass, field

from dms.notifications.base import PushNotifier

logger = logging.getLogger(__name__)


@dataclass
class PendingNotification:
    """A notification waiting to be sent."""

    title: str
    body: str
    token: str
    data: dict | None = None
    priority: str = "normal"
    attempts: int = 0
    created_at: float = field(default_factory=time.time)


class NotificationQueue:
    """Thread-safe notification queue with exponential backoff retry."""

    def __init__(
        self,
        notifier: PushNotifier,
        max_size: int = 1000,
        max_attempts: int = 5,
    ) -> None:
        self._notifier = notifier
        self._queue: queue.Queue[PendingNotification] = queue.Queue(maxsize=max_size)
        self._max_attempts = max_attempts
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None

    def enqueue(
        self,
        title: str,
        body: str,
        token: str,
        data: dict | None = None,
        priority: str = "normal",
    ) -> None:
        """Add a notification to the send queue. Thread-safe."""
        pending = PendingNotification(
            title=title, body=body, token=token, data=data, priority=priority,
        )
        try:
            self._queue.put_nowait(pending)
        except queue.Full:
            logger.warning("Notification queue full, dropping oldest")
            with contextlib.suppress(queue.Empty):
                self._queue.get_nowait()
            self._queue.put_nowait(pending)

    def start(self) -> None:
        """Start the background send thread."""
        self._stop_event.clear()
        self._thread = threading.Thread(
            target=self._process_loop, daemon=True, name="notif-queue",
        )
        self._thread.start()
        logger.info("Notification queue started")

    def stop(self) -> None:
        """Stop the queue and drain remaining notifications."""
        self._stop_event.set()
        if self._thread:
            self._thread.join(timeout=5.0)

        # Drain remaining items (best-effort, no retry)
        drained = 0
        while not self._queue.empty():
            with contextlib.suppress(queue.Empty):
                pending = self._queue.get_nowait()
                self._notifier.send(
                    pending.title, pending.body, pending.data,
                    token=pending.token, priority=pending.priority,
                )
                drained += 1
        if drained:
            logger.info("Drained %d notifications on shutdown", drained)

        logger.info("Notification queue stopped")

    def _process_loop(self) -> None:
        """Background thread: send notifications with retry."""
        while not self._stop_event.is_set():
            try:
                pending = self._queue.get(timeout=1.0)
            except queue.Empty:
                continue

            self._send_with_retry(pending)

    def _send_with_retry(self, pending: PendingNotification) -> None:
        """Try sending, retry with interruptible exponential backoff."""
        while pending.attempts < self._max_attempts:
            if self._stop_event.is_set():
                return

            success = self._notifier.send(
                pending.title,
                pending.body,
                pending.data,
                token=pending.token,
                priority=pending.priority,
            )

            if success:
                return

            pending.attempts += 1
            backoff = min(2 ** pending.attempts, 60)

            # Interruptible sleep — returns True if stop requested
            if self._stop_event.wait(timeout=backoff):
                return

        logger.warning(
            "Dropping notification after %d attempts: %s",
            self._max_attempts,
            pending.title,
        )
