"""Integration tests for user endpoints."""

import pytest
from fastapi.testclient import TestClient

from dms.api.app import create_app


@pytest.fixture()
def client():
    app = create_app()
    with TestClient(app) as c:
        yield c


class TestUserEndpoints:
    def test_list_users_empty(self, client: TestClient) -> None:
        resp = client.get("/api/v1/users")
        assert resp.status_code == 200
        assert isinstance(resp.json(), list)

    def test_user_not_found(self, client: TestClient) -> None:
        resp = client.get("/api/v1/users/nonexistent")
        assert resp.status_code == 404

    def test_privacy_wipe(self, client: TestClient) -> None:
        resp = client.delete("/api/v1/users")
        assert resp.status_code == 200
        data = resp.json()
        assert "deleted" in data
