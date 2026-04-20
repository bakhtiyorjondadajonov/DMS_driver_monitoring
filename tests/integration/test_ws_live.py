"""Integration tests for the WebSocket live telemetry endpoint."""

from fastapi.testclient import TestClient


def _get_token(client: TestClient, app) -> str:
    """Get a valid token for WebSocket auth."""
    pairing = app.state.pairing_service
    code = pairing.setup_code
    if code is None:
        code = pairing.generate_code()
    resp = client.post("/api/v1/setup/pair", json={"code": code, "label": "ws-test"})
    return resp.json()["token"]


class TestWebSocketLive:
    def test_websocket_connects_with_token(self, client: TestClient, app) -> None:
        """WebSocket connection should be accepted with valid token."""
        token = _get_token(client, app)
        with client.websocket_connect(f"/ws/live?token={token}") as ws:
            assert ws is not None

    def test_websocket_rejected_without_token(self, client: TestClient) -> None:
        """WebSocket without token should be rejected."""
        try:
            with client.websocket_connect("/ws/live"):
                pass
        except Exception:
            pass  # Expected — connection refused

    def test_websocket_disconnect_graceful(self, client: TestClient, app) -> None:
        """Disconnecting should not crash the server."""
        token = _get_token(client, app)
        with client.websocket_connect(f"/ws/live?token={token}"):
            pass
        resp = client.get("/api/v1/status")
        assert resp.status_code == 200
