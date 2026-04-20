"""Integration tests for permit endpoints."""

import pytest
from fastapi.testclient import TestClient

from dms.api.app import create_app


@pytest.fixture()
def client():
    app = create_app()
    with TestClient(app) as c:
        yield c


class TestPermitEndpoints:
    def test_list_permits_empty(self, client: TestClient) -> None:
        resp = client.get("/api/v1/permits")
        assert resp.status_code == 200
        assert isinstance(resp.json(), list)

    def test_grant_nonexistent_user(self, client: TestClient) -> None:
        resp = client.post("/api/v1/permits", json={
            "user_id": "nonexistent-user",
            "duration_label": "24h",
        })
        assert resp.status_code == 404
