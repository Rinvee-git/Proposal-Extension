"""Server-only institutional OIDC; no upstream tokens or employee records are persisted."""

import base64
import hashlib
import hmac
import logging
import secrets
import threading
import time
from datetime import UTC, datetime, timedelta
from urllib.parse import urlencode, urlsplit

import httpx
import jwt
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.repository import audit
from app.models import OAuthLoginState, User
from app.modules.auth.service import HASH_SLOTS, hasher

AUTHORIZE_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
JWKS_URL = "https://www.googleapis.com/oauth2/v3/certs"
COOKIE = "google_login_browser"
TTL = 600
MAX_RESPONSE = 2_000_000
_key_lock = threading.Lock()
_key_cache: tuple[float, list[dict]] = (0, [])


class OAuthFailure(Exception):
    def __init__(self, code: str = "oauth_failed"):
        self.code = code
        super().__init__(code)


def digest(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def institution_domain() -> str:
    domain = settings.google_workspace_domain.strip().lower()
    if not domain:
        domain = settings.bootstrap_email.rpartition("@")[2].lower()
    if domain in {
        "gmail.com",
        "googlemail.com",
        "outlook.com",
        "hotmail.com",
        "yahoo.com",
        "example.org",
        "example.com",
    }:
        return ""
    return domain if "." in domain and not any(c in domain for c in "/:@ ") else ""


def safe_endpoint(value: str, *, local: bool = False) -> bool:
    try:
        url = urlsplit(value)
        return bool(
            url.hostname
            and not url.username
            and not url.password
            and not url.fragment
            and not url.query
            and (
                url.scheme == "https"
                or local
                and url.scheme == "http"
                and url.hostname in {"localhost", "127.0.0.1", "::1"}
            )
        )
    except ValueError:
        return False


def configured() -> bool:
    return bool(
        settings.google_client_id
        and settings.google_client_secret
        and settings.google_client_secret.get_secret_value()
        and safe_endpoint(settings.google_redirect_uri, local=True)
        and institution_domain()
        and safe_endpoint(settings.hrmis_api_url)
        and settings.hrmis_api_token
        and settings.hrmis_api_token.get_secret_value()
    )


def callback_path() -> str:
    return (
        urlsplit(settings.google_redirect_uri).path
        if settings.google_redirect_uri
        else "/auth/google/callback"
    )


def http_client() -> httpx.Client:
    return httpx.Client(timeout=10, follow_redirects=False, trust_env=False)


def read_json(client: httpx.Client, method: str, url: str, **kwargs):
    try:
        with client.stream(method, url, **kwargs) as response:
            response.raise_for_status()
            raw = bytearray()
            for chunk in response.iter_bytes():
                raw.extend(chunk)
                if len(raw) > MAX_RESPONSE:
                    raise OAuthFailure()
            import json

            return json.loads(raw)
    except (httpx.HTTPError, ValueError) as exc:
        raise OAuthFailure() from exc


def start_login(db: Session) -> tuple[str, str]:
    if not configured():
        raise OAuthFailure("oauth_not_configured")
    state, browser, nonce, verifier = (secrets.token_urlsafe(32) for _ in range(4))
    now = datetime.now(UTC).replace(tzinfo=None)
    db.execute(delete(OAuthLoginState).where(OAuthLoginState.expires_at < now))
    db.add(
        OAuthLoginState(
            state_hash=digest(state),
            browser_hash=digest(browser),
            nonce_hash=digest(nonce),
            code_verifier=verifier,
            expires_at=now + timedelta(seconds=TTL),
        )
    )
    db.commit()
    challenge = (
        base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    )
    query = urlencode(
        {
            "client_id": settings.google_client_id,
            "redirect_uri": settings.google_redirect_uri,
            "response_type": "code",
            "scope": "openid email",
            "state": state,
            "nonce": nonce,
            "code_challenge": challenge,
            "code_challenge_method": "S256",
            "hd": institution_domain(),
            "prompt": "select_account",
        }
    )
    return AUTHORIZE_URL + "?" + query, browser


def consume_state(db: Session, state: str, browser: str) -> tuple[str, str]:
    if not state or not browser or len(state) > 128 or len(browser) > 128:
        raise OAuthFailure("oauth_state")
    row = db.scalar(
        select(OAuthLoginState).where(OAuthLoginState.state_hash == digest(state)).with_for_update()
    )
    if not row or not hmac.compare_digest(row.browser_hash, digest(browser)):
        db.rollback()
        raise OAuthFailure("oauth_state")
    expired = row.expires_at <= datetime.now(UTC).replace(tzinfo=None)
    verifier, nonce_hash = row.code_verifier, row.nonce_hash
    db.delete(row)
    db.commit()  # Consume before network requests: replay and parallel callbacks fail.
    if expired:
        raise OAuthFailure("oauth_state")
    return verifier, nonce_hash


def google_keys(client: httpx.Client, kid: str) -> list[dict]:
    global _key_cache
    with _key_lock:
        expires, keys = _key_cache
        if expires <= time.monotonic() or not any(k.get("kid") == kid for k in keys):
            payload = read_json(client, "GET", JWKS_URL)
            if (
                not isinstance(payload, dict)
                or not isinstance(payload.get("keys"), list)
                or len(payload["keys"]) > 20
            ):
                raise OAuthFailure()
            keys = [k for k in payload["keys"] if isinstance(k, dict)]
            _key_cache = (time.monotonic() + 300, keys)
        return keys


def google_identity(client: httpx.Client, code: str, verifier: str, nonce_hash: str) -> dict:
    assert settings.google_client_secret is not None
    payload = read_json(
        client,
        "POST",
        TOKEN_URL,
        data={
            "code": code,
            "client_id": settings.google_client_id,
            "client_secret": settings.google_client_secret.get_secret_value(),
            "redirect_uri": settings.google_redirect_uri,
            "grant_type": "authorization_code",
            "code_verifier": verifier,
        },
    )
    raw = payload.get("id_token") if isinstance(payload, dict) else None
    if not isinstance(raw, str) or len(raw) > 20000:
        raise OAuthFailure()
    try:
        header = jwt.get_unverified_header(raw)
        kid = header.get("kid")
        if header.get("alg") != "RS256" or not isinstance(kid, str) or len(kid) > 128:
            raise OAuthFailure()
        key = next(
            (k for k in google_keys(client, kid) if k.get("kid") == kid and k.get("kty") == "RSA"),
            None,
        )
        if not key:
            raise OAuthFailure()
        claims = jwt.decode(
            raw,
            jwt.PyJWK.from_dict(key, algorithm="RS256").key,
            algorithms=["RS256"],
            audience=settings.google_client_id,
            issuer=["https://accounts.google.com", "accounts.google.com"],
            options={
                "require": [
                    "iss",
                    "aud",
                    "exp",
                    "iat",
                    "sub",
                    "nonce",
                    "email",
                    "email_verified",
                    "hd",
                ],
                "strict_aud": True,
            },
            leeway=30,
        )
    except (jwt.PyJWTError, ValueError, TypeError) as exc:
        raise OAuthFailure() from exc
    nonce = claims.get("nonce")
    if not isinstance(nonce, str) or not hmac.compare_digest(digest(nonce), nonce_hash):
        raise OAuthFailure("oauth_state")
    email, subject = claims.get("email"), claims.get("sub")
    domain = institution_domain()
    if (
        not isinstance(email, str)
        or len(email) > 254
        or email.count("@") != 1
        or any(c.isspace() for c in email)
        or email.rpartition("@")[2].lower() != domain
        or claims.get("hd") != domain
        or claims.get("email_verified") is not True
        or not isinstance(subject, str)
        or not 1 <= len(subject) <= 255
        or claims.get("azp", settings.google_client_id) != settings.google_client_id
    ):
        raise OAuthFailure("institutional_only")
    return {"email": email.lower(), "sub": subject}


def require_hrmis(client: httpx.Client, email: str) -> None:
    assert settings.hrmis_api_token is not None
    try:
        payload = read_json(
            client,
            "POST",
            settings.hrmis_api_url,
            headers={
                "Authorization": "Bearer " + settings.hrmis_api_token.get_secret_value(),
                "Accept": "application/json",
            },
            json={"email": email},
        )
    except OAuthFailure as exc:
        raise OAuthFailure("hrmis_unavailable") from exc
    if not isinstance(payload, dict):
        raise OAuthFailure("hrmis_unavailable")
    if payload.get("status") == 404:
        raise OAuthFailure("not_eligible")
    employee = payload.get("data")
    if payload.get("status") != 200 or not isinstance(employee, dict):
        raise OAuthFailure("hrmis_unavailable")
    employee_email = employee.get("EmailAddress")
    if not isinstance(employee_email, str) or employee_email.strip().lower() != email:
        raise OAuthFailure("not_eligible")
    if str(employee.get("isActive", "")).strip().lower() not in {"yes", "1", "true", "active"}:
        raise OAuthFailure("not_eligible")


def sign_in_user(db: Session, identity: dict) -> User:
    from app.modules.auth.policy import is_owner

    email, subject = identity["email"], identity["sub"]
    user = db.scalar(select(User).where(User.google_subject == subject).with_for_update())
    email_user = db.scalar(select(User).where(User.email == email).with_for_update())
    if user and email_user and user.id != email_user.id:
        raise OAuthFailure("oauth_conflict")
    user = user or email_user
    if user and not user.is_active:
        raise OAuthFailure("account_disabled")
    if user and user.google_subject and user.google_subject != subject:
        raise OAuthFailure("oauth_conflict")
    action = "auth.google.login"
    if user is None:
        if not HASH_SLOTS.acquire(timeout=1):
            raise OAuthFailure()
        try:
            password_hash = hasher.hash(secrets.token_urlsafe(48))
        finally:
            HASH_SLOTS.release()
        user = User(
            email=email,
            google_subject=subject,
            password_hash=password_hash,
            role="admin" if is_owner(email) else "author",
        )
        db.add(user)
        db.flush()
        action = "auth.google.provision"
    else:
        if not user.google_subject:
            action = "auth.google.link"
        user.google_subject = subject
        user.email = email
        if is_owner(email) and user.role != "admin":
            user.role = "admin"
            user.token_version += 1
    audit(db, user, action, "user", user.uuid)
    db.commit()
    return user


class OAuthAccessLogFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        # Uvicorn otherwise logs the callback authorization code in the query string.
        if isinstance(record.args, tuple) and len(record.args) == 5:
            args = list(record.args)
            path = str(args[2]).partition("?")[0]
            if path in {"/api/v1/auth/google/callback", callback_path()}:
                args[2] = path
                record.args = tuple(args)
        return True
