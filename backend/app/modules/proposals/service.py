from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import fail
from app.core.repository import by_uuid, project_by_id
from app.models import AIRun, Project, Proposal, Section, SectionVersion, User
from app.modules.jobs.service import now
from app.modules.proposals.content import validated


def proposal_access(db: Session, user: User, uuid: str) -> Proposal:
    proposal = by_uuid(db, Proposal, uuid)
    project_by_id(db, user, proposal.project_id)
    return proposal


def section_for(db: Session, proposal_id: int, key: str, lock: bool = False) -> Section:
    statement = select(Section).where(Section.proposal_id == proposal_id, Section.key == key)
    section = db.scalar(statement.with_for_update() if lock else statement)
    if not section:
        fail("NOT_FOUND", "Section not found", 404)
    return section


def save_version(
    db: Session,
    section: Section,
    content: dict,
    source: str,
    base_version: int,
    ai_run_id: int | None = None,
) -> Section:
    if section.current_version != base_version:
        fail("VERSION_CONFLICT", "This section changed; reload before saving", 409)
    section.content = validated(content)
    section.current_version += 1
    db.add(
        SectionVersion(
            section_id=section.id,
            version_no=section.current_version,
            content=content,
            source=source,
            ai_run_id=ai_run_id,
        )
    )
    proposal = db.get(Proposal, section.proposal_id)
    assert proposal
    proposal.updated_at = now()
    proposal.status = "in_review"
    project = db.get(Project, proposal.project_id)
    assert project
    project.updated_at = now()
    project.status = "in_review"
    return section


def section_metadata(db: Session, section: Section) -> dict:
    version = db.scalar(
        select(SectionVersion).where(
            SectionVersion.section_id == section.id,
            SectionVersion.version_no == section.current_version,
        )
    )
    run = db.get(AIRun, version.ai_run_id) if version and version.ai_run_id else None
    return {
        "source": version.source if version else "user",
        "provider": run.provider if run else None,
        "validation_status": run.validation_status if run else "manual",
    }
