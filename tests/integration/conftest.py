"""Shared fixtures for integration tests."""

import pytest
from fastapi.testclient import TestClient

from dms.api.app import create_app


@pytest.fixture()
def app():
    """Create a fresh app instance."""
    return create_app()


@pytest.fixture()
def client(app):
    """Test client with lifespan."""
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def auth_headers(client, app):
    """Get auth headers with a valid Bearer token."""
    pairing = app.state.pairing_service
    code = pairing.setup_code
    if code is None:
        code = pairing.generate_code()

    resp = client.post("/api/v1/setup/pair", json={"code": code, "label": "test"})
    token = resp.json()["token"]
    return {"Authorization": f"Bearer {token}"}
