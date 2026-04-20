"""Integration tests for session endpoints."""

from fastapi.testclient import TestClient


class TestSessionEndpoints:
    def test_list_sessions_empty(self, client: TestClient, auth_headers: dict) -> None:
        resp = client.get("/api/v1/sessions", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert "items" in data
        assert "total" in data
        assert data["total"] >= 0

    def test_session_not_found(self, client: TestClient, auth_headers: dict) -> None:
        resp = client.get("/api/v1/sessions/nonexistent", headers=auth_headers)
        assert resp.status_code == 404
