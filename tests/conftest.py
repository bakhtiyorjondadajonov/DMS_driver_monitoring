"""Shared test fixtures for DMS."""

import pytest

from dms.config import DMSSettings, reset_settings


@pytest.fixture()
def settings() -> DMSSettings:
    """Return a DMSSettings instance with test defaults."""
    return DMSSettings(platform="desktop")


@pytest.fixture(autouse=True)
def _reset_config_singleton() -> None:
    """Reset the config singleton before each test to prevent state leakage."""
    reset_settings()
