"""Integration tests for the DMS API status endpoints."""

import pytest
from fastapi.testclient import TestClient

from dms.api.app import create_app


@pytest.fixture()
def client():
    """Create a test client with proper lifespan management."""
    app = create_app()
    with TestClient(app) as c:
        yield c


class TestStatusEndpoint:
    def test_status_returns_200(self, client: TestClient) -> None:
        resp = client.get("/api/v1/status")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "running"
        assert "platform" in data
        assert "uptime_s" in data
        assert "version" in data

    def test_version_returns_200(self, client: TestClient) -> None:
        resp = client.get("/api/v1/version")
        assert resp.status_code == 200
        data = resp.json()
        assert "version" in data
        assert "python" in data
        assert "fastapi" in data

    def test_unknown_endpoint_returns_404(self, client: TestClient) -> None:
        resp = client.get("/api/v1/nonexistent")
        assert resp.status_code == 404


class TestCORS:
    def test_cors_headers_for_localhost(self, client: TestClient) -> None:
        resp = client.options(
            "/api/v1/status",
            headers={
                "Origin": "http://localhost:5173",
                "Access-Control-Request-Method": "GET",
            },
        )
        assert resp.headers.get("access-control-allow-origin") == "http://localhost:5173"
