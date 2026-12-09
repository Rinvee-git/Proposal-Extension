import json

import pytest
from test_storage import FIXTURES, SCHEMA, template
from test_users import bearer

from app.modules.auth.policy import WORKSPACE_VIEW, permissions_for


def test_permission_map_denies_unknown_roles():
    assert permissions_for("unknown") == []
    for role in ("author", "reviewer"):
        assert set(permissions_for(role)) == WORKSPACE_VIEW
    assert set(permissions_for("admin")) == WORKSPACE_VIEW | {
        "templates.manage",
        "settings.manage",
        "users.manage",
        "audit.view",
    }


@pytest.mark.parametrize("role", ["author", "reviewer"])
def test_readers_can_view_but_cannot_change_workspace_configuration(mysql, role):
    hidden = template(mysql).json()
    assert (
        mysql.patch(f"/api/v1/templates/{hidden['uuid']}", json={"is_active": False}).status_code
        == 200
    )
    before = mysql.get("/api/v1/settings").json()
    headers = bearer(f"{role}@example.org")
    me = mysql.get("/api/v1/auth/me", headers=headers).json()
    assert set(me["permissions"]) == WORKSPACE_VIEW
    response = mysql.get("/api/v1/templates", headers=headers)
    assert response.status_code == 200
    assert all(
        item["is_active"] and item["uuid"] != hidden["uuid"] for item in response.json()["items"]
    )
    assert mysql.get("/api/v1/settings", headers=headers).status_code == 200
    assert (
        mysql.post(
            "/api/v1/templates",
            headers=headers,
            data={"name": "Forbidden", "version": "1", "placeholder_schema": json.dumps(SCHEMA)},
            files={"file": ("template.docx", (FIXTURES / "sample_template.docx").read_bytes())},
        ).status_code
        == 403
    )
    for body in ({"is_active": True}, {"name": "Forbidden"}, {"placeholder_schema": SCHEMA}):
        assert (
            mysql.patch(
                f"/api/v1/templates/{hidden['uuid']}", headers=headers, json=body
            ).status_code
            == 403
        )
    for body in (
        {"default_provider": "stub"},
        {"external_ai_enabled": True, "confirm_external_transfer": True},
    ):
        assert mysql.patch("/api/v1/settings", headers=headers, json=body).status_code == 403
    assert mysql.get("/api/v1/settings", headers=headers).json() == before
    assert mysql.get("/api/v1/settings/audit", headers=headers).status_code == 403
    assert mysql.get("/api/v1/users", headers=headers).status_code == 403


def test_admin_retains_management_permissions(mysql):
    me = mysql.get("/api/v1/auth/me").json()
    assert {"templates.manage", "settings.manage", "users.manage", "audit.view"} <= set(
        me["permissions"]
    )
    created = template(mysql)
    assert created.status_code == 201
    assert (
        mysql.patch(
            f"/api/v1/templates/{created.json()['uuid']}", json={"is_active": False}
        ).status_code
        == 200
    )
    assert any(
        item["uuid"] == created.json()["uuid"]
        for item in mysql.get("/api/v1/templates").json()["items"]
    )
    assert mysql.patch("/api/v1/settings", json={"default_provider": "stub"}).status_code == 200
    assert mysql.get("/api/v1/settings/audit").status_code == 200
