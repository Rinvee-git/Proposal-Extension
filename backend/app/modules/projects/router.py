from fastapi import APIRouter, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select

from app.core.repository import paginate, project_access
from app.core.schemas import Page, View
from app.models import Document, Job, Project, Proposal, Template
from app.modules.auth.service import DB, CurrentUser

router = APIRouter(prefix="/projects", tags=["projects"])


class ProjectCreate(BaseModel):
    title: str = Field(min_length=1, max_length=255)


class ProjectView(View):
    title: str
    status: str
    source_name: str | None = None
    template_name: str | None = None
    proposal_uuid: str | None = None


def view(db, project: Project) -> ProjectView:
    result = ProjectView.model_validate(project)
    result.source_name = db.scalar(
        select(Document.original_name)
        .where(Document.project_id == project.id, Document.kind == "source")
        .order_by(Document.id.desc())
        .limit(1)
    )
    proposal = db.scalar(
        select(Proposal)
        .where(Proposal.project_id == project.id)
        .order_by(Proposal.id.desc())
        .limit(1)
    )
    if proposal:
        result.proposal_uuid = proposal.uuid
        template = db.get(Template, proposal.template_id)
        result.template_name = template.name if template else None
    return result


@router.get("/stats")
def stats(user: CurrentUser, db: DB) -> dict[str, int]:
    scope = [] if user.role in {"admin", "reviewer"} else [Project.owner_id == user.id]
    running = (
        db.scalar(
            select(func.count(Job.id))
            .join(Project, Job.project_id == Project.id)
            .where(*scope, Job.status.in_(["queued", "running"]))
        )
        or 0
    )
    counts = dict(
        db.execute(
            select(Project.status, func.count()).where(*scope).group_by(Project.status)
        ).all()
    )
    return {
        "running_jobs": running,
        "awaiting_review": counts.get("in_review", 0),
        "exported": counts.get("exported", 0),
    }


@router.get("", response_model=Page[ProjectView])
def projects(
    user: CurrentUser, db: DB, page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100)
):
    statement = select(Project).order_by(Project.updated_at.desc(), Project.id.desc())
    if user.role not in {"admin", "reviewer"}:
        statement = statement.where(Project.owner_id == user.id)
    result = paginate(db, statement, page, page_size)
    result["items"] = [view(db, project) for project in result["items"]]
    return result


@router.post("", response_model=ProjectView, status_code=201)
def create(body: ProjectCreate, user: CurrentUser, db: DB):
    project = Project(owner_id=user.id, title=body.title)
    db.add(project)
    db.commit()
    return project


@router.get("/{uuid}", response_model=ProjectView)
def get_project(uuid: str, user: CurrentUser, db: DB):
    return view(db, project_access(db, user, uuid))


@router.patch("/{uuid}", response_model=ProjectView)
def update(uuid: str, body: ProjectCreate, user: CurrentUser, db: DB):
    project = project_access(db, user, uuid)
    project.title = body.title
    db.commit()
    return view(db, project)
