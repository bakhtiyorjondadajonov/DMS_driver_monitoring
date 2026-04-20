"""Integration tests for device pairing authentication."""

from fastapi.testclient import TestClient


def _get_token(client: TestClient, app) -> str:
    """Helper: exchange setup code for token."""
    pairing = app.state.pairing_service
    code = pairing.setup_code
    if code is None:
        code = pairing.generate_code()
    resp = client.post("/api/v1/setup/pair", json={"code": code, "label": "test"})
    assert resp.status_code == 200
    return resp.json()["token"]


class TestPairingFlow:
    def test_pairing_status(self, client: TestClient) -> None:
        resp = client.get("/api/v1/setup/status")
        assert resp.status_code == 200
        assert "pairing_required" in resp.json()

    def test_pair_with_valid_code(self, client: TestClient, app) -> None:
        token = _get_token(client, app)
        assert token is not None
        assert len(token) > 20

    def test_pair_with_invalid_code(self, client: TestClient) -> None:
        resp = client.post("/api/v1/setup/pair", json={"code": "WRONGCODE"})
        assert resp.status_code == 400


class TestProtectedEndpoints:
    def test_protected_without_token_returns_401(self, client: TestClient) -> None:
        resp = client.get("/api/v1/users")
        assert resp.status_code == 401

    def test_protected_with_valid_token(self, client: TestClient, app) -> None:
        token = _get_token(client, app)
        resp = client.get(
            "/api/v1/users",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 200

    def test_protected_with_invalid_token(self, client: TestClient) -> None:
        resp = client.get(
            "/api/v1/users",
            headers={"Authorization": "Bearer invalid_token_here"},
        )
        assert resp.status_code == 401


class TestPublicEndpoints:
    def test_status_without_token(self, client: TestClient) -> None:
        assert client.get("/api/v1/status").status_code == 200

    def test_version_without_token(self, client: TestClient) -> None:
        assert client.get("/api/v1/version").status_code == 200
