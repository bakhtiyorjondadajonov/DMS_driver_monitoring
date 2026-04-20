"""Notification service — maps events to push notifications.

Subscribes to the event bus and sends notifications when
safety or authorization events occur.
"""

from __future__ import annotations

import logging
import time

from sqlalchemy import delete, select
from sqlalchemy.orm import Session, sessionmaker

from dms.notifications.base import PushNotifier
from dms.notifications.queue import NotificationQueue
from dms.notifications.schemas import NOTIFICATION_TEMPLATES
from dms.storage.models.token import FCMDeviceModel

logger = logging.getLogger(__name__)

_TOKEN_CACHE_TTL_S = 60.0


class NotificationService:
    """Maps events to push notifications and sends them."""

    def __init__(
        self,
        notifier: PushNotifier,
        session_factory: sessionmaker[Session],
        max_attempts: int = 5,
    ) -> None:
        self._queue = NotificationQueue(
            notifier, max_attempts=max_attempts,
        )
        self._session_factory = session_factory
        self._cached_tokens: list[str] = []
        self._cache_updated_at: float = 0.0

    def start(self) -> None:
        self._queue.start()

    def stop(self) -> None:
        self._queue.stop()

    def on_safety_event(self, event_type: str, data: dict) -> None:
        """Event bus callback for safety events."""
        state = data.get("state", "")
        if state not in NOTIFICATION_TEMPLATES:
            return

        template = NOTIFICATION_TEMPLATES[state]
        self._send_to_all_devices(
            title=template["title"],
            body=template["body"],
            priority=template.get("priority", "normal"),
            data={
                "event_type": state,
                **{k: str(v) for k, v in data.items() if k != "_session_id"},
            },
        )

    def on_auth_event(self, event_type: str, data: dict) -> None:
        """Event bus callback for authorization events."""
        state = data.get("state", "")
        if state not in NOTIFICATION_TEMPLATES:
            return

        template = NOTIFICATION_TEMPLATES[state]
        body = template["body"]

        user_name = data.get("user_name")
        if user_name and state == "permit_expired":
            body = f"{user_name}'s driving permit has expired"

        self._send_to_all_devices(
            title=template["title"],
            body=body,
            priority=template.get("priority", "normal"),
            data={
                "event_type": state,
                **{k: str(v) for k, v in data.items()},
            },
        )

    def remove_stale_token(self, token: str) -> None:
        """Remove an expired/invalid FCM token from the database."""
        db = self._session_factory()
        try:
            db.execute(
                delete(FCMDeviceModel).where(FCMDeviceModel.fcm_token == token),
            )
            db.commit()
            self._cache_updated_at = 0.0
            logger.info("Removed stale FCM token: %s...", token[:20])
        except Exception:
            db.rollback()
            logger.exception("Failed to remove stale token")
        finally:
            db.close()

    def _send_to_all_devices(
        self,
        title: str,
        body: str,
        priority: str = "normal",
        data: dict | None = None,
    ) -> None:
        tokens = self._get_cached_tokens()
        if not tokens:
            logger.debug("No registered devices — notification skipped")
            return

        for token in tokens:
            self._queue.enqueue(
                title=title, body=body, token=token,
                data=data, priority=priority,
            )
        logger.info("Queued notification to %d device(s): %s", len(tokens), title)

    def _get_cached_tokens(self) -> list[str]:
        """Get tokens with caching (avoids DB query on every event)."""
        now = time.monotonic()
        if now - self._cache_updated_at > _TOKEN_CACHE_TTL_S:
            self._cached_tokens = self._load_tokens_from_db()
            self._cache_updated_at = now
        return self._cached_tokens

    def _load_tokens_from_db(self) -> list[str]:
        db = self._session_factory()
        try:
            devices = list(db.scalars(select(FCMDeviceModel)).all())
            return [d.fcm_token for d in devices]
        except Exception:
            logger.exception("Failed to load FCM tokens")
            return []
        finally:
            db.close()
