from typing import TypeVar

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import fail
from app.models import AuditLog, Base, Project, User

T = TypeVar("T", bound=Base)


def by_uuid(db: Session, model: type[T], uuid: str, *, lock: bool = False) -> T:
    statement = select(model).where(model.uuid == uuid)  # type: ignore[attr-defined]
    if lock:
        statement = statement.with_for_update()
    value = db.scalar(statement)
    if value is None:
        fail("NOT_FOUND", "Record not found", 404)
    return value


def project_access(db: Session, user: User, uuid: str) -> Project:
    project = by_uuid(db, Project, uuid)
    if user.role not in {"admin", "reviewer"} and project.owner_id != user.id:
        fail("NOT_FOUND", "Project not found", 404)
    return project


def project_by_id(db: Session, user: User, project_id: int) -> Project:
    project = db.get(Project, project_id)
    if not project:
        fail("NOT_FOUND", "Project not found", 404)
    return project_access(db, user, project.uuid)


def audit(db: Session, user: User, action: str, entity_type: str, uuid: str) -> None:
    db.add(AuditLog(user_id=user.id, action=action, entity_type=entity_type, entity_id=uuid))


def paginate(db: Session, statement, page: int, page_size: int) -> dict:
    total = db.scalar(select(func.count()).select_from(statement.order_by(None).subquery())) or 0
    return {
        "items": list(db.scalars(statement.offset((page - 1) * page_size).limit(page_size))),
        "total": total,
        "page": page,
        "page_size": page_size,
    }
