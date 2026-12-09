from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel, Field, StrictBool
from sqlalchemy import select

from app.core.config import settings
from app.core.errors import fail
from app.core.repository import audit
from app.models import Job, Section
from app.modules.auth.service import DB, CurrentUser
from app.modules.jobs.router import JobView
from app.modules.proposals.service import proposal_access

router = APIRouter(tags=["export"])


class ExportRequest(BaseModel):
    format: Literal["docx", "pdf"]
    human_reviewed: StrictBool = False
    reviewed_versions: dict[str, int] = Field(default_factory=dict, max_length=100)


@router.post("/proposals/{uuid}/exports", response_model=JobView, status_code=202)
def export(uuid: str, body: ExportRequest, user: CurrentUser, db: DB):
    proposal = proposal_access(db, user, uuid)
    if body.format == "pdf" and not settings.pdf_enabled:
        fail("PDF_DISABLED", "PDF export is disabled on this server")
    sections = db.scalars(
        select(Section)
        .where(Section.proposal_id == proposal.id)
        .order_by(Section.position)
        .with_for_update()
    ).all()
    if len(sections) != len(proposal.placeholder_schema["sections"]):
        fail("INCOMPLETE_PROPOSAL", "Wait for drafting to finish before exporting", 409)
    if not body.human_reviewed:
        fail("REVIEW_REQUIRED", "Review every proposal section before confirming export", 409)
    if body.reviewed_versions != {section.key: section.current_version for section in sections}:
        fail("REVIEW_STALE", "Sections changed or the review is incomplete. Review again", 409)
    job = Job(
        project_id=proposal.project_id,
        owner_id=user.id,
        type="export_" + body.format,
        params={
            "proposal_uuid": proposal.uuid,
            "title": proposal.title,
            "reviewed_by": user.uuid,
            "versions": [
                {"section_uuid": section.uuid, "version": section.current_version}
                for section in sections
            ],
        },
    )
    db.add(job)
    db.flush()
    audit(db, user, "export.reviewed", "job", job.uuid)
    audit(db, user, "export.start", "job", job.uuid)
    db.commit()
    return job
