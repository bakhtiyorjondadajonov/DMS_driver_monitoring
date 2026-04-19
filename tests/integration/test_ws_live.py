"""Integration tests for the WebSocket live telemetry endpoint."""

import pytest
from fastapi.testclient import TestClient

from dms.api.app import create_app


@pytest.fixture()
def client():
    """Create a test client with proper lifespan."""
    app = create_app()
    with TestClient(app) as c:
        yield c


class TestWebSocketLive:
    def test_websocket_connects(self, client: TestClient) -> None:
        """WebSocket connection should be accepted."""
        with client.websocket_connect("/ws/live") as ws:
            # Connection accepted — just verify no crash
            assert ws is not None

    def test_websocket_disconnect_graceful(self, client: TestClient) -> None:
        """Disconnecting should not crash the server."""
        with client.websocket_connect("/ws/live"):
            pass  # Disconnect on context exit
        # Server should still be alive
        resp = client.get("/api/v1/status")
        assert resp.status_code == 200
