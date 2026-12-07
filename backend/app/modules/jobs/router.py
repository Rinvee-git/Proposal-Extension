from datetime import datetime

from fastapi import APIRouter, Query
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select

from app.core.errors import fail
from app.core.repository import audit, by_uuid, paginate, project_by_id
from app.core.schemas import Page, View
from app.models import Job, JobEvent, Project
from app.modules.auth.service import DB, CurrentUser
from app.modules.jobs.service import now

router = APIRouter(prefix="/jobs", tags=["jobs"])


class EventView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    step: str
    status: str
    detail: dict
    created_at: datetime


class JobView(View):
    type: str
    status: str
    progress: int
    attempts: int
    max_attempts: int
    started_at: datetime | None
    completed_at: datetime | None
    error_code: str | None
    error_message: str | None
    cancel_requested: bool
    result: dict
    events: list[EventView] = []


def job_view(db, job: Job) -> JobView:
    result = JobView.model_validate(job)
    result.events = [
        EventView.model_validate(event)
        for event in db.scalars(
            select(JobEvent).where(JobEvent.job_id == job.id).order_by(JobEvent.id)
        )
    ]
    return result


@router.get("", response_model=Page[JobView])
def jobs(
    user: CurrentUser,
    db: DB,
    status: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    statement = select(Job).join(Project, Project.id == Job.project_id).order_by(Job.id.desc())
    if user.role not in {"admin", "reviewer"}:
        statement = statement.where(Project.owner_id == user.id)
    if status:
        statement = statement.where(Job.status == status)
    return paginate(db, statement, page, page_size)


@router.get("/{uuid}", response_model=JobView)
def get_job(uuid: str, user: CurrentUser, db: DB):
    job = by_uuid(db, Job, uuid)
    project_by_id(db, user, job.project_id)
    return job_view(db, job)


@router.post("/{uuid}/cancel", response_model=JobView)
def cancel(uuid: str, user: CurrentUser, db: DB):
    job = by_uuid(db, Job, uuid, lock=True)
    project_by_id(db, user, job.project_id)
    if job.status not in {"queued", "running"}:
        fail("JOB_FINISHED", "This job has already finished", 409)
    job.cancel_requested = True
    if job.status == "queued":
        job.status = "cancelled"
        job.completed_at = now()
        if job.type == "convert":
            project = db.get(Project, job.project_id)
            if project:
                project.status = "cancelled"
    audit(db, user, "job.cancel", "job", job.uuid)
    db.commit()
    return job_view(db, job)


@router.post("/{uuid}/retry", response_model=JobView)
def retry(uuid: str, user: CurrentUser, db: DB):
    job = by_uuid(db, Job, uuid, lock=True)
    project_by_id(db, user, job.project_id)
    if job.status not in {"failed", "cancelled"}:
        fail("JOB_NOT_RETRYABLE", "Only failed or cancelled jobs can be retried", 409)
    job.status = "queued"
    job.max_attempts = max(job.max_attempts, job.attempts + 1)
    job.cancel_requested = False
    job.error_code = job.error_message = None
    job.completed_at = None
    if job.type == "convert":
        project = db.get(Project, job.project_id)
        if project:
            project.status = "converting"
    audit(db, user, "job.retry", "job", job.uuid)
    db.commit()
    return job_view(db, job)
