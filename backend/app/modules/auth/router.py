import math
import threading
import time
from collections import defaultdict, deque
from typing import Annotated
from urllib.parse import urlsplit

from fastapi import APIRouter, Query, Request, Response
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, ConfigDict, Field, computed_field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.core.config import settings
from app.core.errors import fail
from app.models import User
from app.modules.auth import oauth
from app.modules.auth.policy import permissions_for
from app.modules.auth.service import DB, DUMMY_HASH, CurrentUser, token, verify

router = APIRouter(prefix="/auth", tags=["auth"])
attempts: dict[str, deque[float]] = defaultdict(deque)
lock = threading.Lock()


class Login(BaseModel):
    email: str = Field(max_length=254)
    password: str = Field(max_length=512)


class UserView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    uuid: str
    email: str
    role: str

    @computed_field  # type: ignore[prop-decorator]
    @property
    def permissions(self) -> list[str]:
        return permissions_for(self.role)


class OAuthProviderView(BaseModel):
    id: str
    authorization_url: str


class AuthProvidersView(BaseModel):
    providers: list[OAuthProviderView] = Field(default_factory=list)


@router.get("/providers", response_model=AuthProvidersView)
def providers():
    return AuthProvidersView(
        providers=[OAuthProviderView(id="google", authorization_url="/api/v1/auth/google/start")]
        if oauth.configured()
        else []
    )


def throttle(request: Request) -> None:
    address = request.client.host if request.client else "unknown"
    now = time.monotonic()
    with lock:
        for key in list(attempts):
            if not attempts[key] or attempts[key][-1] < now - 60:
                del attempts[key]
        if len(attempts) >= 10000 and address not in attempts:
            fail("RATE_LIMIT", "Try again later", 429, headers={"Retry-After": "60"})
        history = attempts[address]
        while history and history[0] < now - 60:
            history.popleft()
        if len(history) >= 10:
            delay = max(1, math.ceil(60 - (now - history[0])))
            fail("RATE_LIMIT", "Too many login attempts", 429, headers={"Retry-After": str(delay)})
        history.append(now)


@router.get("/google/start", response_class=RedirectResponse, status_code=302)
def google_start(request: Request, db: DB):
    if not oauth.configured():
        return oauth_redirect("oauth_not_configured")
    throttle(request)
    target = urlsplit(settings.google_redirect_uri)
    if str(request.base_url).rstrip("/") != f"{target.scheme}://{target.netloc}":
        # Bind the transaction cookie to the same host that receives the callback.
        return RedirectResponse(
            f"{target.scheme}://{target.netloc}/api/v1/auth/google/start",
            status_code=302,
            headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"},
        )
    url, browser = oauth.start_login(db)
    response = RedirectResponse(
        url,
        status_code=302,
        headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"},
    )
    response.set_cookie(
        oauth.COOKIE,
        browser,
        max_age=oauth.TTL,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        path="/",
    )
    return response


def oauth_redirect(error: str | None = None) -> RedirectResponse:
    response = RedirectResponse(
        "/login?oauth_error=" + error if error else "/projects",
        status_code=303,
        headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"},
    )
    response.delete_cookie(
        oauth.COOKIE, path="/", secure=settings.cookie_secure, httponly=True, samesite="lax"
    )
    return response


@router.get("/google/callback", response_class=RedirectResponse, status_code=303)
def google_callback(
    request: Request,
    db: DB,
    state: Annotated[str, Query(max_length=128)] = "",
    code: Annotated[str, Query(max_length=4096)] = "",
    error: Annotated[str, Query(max_length=128)] = "",
):
    try:
        if not oauth.configured():
            raise oauth.OAuthFailure("oauth_not_configured")
        verifier, nonce_hash = oauth.consume_state(db, state, request.cookies.get(oauth.COOKIE, ""))
        if error or not code:
            raise oauth.OAuthFailure("oauth_denied")
        with oauth.http_client() as client:
            identity = oauth.google_identity(client, code, verifier, nonce_hash)
            oauth.require_hrmis(client, identity["email"])
        user = oauth.sign_in_user(db, identity)
        response = oauth_redirect()
        response.set_cookie(
            "access_token",
            token(user),
            httponly=True,
            secure=settings.cookie_secure,
            samesite="strict",
            max_age=settings.access_token_minutes * 60,
            path="/",
        )
        return response
    except oauth.OAuthFailure as exc:
        db.rollback()
        return oauth_redirect(exc.code)
    except IntegrityError:
        db.rollback()
        return oauth_redirect("oauth_conflict")


@router.post("/login", response_model=UserView)
def login(body: Login, request: Request, response: Response, db: DB):
    throttle(request)
    user = db.scalar(select(User).where(User.email == body.email.lower()))
    valid = verify(body.password, user.password_hash if user else DUMMY_HASH)
    if not valid or not user or not user.is_active:
        fail("INVALID_LOGIN", "Invalid email or password", 401)
    response.set_cookie(
        "access_token",
        token(user),
        httponly=True,
        secure=settings.cookie_secure,
        samesite="strict",
        max_age=settings.access_token_minutes * 60,
        path="/",
    )
    return user


@router.get("/me", response_model=UserView)
def me(user: CurrentUser):
    return user


@router.post("/logout")
def logout(response: Response, user: CurrentUser, db: DB) -> dict[str, bool]:
    user.token_version += 1
    db.commit()
    response.delete_cookie("access_token", path="/")
    return {"ok": True}
