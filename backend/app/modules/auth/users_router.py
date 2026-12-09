import re
from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Query
from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.core.errors import fail
from app.core.repository import audit, by_uuid, paginate
from app.models import User
from app.modules.auth.policy import is_owner
from app.modules.auth.service import DB, HASH_SLOTS, Admin, hasher

router = APIRouter(prefix="/users", tags=["users"])
Role = Literal["author", "reviewer", "admin"]


class ManagedUserView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    uuid: str
    email: str
    role: str
    is_active: bool
    created_at: datetime
    google_linked: bool
    protected: bool


def view(user: User) -> ManagedUserView:
    return ManagedUserView(
        uuid=user.uuid,
        email=user.email,
        role=user.role,
        is_active=user.is_active,
        created_at=user.created_at,
        google_linked=bool(user.google_subject),
        protected=is_owner(user.email),
    )


class UserPage(BaseModel):
    items: list[ManagedUserView]
    total: int
    page: int
    page_size: int


class CreateUser(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: str = Field(min_length=3, max_length=254)
    password: SecretStr
    role: Role = "author"

    @field_validator("email")
    @classmethod
    def valid_email(cls, value: str) -> str:
        value = value.strip().lower()
        if not re.fullmatch(r"[^\s@]+@[^\s@.]+(?:\.[^\s@.]+)+", value):
            raise ValueError("Enter a valid email address")
        return value

    @field_validator("password")
    @classmethod
    def valid_password(cls, value: SecretStr) -> SecretStr:
        if not 12 <= len(value.get_secret_value()) <= 512:
            raise ValueError("Password must contain 12 to 512 characters")
        return value


class UpdateUser(BaseModel):
    model_config = ConfigDict(extra="forbid")
    role: Role | None = None
    is_active: bool | None = None
    password: SecretStr | None = None

    @field_validator("password")
    @classmethod
    def valid_password(cls, value: SecretStr | None) -> SecretStr | None:
        return CreateUser.valid_password(value) if value is not None else None


def password_hash(password: SecretStr) -> str:
    if not HASH_SLOTS.acquire(timeout=1):
        fail("AUTH_BUSY", "Account management is busy; try again shortly", 429)
    try:
        return hasher.hash(password.get_secret_value())
    finally:
        HASH_SLOTS.release()


def lock_administrators(db: DB, admin: User) -> None:
    # Serialize account mutations and recheck the actor after waiting for locks.
    # This also prevents two administrators concurrently demoting each other.
    administrators = list(
        db.scalars(
            select(User)
            .where(User.role == "admin", User.is_active.is_(True))
            .order_by(User.id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
    )
    if not any(user.id == admin.id for user in administrators):
        fail("FORBIDDEN", "Administrator access required", 403)


@router.get("", response_model=UserPage)
def list_users(
    db: DB,
    admin: Admin,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    search: Annotated[str, Query(max_length=254)] = "",
):
    statement = select(User).order_by(User.created_at.desc(), User.id.desc())
    if search.strip():
        statement = statement.where(User.email.contains(search.strip(), autoescape=True))
    result = paginate(db, statement, page, page_size)
    result["items"] = [view(user) for user in result["items"]]
    return result


@router.post("", response_model=ManagedUserView, status_code=201)
def create_user(body: CreateUser, db: DB, admin: Admin):
    lock_administrators(db, admin)
    if db.scalar(select(User.id).where(User.email == body.email)):
        fail("EMAIL_EXISTS", "An account with this email already exists", 409)
    user = User(
        email=body.email,
        password_hash=password_hash(body.password),
        role="admin" if is_owner(body.email) else body.role,
    )
    db.add(user)
    try:
        db.flush()
        audit(db, admin, "user.create", "user", user.uuid)
        db.commit()
    except IntegrityError:
        db.rollback()
        fail("EMAIL_EXISTS", "An account with this email already exists", 409)
    return view(user)


@router.patch("/{uuid}", response_model=ManagedUserView)
def update_user(uuid: str, body: UpdateUser, db: DB, admin: Admin):
    lock_administrators(db, admin)
    user = by_uuid(db, User, uuid, lock=True)
    if (is_owner(user.email) or user.id == admin.id) and (
        body.is_active is False or body.role not in {None, "admin"}
    ):
        fail("PROTECTED_ADMIN", "You cannot disable or demote this administrator", 409)
    changed = False
    for field in ("role", "is_active"):
        value = getattr(body, field)
        if value is not None and value != getattr(user, field):
            setattr(user, field, value)
            audit(db, admin, f"user.{field}.change", "user", user.uuid)
            changed = True
    if body.password is not None:
        if user.id == admin.id:
            fail("SELF_RESET", "Use another administrator to reset your password", 409)
        user.password_hash = password_hash(body.password)
        audit(db, admin, "user.password.reset", "user", user.uuid)
        changed = True
    if changed:
        user.token_version += 1
    db.commit()
    return view(user)
