"""Integration tests for session endpoints."""

import pytest
from fastapi.testclient import TestClient

from dms.api.app import create_app


@pytest.fixture()
def client():
    app = create_app()
    with TestClient(app) as c:
        yield c


class TestSessionEndpoints:
    def test_list_sessions_empty(self, client: TestClient) -> None:
        resp = client.get("/api/v1/sessions")
        assert resp.status_code == 200
        data = resp.json()
        assert "items" in data
        assert "total" in data
        assert data["total"] >= 0

    def test_session_not_found(self, client: TestClient) -> None:
        resp = client.get("/api/v1/sessions/nonexistent")
        assert resp.status_code == 404
