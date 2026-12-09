OWNER_EMAIL = "rbetonio@southernleytestateu.edu.ph"

WORKSPACE_VIEW = frozenset({"projects.view", "templates.view", "jobs.view", "settings.view"})
ROLE_PERMISSIONS = {
    "author": WORKSPACE_VIEW,
    "reviewer": WORKSPACE_VIEW,
    "admin": WORKSPACE_VIEW | {"templates.manage", "settings.manage", "users.manage", "audit.view"},
}


def permissions_for(role: str) -> list[str]:
    return sorted(ROLE_PERMISSIONS.get(role, frozenset()))


def can(role: str, permission: str) -> bool:
    return permission in ROLE_PERMISSIONS.get(role, frozenset())


def is_owner(email: str) -> bool:
    return email.strip().lower() == OWNER_EMAIL
