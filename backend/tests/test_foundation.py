import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.core.config import Settings
from app.main import app
from app.modules.auth.service import hasher, verify


def test_passwords_and_database_constraint():
    encoded = hasher.hash("a-long-test-password")
    assert verify("a-long-test-password", encoded)
    assert not verify("wrong", encoded)
    with pytest.raises(ValidationError):
        Settings(database_url="sqlite:///forbidden")
    with pytest.raises(ValidationError):
        Settings(environment="production", jwt_secret="short")


def test_health_and_errors():
    client = TestClient(app)
    assert client.get("/api/v1/health").json() == {"status": "ok"}
    assert client.get("/api/v1/missing").json()["error"]["code"] == "NOT_FOUND"
    assert client.post("/api/v1/auth/login", json={}).status_code == 422
    assert client.post("/api/v1/auth/login", headers={"Origin": "https://attacker.test"}).status_code == 403
