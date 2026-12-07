import threading
import time
from collections import defaultdict, deque

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select

from app.core.config import settings
from app.core.errors import fail
from app.models import User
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


@router.post("/login", response_model=UserView)
def login(body: Login, request: Request, response: Response, db: DB):
    address = request.client.host if request.client else "unknown"
    now = time.monotonic()
    with lock:
        for key in list(attempts):
            if not attempts[key] or attempts[key][-1] < now - 60:
                del attempts[key]
        if len(attempts) >= 10000 and address not in attempts:
            fail("RATE_LIMIT", "Try again later", 429)
        history = attempts[address]
        while history and history[0] < now - 60:
            history.popleft()
        if len(history) >= 10:
            fail("RATE_LIMIT", "Too many login attempts; wait one minute", 429)
        history.append(now)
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
