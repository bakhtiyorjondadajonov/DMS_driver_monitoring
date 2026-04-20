"""Integration tests for user endpoints."""

from fastapi.testclient import TestClient


class TestUserEndpoints:
    def test_list_users_empty(self, client: TestClient, auth_headers: dict) -> None:
        resp = client.get("/api/v1/users", headers=auth_headers)
        assert resp.status_code == 200
        assert isinstance(resp.json(), list)

    def test_user_not_found(self, client: TestClient, auth_headers: dict) -> None:
        resp = client.get("/api/v1/users/nonexistent", headers=auth_headers)
        assert resp.status_code == 404

    def test_privacy_wipe(self, client: TestClient, auth_headers: dict) -> None:
        resp = client.delete("/api/v1/users", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert "deleted" in data
