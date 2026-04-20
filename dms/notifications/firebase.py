"""Firebase Cloud Messaging push notification implementation.

This is the ONLY file allowed to import firebase_admin (HAL isolation).
Uses FCM v1 API via firebase-admin SDK 7.x.
"""

from __future__ import annotations

import logging
from pathlib import Path

import firebase_admin
from firebase_admin import credentials, messaging

from dms.notifications.base import PushNotifier

logger = logging.getLogger(__name__)


class FirebaseNotifier(PushNotifier):
    """Sends push notifications via Firebase Cloud Messaging v1 API."""

    def __init__(self, credentials_path: str, ttl_seconds: int = 3600) -> None:
        self._ttl = ttl_seconds
        self._initialized = False

        path = Path(credentials_path)
        if not path.is_file():
            logger.warning(
                "Firebase credentials not found at %s — notifications disabled",
                credentials_path,
            )
            return

        try:
            # Check if already initialized (hot reload, tests)
            try:
                firebase_admin.get_app()
                self._initialized = True
                logger.info("Firebase already initialized")
            except ValueError:
                cred = credentials.Certificate(str(path))
                firebase_admin.initialize_app(cred)
                self._initialized = True
                logger.info("Firebase initialized from %s", credentials_path)
        except Exception:
            logger.exception("Failed to initialize Firebase")

    def send(
        self,
        title: str,
        body: str,
        data: dict | None = None,
        *,
        token: str | None = None,
        priority: str = "normal",
    ) -> bool:
        """Send a push notification to a specific device.

        Args:
            title: Notification title.
            body: Notification body.
            data: Optional data payload.
            token: FCM device token.
            priority: "normal" or "high".

        Returns:
            True if sent successfully.
        """
        if not self._initialized:
            logger.debug("Firebase not initialized, skipping notification")
            return False

        if not token:
            logger.warning("No device token provided")
            return False

        # Convert data values to strings (FCM requirement)
        str_data = {k: str(v) for k, v in (data or {}).items()}

        message = messaging.Message(
            notification=messaging.Notification(title=title, body=body),
            data=str_data,
            token=token,
            android=messaging.AndroidConfig(
                priority=priority,
                ttl=self._ttl,
            ),
        )

        try:
            response = messaging.send(message)
            logger.info("Push sent: %s → %s", title, response)
            return True
        except messaging.UnregisteredError:
            logger.warning("FCM token expired/unregistered: %s...", token[:20])
            return False
        except messaging.QuotaExceededError:
            logger.warning("FCM quota exceeded — will retry")
            return False
        except Exception:
            logger.exception("FCM send failed")
            return False
