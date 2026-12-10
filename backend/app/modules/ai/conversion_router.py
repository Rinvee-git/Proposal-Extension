from fastapi import APIRouter
from pydantic import BaseModel
from sqlalchemy import select

from app.core.errors import fail
from app.core.repository import audit, by_uuid, project_access
from app.models import Job, Project, Template
from app.modules.ai.ollama import selected_model
from app.modules.ai.router import configured_providers
from app.modules.auth.service import DB, CurrentUser
from app.modules.documents.extraction import extraction_for, structure_digest
from app.modules.documents.extraction_router import latest_source
from app.modules.jobs.router import JobView
from app.modules.proposals.service import proposal_access, section_for

router = APIRouter(tags=["conversion"])


class ConversionRequest(BaseModel):
    template_uuid: str
    provider: str = "disabled"


class RegenerateRequest(BaseModel):
    provider: str
    base_version: int


def enqueue(db, user, project, template, kind, extra=None):
    db.scalar(select(Project).where(Project.id == project.id).with_for_update())
    if db.scalar(
        select(Job.id)
        .where(
            Job.project_id == project.id,
            Job.type == "convert",
            Job.status.in_(["queued", "running"]),
        )
        .limit(1)
    ):
        fail("CONVERSION_RUNNING", "This project already has a conversion in progress", 409)
    if kind not in configured_providers(db):
        fail("PROVIDER_UNAVAILABLE", "Choose an authorized configured provider")
    document = latest_source(db, project.id)
    extraction = extraction_for(db, document)
    job = Job(
        project_id=project.id,
        owner_id=user.id,
        type="convert",
        params={
            "template_uuid": template.uuid,
            "document_uuid": document.uuid,
            "provider": kind,
            **({"ollama_model": selected_model(db)} if kind == "ollama" else {}),
            "extraction_sha256": structure_digest(extraction.structure),
            **(extra or {}),
        },
    )
    db.add(job)
    db.flush()
    project.status = "converting"
    audit(
        db,
        user,
        "external_ai.transfer" if kind == "external" else "conversion.start",
        "job",
        job.uuid,
    )
    db.commit()
    return job


@router.post("/projects/{uuid}/conversions", response_model=JobView, status_code=202)
def start(uuid: str, body: ConversionRequest, user: CurrentUser, db: DB):
    project = project_access(db, user, uuid)
    template = by_uuid(db, Template, body.template_uuid)
    if not template.is_active:
        fail("TEMPLATE_INACTIVE", "Choose an active template")
    return enqueue(db, user, project, template, body.provider)


@router.post("/proposals/{uuid}/sections/{key}/regenerate", response_model=JobView, status_code=202)
def regenerate(uuid: str, key: str, body: RegenerateRequest, user: CurrentUser, db: DB):
    proposal = proposal_access(db, user, uuid)
    section = section_for(db, proposal.id, key)
    if body.base_version != section.current_version:
        fail("VERSION_CONFLICT", "Reload this section before regenerating", 409)
    project = db.get(Project, proposal.project_id)
    template = db.get(Template, proposal.template_id)
    return enqueue(
        db,
        user,
        project,
        template,
        body.provider,
        {"proposal_uuid": proposal.uuid, "section_key": key, "base_version": body.base_version},
    )
