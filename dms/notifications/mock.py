"""Mock push notifier that logs to stdout. Used in dev and CI."""

from __future__ import annotations

import logging

from dms.notifications.base import PushNotifier

logger = logging.getLogger(__name__)


class MockNotifier(PushNotifier):
    """Logs notifications instead of sending them."""

    def send(self, title: str, body: str, data: dict | None = None) -> bool:
        logger.info("[MOCK PUSH] %s: %s | data=%s", title, body, data)
        return True
