from datetime import datetime

from fastapi import APIRouter, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select

from app.core.errors import fail
from app.core.repository import audit
from app.core.schemas import Page, PlaceholderSchema, View
from app.models import Section, SectionVersion
from app.modules.auth.service import DB, CurrentUser
from app.modules.proposals.content import validated
from app.modules.proposals.service import (
    proposal_access,
    save_version,
    section_for,
    section_metadata,
)

router = APIRouter(prefix="/proposals", tags=["proposals"])


class SectionView(View):
    key: str
    position: int
    content: dict
    current_version: int
    source: str = "user"
    provider: str | None = None
    validation_status: str = "manual"


class ProposalView(View):
    title: str
    status: str
    placeholder_schema: PlaceholderSchema
    sections: list[SectionView]


class SectionSave(BaseModel):
    content: dict
    base_version: int = Field(ge=1)


class Restore(BaseModel):
    base_version: int = Field(ge=1)


class VersionView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    version_no: int
    content: dict
    source: str
    created_at: datetime


def section_view(db, section) -> SectionView:
    return SectionView.model_validate(section).model_copy(update=section_metadata(db, section))


@router.get("/{uuid}", response_model=ProposalView)
def get_proposal(uuid: str, user: CurrentUser, db: DB):
    proposal = proposal_access(db, user, uuid)
    return {
        **{
            key: getattr(proposal, key)
            for key in ["uuid", "created_at", "updated_at", "title", "status", "placeholder_schema"]
        },
        "sections": [
            section_view(db, section)
            for section in db.scalars(
                select(Section).where(Section.proposal_id == proposal.id).order_by(Section.position)
            )
        ],
    }


@router.get("/{uuid}/sections/{key}", response_model=SectionView)
def get_section(uuid: str, key: str, user: CurrentUser, db: DB):
    return section_view(db, section_for(db, proposal_access(db, user, uuid).id, key))


@router.put("/{uuid}/sections/{key}", response_model=SectionView)
def save(uuid: str, key: str, body: SectionSave, user: CurrentUser, db: DB):
    proposal = proposal_access(db, user, uuid)
    section = section_for(db, proposal.id, key, lock=True)
    save_version(db, section, validated(body.content), "user", body.base_version)
    audit(db, user, "section.save", "section", section.uuid)
    db.commit()
    return section_view(db, section)


@router.get("/{uuid}/sections/{key}/versions", response_model=Page[VersionView])
def versions(
    uuid: str,
    key: str,
    user: CurrentUser,
    db: DB,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    from app.core.repository import paginate

    section = section_for(db, proposal_access(db, user, uuid).id, key)
    return paginate(
        db,
        select(SectionVersion)
        .where(SectionVersion.section_id == section.id)
        .order_by(SectionVersion.version_no.desc()),
        page,
        page_size,
    )


@router.post("/{uuid}/sections/{key}/restore/{version}", response_model=SectionView)
def restore(uuid: str, key: str, version: int, body: Restore, user: CurrentUser, db: DB):
    section = section_for(db, proposal_access(db, user, uuid).id, key, lock=True)
    previous = db.scalar(
        select(SectionVersion).where(
            SectionVersion.section_id == section.id, SectionVersion.version_no == version
        )
    )
    if not previous:
        fail("NOT_FOUND", "Version not found", 404)
    save_version(db, section, previous.content, "user", body.base_version)
    audit(db, user, "section.restore", "section", section.uuid)
    db.commit()
    return section_view(db, section)
