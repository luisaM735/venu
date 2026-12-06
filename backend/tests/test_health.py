from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_returns_ok():
    response = client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert "version" in body


def test_health_never_exposes_api_key():
    """NFR-04: the key must never appear in any client-facing response."""
    body = client.get("/api/health").json()
    assert set(body) == {"status", "version", "ai_configured", "retention"}
    assert isinstance(body["ai_configured"], bool)
    assert set(body["retention"]) == {"window_hours", "interval_minutes", "runs_recorded", "last_run"}
