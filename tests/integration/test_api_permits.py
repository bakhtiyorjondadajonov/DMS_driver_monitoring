"""Integration tests for permit endpoints."""

from fastapi.testclient import TestClient


class TestPermitEndpoints:
    def test_list_permits_empty(self, client: TestClient, auth_headers: dict) -> None:
        resp = client.get("/api/v1/permits", headers=auth_headers)
        assert resp.status_code == 200
        assert isinstance(resp.json(), list)

    def test_grant_nonexistent_user(self, client: TestClient, auth_headers: dict) -> None:
        resp = client.post(
            "/api/v1/permits",
            json={"user_id": "nonexistent-user", "duration_label": "24h"},
            headers=auth_headers,
        )
        assert resp.status_code == 404
