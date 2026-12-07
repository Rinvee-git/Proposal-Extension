from fastapi import APIRouter
from sqlalchemy import select

from app.core.config import settings
from app.core.errors import fail
from app.core.repository import audit, project_access
from app.models import Document, Job, Project
from app.modules.auth.service import DB, CurrentUser
from app.modules.documents.extraction import Structure, extraction_for
from app.modules.jobs.service import JobFailure

router = APIRouter(tags=["extraction"])


def latest_source(db, project_id: int) -> Document:
    document = db.scalar(
        select(Document)
        .where(Document.project_id == project_id, Document.kind == "source")
        .order_by(Document.id.desc())
        .limit(1)
    )
    if not document:
        fail("SOURCE_REQUIRED", "Upload a source document first", 409)
    return document


@router.get("/projects/{uuid}/extraction", response_model=Structure)
def preview(uuid: str, user: CurrentUser, db: DB):
    project = project_access(db, user, uuid)
    # Serialize lazy extraction/correction/conversion selection for this project.
    db.scalar(select(Project).where(Project.id == project.id).with_for_update())
    try:
        value = extraction_for(db, latest_source(db, project.id))
        db.commit()
        return value.structure
    except JobFailure as exc:
        fail(exc.code, exc.message)


@router.put("/projects/{uuid}/extraction", response_model=Structure)
def correct(uuid: str, body: Structure, user: CurrentUser, db: DB):
    project = project_access(db, user, uuid)
    db.scalar(select(Project).where(Project.id == project.id).with_for_update())
    if db.scalar(
        select(Job.id)
        .where(
            Job.project_id == project.id,
            Job.type == "convert",
            Job.status.in_(["running", "queued"]),
        )
        .limit(1)
    ):
        fail(
            "CONVERSION_RUNNING",
            "Wait for the current conversion before correcting extraction",
            409,
        )
    if len(body.model_dump_json()) > settings.max_extracted_chars * 4:
        fail("EXTRACTION_TOO_LARGE", "Corrected structure exceeds the configured limit", 413)
    extraction = extraction_for(db, latest_source(db, project.id))
    extraction.structure = body.model_dump()
    audit(db, user, "extraction.correct", "project", project.uuid)
    db.commit()
    return extraction.structure
