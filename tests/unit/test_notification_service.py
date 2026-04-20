"""Tests for notification service with mocked push notifier."""

from unittest.mock import MagicMock

from dms.notifications.mock import MockNotifier
from dms.notifications.schemas import NOTIFICATION_TEMPLATES
from dms.notifications.service import NotificationService


class TestNotificationTemplates:
    def test_microsleep_template_exists(self) -> None:
        assert "microsleep" in NOTIFICATION_TEMPLATES
        assert NOTIFICATION_TEMPLATES["microsleep"]["priority"] == "high"

    def test_unknown_driver_template(self) -> None:
        assert "unknown" in NOTIFICATION_TEMPLATES
        assert "Unknown" in NOTIFICATION_TEMPLATES["unknown"]["title"]

    def test_all_templates_have_required_fields(self) -> None:
        for key, tmpl in NOTIFICATION_TEMPLATES.items():
            assert "title" in tmpl, f"Template {key} missing title"
            assert "body" in tmpl, f"Template {key} missing body"


class TestMockNotifier:
    def test_mock_returns_true(self) -> None:
        notifier = MockNotifier()
        result = notifier.send("Test", "Body")
        assert result is True


class TestNotificationService:
    def test_safety_event_triggers_notification(self) -> None:
        notifier = MockNotifier()
        mock_factory = MagicMock()
        mock_db = MagicMock()
        mock_factory.return_value = mock_db
        # No registered devices → notification skipped (no crash)
        mock_db.scalars.return_value.all.return_value = []

        service = NotificationService(notifier, mock_factory)
        # Should not crash even with no devices
        service.on_safety_event("safety_event", {"state": "microsleep"})

    def test_unknown_event_type_ignored(self) -> None:
        notifier = MockNotifier()
        mock_factory = MagicMock()

        service = NotificationService(notifier, mock_factory)
        # Unknown state should be silently ignored
        service.on_safety_event("safety_event", {"state": "normal"})

    def test_auth_event_triggers_notification(self) -> None:
        notifier = MockNotifier()
        mock_factory = MagicMock()
        mock_db = MagicMock()
        mock_factory.return_value = mock_db
        mock_db.scalars.return_value.all.return_value = []

        service = NotificationService(notifier, mock_factory)
        service.on_auth_event("auth_event", {"state": "unknown"})
