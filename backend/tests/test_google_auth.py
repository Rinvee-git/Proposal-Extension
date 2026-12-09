"""Institutional OAuth security regressions; all external responses are synthetic."""

import base64
import hashlib
import json
import logging
from datetime import UTC, datetime, timedelta
from urllib.parse import parse_qs, urlsplit

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from pydantic import SecretStr
from sqlalchemy import func, select

from app.core.config import settings
from app.core.db import SessionLocal
from app.models import AuditLog, OAuthLoginState, User
from app.modules.auth import oauth
from app.modules.auth.service import DUMMY_HASH


@pytest.fixture(scope="module")
def signing_key():
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


@pytest.fixture
def google(mysql, monkeypatch, signing_key):
    for key, value in {
        "google_client_id": "test-client",
        "google_client_secret": SecretStr("test-secret"),
        "google_redirect_uri": "http://localhost:8107/auth/google/callback",
        "google_workspace_domain": "school.edu",
        "hrmis_api_url": "https://hrmis.test/employee/getOne",
        "hrmis_api_token": SecretStr("hrmis-test-token"),
        "cookie_secure": False,
    }.items():
        monkeypatch.setattr(settings, key, value)
    monkeypatch.setattr(oauth, "_key_cache", (0, []))
    mysql.base_url = "http://localhost:8107"
    mysql.cookies.clear()
    jwk = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(signing_key.public_key()))
    jwk["kid"] = "test-key"
    control = {
        "claims": {},
        "employee": None,
        "api_status": 200,
        "upstream_status": 200,
        "calls": [],
        "nonce": "",
    }

    def upstream(request):
        control["calls"].append(str(request.url))
        if str(request.url) == oauth.TOKEN_URL:
            fields = parse_qs(request.content.decode())
            assert fields["client_secret"] == ["test-secret"]
            challenge = (
                base64.urlsafe_b64encode(
                    hashlib.sha256(fields["code_verifier"][0].encode()).digest()
                )
                .rstrip(b"=")
                .decode()
            )
            assert challenge == control["challenge"]
            assert fields["redirect_uri"] == [settings.google_redirect_uri]
            now = datetime.now(UTC)
            claims = {
                "iss": "https://accounts.google.com",
                "aud": "test-client",
                "sub": "stable-google-subject",
                "iat": now,
                "exp": now + timedelta(minutes=5),
                "nonce": control["nonce"],
                "email": "staff@school.edu",
                "email_verified": True,
                "hd": "school.edu",
            }
            claims.update(control["claims"])
            return httpx.Response(
                200,
                json={
                    "id_token": jwt.encode(
                        claims, signing_key, algorithm="RS256", headers={"kid": "test-key"}
                    )
                },
            )
        if str(request.url) == oauth.JWKS_URL:
            return httpx.Response(200, json={"keys": [jwk]})
        assert str(request.url) == settings.hrmis_api_url
        assert request.method == "POST"
        assert request.headers["authorization"] == "Bearer hrmis-test-token"
        email = json.loads(request.content)["email"]
        employee = (
            control["employee"]
            if control["employee"] is not None
            else {"EmailAddress": email, "isActive": "Yes"}
        )
        return httpx.Response(
            control["upstream_status"], json={"status": control["api_status"], "data": employee}
        )

    monkeypatch.setattr(
        oauth, "http_client", lambda: httpx.Client(transport=httpx.MockTransport(upstream))
    )

    def begin():
        response = mysql.get("/api/v1/auth/google/start", follow_redirects=False)
        assert response.status_code == 302
        query = parse_qs(urlsplit(response.headers["location"]).query)
        control["nonce"] = query["nonce"][0]
        control["challenge"] = query["code_challenge"][0]
        control["state"] = query["state"][0]
        assert query["code_challenge_method"] == ["S256"]
        assert query["scope"] == ["openid email"]
        assert query["hd"] == ["school.edu"]
        cookie = response.headers["set-cookie"].lower()
        assert "httponly" in cookie and "samesite=lax" in cookie
        return response

    def finish(**params):
        return mysql.get(
            "/auth/google/callback",
            params={"state": control["state"], "code": "test-code", **params},
            follow_redirects=False,
        )

    return mysql, control, begin, finish


def test_google_provisions_author_and_replay_is_rejected(google):
    client, control, begin, finish = google
    assert (
        client.get("/api/v1/auth/providers").json()["providers"][0]["authorization_url"]
        == "/api/v1/auth/google/start"
    )
    begin()
    response = finish()
    assert response.headers["location"] == "/projects"
    assert response.headers["referrer-policy"] == "no-referrer"
    assert response.headers["cache-control"] == "no-store"
    assert "httponly" in response.headers["set-cookie"].lower()
    assert "samesite=strict" in response.headers.get_list("set-cookie")[-1].lower()
    assert client.get("/api/v1/auth/me").json()["role"] == "author"
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == "staff@school.edu"))
        assert user.google_subject == "stable-google-subject"
        assert db.scalar(select(func.count()).select_from(OAuthLoginState)) == 0
        assert (
            db.scalar(select(AuditLog.action).where(AuditLog.user_id == user.id))
            == "auth.google.provision"
        )
    calls = len(control["calls"])
    assert finish().headers["location"] == "/login?oauth_error=oauth_state"
    assert len(control["calls"]) == calls
    raw_session = client.cookies.get("access_token")
    assert client.post("/api/v1/auth/logout").status_code == 200
    assert (
        client.get(
            "/api/v1/auth/me", headers={"Authorization": "Bearer " + raw_session}
        ).status_code
        == 401
    )


def test_existing_role_is_preserved_and_disabled_users_stay_disabled(google):
    client, control, begin, finish = google
    with SessionLocal.begin() as db:
        db.add(User(email="staff@school.edu", password_hash=DUMMY_HASH, role="reviewer"))
    begin()
    assert finish().headers["location"] == "/projects"
    assert client.get("/api/v1/auth/me").json()["role"] == "reviewer"
    with SessionLocal.begin() as db:
        db.scalar(select(User).where(User.email == "staff@school.edu")).is_active = False
    client.cookies.clear()
    begin()
    assert finish().headers["location"] == "/login?oauth_error=account_disabled"
    assert client.get("/api/v1/auth/me").status_code == 401


@pytest.mark.parametrize(
    "claims",
    [
        {"aud": "wrong-client"},
        {"iss": "https://attacker.test"},
        {"nonce": "wrong-nonce"},
        {"exp": datetime(2000, 1, 1, tzinfo=UTC)},
        {"email_verified": False},
        {"email": "staff@gmail.com", "hd": "gmail.com"},
        {"hd": "other.edu"},
        {"azp": "wrong-client"},
    ],
)
def test_untrusted_google_identity_never_calls_hrmis_or_creates_user(google, claims):
    client, control, begin, finish = google
    control["claims"] = claims
    begin()
    assert finish().headers["location"].startswith("/login?oauth_error=")
    assert settings.hrmis_api_url not in control["calls"]
    with SessionLocal() as db:
        assert (
            db.scalar(
                select(func.count()).select_from(User).where(User.google_subject.is_not(None))
            )
            == 0
        )


@pytest.mark.parametrize(
    "employee,status,http_status,expected",
    [
        ({"EmailAddress": "other@school.edu", "isActive": "Yes"}, 200, 200, "not_eligible"),
        ({"EmailAddress": "staff@school.edu", "isActive": "No"}, 200, 200, "not_eligible"),
        ({"EmailAddress": "staff@school.edu"}, 200, 200, "not_eligible"),
        ({}, 404, 200, "not_eligible"),
        ({}, 500, 200, "hrmis_unavailable"),
        ({}, 200, 503, "hrmis_unavailable"),
    ],
)
def test_hrmis_eligibility_is_exact_active_and_fails_closed(
    google, employee, status, http_status, expected
):
    client, control, begin, finish = google
    control.update(employee=employee, api_status=status, upstream_status=http_status)
    begin()
    assert finish().headers["location"] == "/login?oauth_error=" + expected
    assert client.get("/api/v1/auth/me").status_code == 401


def test_state_is_browser_bound_expires_and_cancellation_consumes_it(google):
    client, control, begin, finish = google
    begin()
    browser = client.cookies.get(oauth.COOKIE)
    client.cookies.clear()
    assert finish().headers["location"] == "/login?oauth_error=oauth_state"
    client.cookies.set(oauth.COOKIE, browser, domain="localhost.local", path="/")
    assert finish(error="access_denied").headers["location"] == "/login?oauth_error=oauth_denied"
    assert not control["calls"]
    begin()
    with SessionLocal.begin() as db:
        db.scalar(select(OAuthLoginState)).expires_at = datetime.now(UTC).replace(
            tzinfo=None
        ) - timedelta(seconds=1)
    assert finish().headers["location"] == "/login?oauth_error=oauth_state"
    assert not control["calls"]


def test_linked_identity_conflict_is_rejected(google):
    client, control, begin, finish = google
    with SessionLocal.begin() as db:
        db.add(
            User(
                email="staff@school.edu",
                password_hash=DUMMY_HASH,
                role="admin",
                google_subject="different-google-subject",
            )
        )
    begin()
    assert finish().headers["location"] == "/login?oauth_error=oauth_conflict"
    assert client.get("/api/v1/auth/me").status_code == 401


def test_start_uses_callback_origin_and_rejects_insecure_hrmis(google, monkeypatch):
    client, control, begin, finish = google
    response = client.get("http://127.0.0.1:8107/api/v1/auth/google/start", follow_redirects=False)
    assert response.headers["location"] == "http://localhost:8107/api/v1/auth/google/start"
    assert "set-cookie" not in response.headers
    monkeypatch.setattr(settings, "hrmis_api_url", "http://hrmis.test/employee/getOne")
    assert client.get("/api/v1/auth/providers").json() == {"providers": []}
    assert (
        client.get("/api/v1/auth/google/start", follow_redirects=False).headers["location"]
        == "/login?oauth_error=oauth_not_configured"
    )


def test_callback_access_log_never_contains_authorization_code(monkeypatch):
    monkeypatch.setattr(
        settings, "google_redirect_uri", "http://localhost:8107/auth/google/callback"
    )
    record = logging.LogRecord(
        "uvicorn.access",
        logging.INFO,
        "",
        0,
        "%s %s %s %s %s",
        ("client", "GET", "/auth/google/callback?code=secret-code&state=secret-state", "1.1", 303),
        None,
    )
    assert oauth.OAuthAccessLogFilter().filter(record)
    assert "secret" not in record.getMessage()


def test_upstream_response_size_is_bounded():
    with httpx.Client(
        transport=httpx.MockTransport(
            lambda request: httpx.Response(200, content=b"x" * (oauth.MAX_RESPONSE + 1))
        )
    ) as client:
        with pytest.raises(oauth.OAuthFailure):
            oauth.read_json(client, "GET", "https://upstream.test")


def test_forged_signature_is_rejected_before_employee_lookup(google, monkeypatch):
    client, control, begin, finish = google
    original = oauth.read_json

    def corrupt(client, method, url, **kwargs):
        payload = original(client, method, url, **kwargs)
        if url == oauth.TOKEN_URL:
            parts = payload["id_token"].split(".")
            parts[2] = ("A" if parts[2][0] != "A" else "B") + parts[2][1:]
            payload["id_token"] = ".".join(parts)
        return payload

    monkeypatch.setattr(oauth, "read_json", corrupt)
    begin()
    assert finish().headers["location"] == "/login?oauth_error=oauth_failed"
    assert settings.hrmis_api_url not in control["calls"]
