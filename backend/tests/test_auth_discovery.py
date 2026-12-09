import time

from fastapi.testclient import TestClient

from app.main import app
from app.modules.auth.router import attempts, lock


def test_unconfigured_oauth_discovery_does_not_offer_a_nonworking_provider(monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, "google_client_id", "")
    client = TestClient(app)
    response = client.get("/api/v1/auth/providers")
    assert response.status_code == 200
    assert response.json() == {"providers": []}
    assert response.headers["cache-control"] == "no-store"


def test_login_rate_limit_preserves_retry_after_header():
    client = TestClient(app)
    with lock:
        previous = attempts.pop("testclient", None)
        attempts["testclient"].extend([time.monotonic()] * 10)
    try:
        response = client.post(
            "/api/v1/auth/login", json={"email": "test@example.org", "password": "unused"}
        )
        assert response.status_code == 429
        assert 1 <= int(response.headers["retry-after"]) <= 60
        assert response.json()["error"]["code"] == "RATE_LIMIT"
    finally:
        with lock:
            attempts.pop("testclient", None)
            if previous is not None:
                attempts["testclient"] = previous
