"""Notification templates for push notifications."""

from __future__ import annotations

# Event type → notification template mapping
NOTIFICATION_TEMPLATES: dict[str, dict] = {
    # Safety events
    "microsleep": {
        "title": "Microsleep Detected",
        "body": "Driver microsleep detected — immediate attention required",
        "priority": "high",
    },
    "drowsy": {
        "title": "Drowsiness Alert",
        "body": "Driver showing drowsiness signs",
        "priority": "high",
    },
    # Auth events
    "unknown": {
        "title": "Unknown Driver Detected",
        "body": "An unrecognized person is driving your vehicle",
        "priority": "high",
    },
    "spoof_suspected": {
        "title": "Spoofing Attempt",
        "body": "Possible identity spoofing attempt detected",
        "priority": "high",
    },
    "permit_expired": {
        "title": "Permit Expired",
        "body": "A driver's permit has expired",
        "priority": "normal",
    },
    "occluded_unverified": {
        "title": "Driver Unverified",
        "body": "Unable to verify driver identity — sunglasses or occlusion",
        "priority": "normal",
    },
}
