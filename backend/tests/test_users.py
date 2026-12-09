from sqlalchemy import select

from app.core.db import SessionLocal
from app.models import AuditLog, User
from app.modules.auth.oauth import sign_in_user
from app.modules.auth.policy import OWNER_EMAIL
from app.modules.auth.service import bootstrap, token, verify


def bearer(email):
    with SessionLocal() as db:
        return {
            "Authorization": "Bearer " + token(db.scalar(select(User).where(User.email == email)))
        }


def test_admin_creation_validation_and_access(mysql):
    client = mysql
    for role in ("author", "reviewer"):
        headers = bearer(f"{role}@example.org")
        assert client.get("/api/v1/users", headers=headers).status_code == 403
        assert (
            client.post(
                "/api/v1/users",
                headers=headers,
                json={
                    "email": "new@example.org",
                    "password": "strong-password-123",
                },
            ).status_code
            == 403
        )
    assert (
        client.post("/api/v1/users", json={"email": "bad", "password": "short"}).status_code == 422
    )
    assert (
        client.post(
            "/api/v1/users",
            json={
                "email": "valid@example.org",
                "password": "short",
            },
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/v1/users",
            json={
                "email": "valid@example.org",
                "password": "strong-password-123",
                "role": "owner",
            },
        ).status_code
        == 422
    )
    response = client.post(
        "/api/v1/users",
        json={
            "email": " New@Example.org ",
            "password": "strong-password-123",
        },
    )
    assert response.status_code == 201
    body = response.json()
    assert body["role"] == "author" and body["is_active"]
    assert body["email"] == "new@example.org" and not body["google_linked"]
    assert "password" not in str(body) and "google_subject" not in body
    assert (
        client.post(
            "/api/v1/users",
            json={
                "email": "NEW@example.org",
                "password": "strong-password-123",
            },
        ).status_code
        == 409
    )
    assert client.get("/api/v1/users?search=new%40example.org").json()["total"] == 1
    assert client.get("/api/v1/users?page_size=1").json()["page_size"] == 1
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == "new@example.org"))
        assert verify("strong-password-123", user.password_hash)
        assert db.scalar(select(AuditLog).where(AuditLog.action == "user.create"))
    client.cookies.clear()
    assert client.get("/api/v1/users").status_code == 401


def test_changes_revoke_sessions_and_disabled_accounts_cannot_login(mysql):
    client = mysql
    headers = bearer("author@example.org")
    with SessionLocal() as db:
        uuid = db.scalar(select(User.uuid).where(User.email == "author@example.org"))
    assert (
        client.patch(f"/api/v1/users/{uuid}", headers=headers, json={"role": "admin"}).status_code
        == 403
    )
    assert client.patch(f"/api/v1/users/{uuid}", json={"role": "reviewer"}).status_code == 200
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 401
    headers = bearer("author@example.org")
    assert (
        client.patch(
            f"/api/v1/users/{uuid}", json={"password": "replacement-password-123"}
        ).status_code
        == 200
    )
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 401
    assert client.patch(f"/api/v1/users/{uuid}", json={"is_active": False}).status_code == 200
    assert (
        client.post(
            "/api/v1/auth/login",
            json={
                "email": "author@example.org",
                "password": "replacement-password-123",
            },
        ).status_code
        == 401
    )
    assert client.patch(f"/api/v1/users/{uuid}", json={"is_active": True}).status_code == 200
    assert (
        client.post(
            "/api/v1/auth/login",
            json={
                "email": "author@example.org",
                "password": "replacement-password-123",
            },
        ).status_code
        == 200
    )


def test_owner_and_current_administrator_are_protected(mysql):
    client = mysql
    me = client.get("/api/v1/auth/me").json()
    for body in ({"role": "author"}, {"is_active": False}):
        assert client.patch(f"/api/v1/users/{me['uuid']}", json=body).status_code == 409
    owner = client.post(
        "/api/v1/users",
        json={
            "email": OWNER_EMAIL,
            "password": "owner-password-123",
            "role": "author",
        },
    ).json()
    assert owner["role"] == "admin" and owner["protected"]
    for body in ({"role": "reviewer"}, {"is_active": False}):
        assert client.patch(f"/api/v1/users/{owner['uuid']}", json=body).status_code == 409
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == OWNER_EMAIL))
        user.role = "author"
        db.commit()
        bootstrap(db)
        db.refresh(user)
        assert user.role == "admin"


def test_google_defaults_and_admin_assigned_roles(mysql):
    with SessionLocal() as db:
        user = sign_in_user(db, {"email": "new@school.edu", "sub": "new-subject"})
        assert user.role == "author"
        user.role = "reviewer"
        db.commit()
        assert sign_in_user(db, {"email": user.email, "sub": "new-subject"}).role == "reviewer"
        owner = sign_in_user(db, {"email": OWNER_EMAIL, "sub": "owner-subject"})
        assert owner.role == "admin"
