import threading
from datetime import UTC, datetime, timedelta
from typing import Annotated

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from fastapi import Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.db import get_db
from app.core.errors import fail
from app.core.repository import audit
from app.models import User
from app.modules.auth.policy import OWNER_EMAIL, can

hasher = PasswordHasher()
DUMMY_HASH = hasher.hash("constant-time-unknown-account-password")
HASH_SLOTS = threading.BoundedSemaphore(settings.auth_hash_concurrency)
DB = Annotated[Session, Depends(get_db)]


def verify(password: str, encoded: str) -> bool:
    if not HASH_SLOTS.acquire(timeout=1):
        fail("AUTH_BUSY", "Sign-in is busy; try again shortly", 429)
    try:
        return hasher.verify(encoded, password)
    except VerificationError:
        return False
    finally:
        HASH_SLOTS.release()


def token(user: User) -> str:
    return jwt.encode(
        {
            "sub": user.uuid,
            "v": user.token_version,
            "exp": datetime.now(UTC) + timedelta(minutes=settings.access_token_minutes),
        },
        settings.jwt_secret.get_secret_value(),
        algorithm="HS256",
    )


def current_user(request: Request, db: DB) -> User:
    raw = request.cookies.get("access_token")
    authorization = request.headers.get("authorization", "")
    if authorization.startswith("Bearer "):
        raw = authorization[7:]
    try:
        claims = jwt.decode(raw or "", settings.jwt_secret.get_secret_value(), algorithms=["HS256"])
        user = db.scalar(select(User).where(User.uuid == claims["sub"]))
        if not user or not user.is_active or user.token_version != claims["v"]:
            fail("UNAUTHORIZED", "Sign in again", 401)
        assert user is not None
        return user
    except (jwt.InvalidTokenError, KeyError):
        fail("UNAUTHORIZED", "Sign in to continue", 401)
        raise AssertionError("unreachable")


CurrentUser = Annotated[User, Depends(current_user)]


def administrator(user: CurrentUser) -> User:
    if not can(user.role, "users.manage"):
        fail("FORBIDDEN", "Administrator access required", 403)
    return user


Admin = Annotated[User, Depends(administrator)]


def require_permission(permission: str):
    def permitted(user: CurrentUser) -> User:
        if not can(user.role, permission):
            fail("FORBIDDEN", "You do not have permission to perform this action", 403)
        return user

    return permitted


TemplateReader = Annotated[User, Depends(require_permission("templates.view"))]
TemplateManager = Annotated[User, Depends(require_permission("templates.manage"))]
SettingsReader = Annotated[User, Depends(require_permission("settings.view"))]
SettingsManager = Annotated[User, Depends(require_permission("settings.manage"))]
AuditReader = Annotated[User, Depends(require_permission("audit.view"))]


def bootstrap(db: Session) -> None:
    owner = db.scalar(select(User).where(User.email == OWNER_EMAIL).with_for_update())
    if owner and owner.role != "admin":
        owner.role = "admin"
        owner.token_version += 1
        audit(db, owner, "user.owner.restore", "user", owner.uuid)
        db.commit()
    if settings.bootstrap_password and not db.scalar(select(User.id).limit(1)):
        password = settings.bootstrap_password.get_secret_value()
        if len(password) < 12:
            raise ValueError("BOOTSTRAP_PASSWORD must contain at least 12 characters")
        db.add(
            User(
                email=settings.bootstrap_email.lower(),
                password_hash=hasher.hash(password),
                role="admin",
            )
        )
        db.commit()
