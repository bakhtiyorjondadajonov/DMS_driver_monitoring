"""Abstract base class for push notifications."""

from __future__ import annotations

from abc import ABC, abstractmethod


class PushNotifier(ABC):
    """Abstract push notification sender."""

    @abstractmethod
    def send(
        self,
        title: str,
        body: str,
        data: dict | None = None,
        *,
        token: str | None = None,
        priority: str = "normal",
    ) -> bool:
        """Send a push notification.

        Args:
            title: Notification title.
            body: Notification body text.
            data: Optional key-value payload.
            token: Target device token.
            priority: "normal" or "high".

        Returns:
            True if sent successfully.
        """
        ...
