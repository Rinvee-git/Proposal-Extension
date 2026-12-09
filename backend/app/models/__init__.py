import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.mysql import BIGINT
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    __table_args__: Any = {
        "mysql_engine": "InnoDB",
        "mysql_charset": "utf8mb4",
        "mysql_collate": "utf8mb4_0900_ai_ci",
    }


class Record:
    id: Mapped[int] = mapped_column(BIGINT(unsigned=True), primary_key=True, autoincrement=True)
    uuid: Mapped[str] = mapped_column(String(36), unique=True, default=lambda: str(uuid.uuid4()))
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.utc_timestamp())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.utc_timestamp(), onupdate=func.utc_timestamp()
    )


class User(Record, Base):
    __tablename__ = "users"
    __table_args__ = {
        "mysql_engine": "InnoDB",
        "mysql_charset": "utf8mb4",
        "mysql_collate": "utf8mb4_0900_ai_ci",
    }
    email: Mapped[str] = mapped_column(String(254), unique=True)
    google_subject: Mapped[str | None] = mapped_column(
        String(255, collation="utf8mb4_bin"), unique=True
    )
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(20), default="author")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    token_version: Mapped[int] = mapped_column(Integer, default=0)


OPTIONS = Base.__table_args__


class OAuthLoginState(Record, Base):
    __tablename__ = "oauth_login_states"
    __table_args__ = (Index("ix_oauth_state_expiry", "expires_at"), OPTIONS)
    state_hash: Mapped[str] = mapped_column(String(64), unique=True)
    browser_hash: Mapped[str] = mapped_column(String(64))
    nonce_hash: Mapped[str] = mapped_column(String(64))
    code_verifier: Mapped[str] = mapped_column(String(128))
    expires_at: Mapped[datetime] = mapped_column(DateTime)


class Project(Record, Base):
    __tablename__ = "research_projects"
    __table_args__ = (Index("ix_project_owner_status", "owner_id", "status"), OPTIONS)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    title: Mapped[str] = mapped_column(String(255))
    status: Mapped[str] = mapped_column(String(30), default="uploaded")


class Document(Record, Base):
    __tablename__ = "documents"
    __table_args__ = (
        UniqueConstraint("project_id", "sha256", "kind", name="uq_document_hash"),
        OPTIONS,
    )
    project_id: Mapped[int | None] = mapped_column(
        ForeignKey("research_projects.id", ondelete="RESTRICT")
    )
    kind: Mapped[str] = mapped_column(String(20))
    original_name: Mapped[str] = mapped_column(String(255))
    storage_path: Mapped[str] = mapped_column(String(255))
    mime_type: Mapped[str] = mapped_column(String(100))
    size_bytes: Mapped[int] = mapped_column(BIGINT(unsigned=True))
    sha256: Mapped[str] = mapped_column(String(64))


class Extraction(Record, Base):
    __tablename__ = "extractions"
    document_id: Mapped[int] = mapped_column(
        ForeignKey("documents.id", ondelete="CASCADE"), unique=True
    )
    structure: Mapped[dict] = mapped_column(JSON)
    extractor_version: Mapped[str] = mapped_column(String(30), default="v1")


class Template(Record, Base):
    __tablename__ = "templates"
    name: Mapped[str] = mapped_column(String(255))
    version: Mapped[str] = mapped_column(String(40))
    document_id: Mapped[int] = mapped_column(ForeignKey("documents.id", ondelete="RESTRICT"))
    placeholder_schema: Mapped[dict] = mapped_column(JSON)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class Proposal(Record, Base):
    __tablename__ = "proposals"
    project_id: Mapped[int] = mapped_column(
        ForeignKey("research_projects.id", ondelete="RESTRICT"), index=True
    )
    template_id: Mapped[int] = mapped_column(ForeignKey("templates.id", ondelete="RESTRICT"))
    title: Mapped[str] = mapped_column(String(255))
    status: Mapped[str] = mapped_column(String(30), default="in_review")
    placeholder_schema: Mapped[dict] = mapped_column(JSON)


class Job(Record, Base):
    __tablename__ = "conversion_jobs"
    __table_args__ = (Index("ix_job_status_lease", "status", "lease_expires_at"), OPTIONS)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("research_projects.id", ondelete="RESTRICT"), index=True
    )
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    type: Mapped[str] = mapped_column(String(20), default="convert")
    status: Mapped[str] = mapped_column(String(20), default="queued")
    progress: Mapped[int] = mapped_column(Integer, default=0)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    max_attempts: Mapped[int] = mapped_column(Integer, default=3)
    locked_by: Mapped[str | None] = mapped_column(String(80))
    lease_expires_at: Mapped[datetime | None] = mapped_column(DateTime)
    heartbeat_at: Mapped[datetime | None] = mapped_column(DateTime)
    started_at: Mapped[datetime | None] = mapped_column(DateTime)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime)
    error_code: Mapped[str | None] = mapped_column(String(80))
    error_message: Mapped[str | None] = mapped_column(String(500))
    params: Mapped[dict] = mapped_column(JSON, default=dict)
    result: Mapped[dict] = mapped_column(JSON, default=dict)
    cancel_requested: Mapped[bool] = mapped_column(Boolean, default=False)


class JobEvent(Record, Base):
    __tablename__ = "job_events"
    __table_args__ = (Index("ix_job_event_created", "job_id", "created_at"), OPTIONS)
    job_id: Mapped[int] = mapped_column(ForeignKey("conversion_jobs.id", ondelete="CASCADE"))
    step: Mapped[str] = mapped_column(String(80))
    status: Mapped[str] = mapped_column(String(20))
    detail: Mapped[dict] = mapped_column(JSON, default=dict)


class AIRun(Record, Base):
    __tablename__ = "ai_runs"
    job_id: Mapped[int] = mapped_column(
        ForeignKey("conversion_jobs.id", ondelete="CASCADE"), index=True
    )
    provider: Mapped[str] = mapped_column(String(30))
    model: Mapped[str] = mapped_column(String(100))
    prompt_version: Mapped[str] = mapped_column(String(40))
    input_tokens: Mapped[int | None] = mapped_column(Integer)
    output_tokens: Mapped[int | None] = mapped_column(Integer)
    duration_ms: Mapped[int | None] = mapped_column(Integer)
    validation_status: Mapped[str] = mapped_column(String(30))
    retry_count: Mapped[int] = mapped_column(Integer)


class Section(Record, Base):
    __tablename__ = "proposal_sections"
    __table_args__ = (UniqueConstraint("proposal_id", "key", name="uq_section_key"), OPTIONS)
    proposal_id: Mapped[int] = mapped_column(ForeignKey("proposals.id", ondelete="CASCADE"))
    key: Mapped[str] = mapped_column(String(48))
    position: Mapped[int] = mapped_column(Integer)
    content: Mapped[dict] = mapped_column(JSON)
    current_version: Mapped[int] = mapped_column(Integer, default=1)


class SectionVersion(Record, Base):
    __tablename__ = "section_versions"
    __table_args__ = (
        UniqueConstraint("section_id", "version_no", name="uq_section_version"),
        OPTIONS,
    )
    section_id: Mapped[int] = mapped_column(ForeignKey("proposal_sections.id", ondelete="CASCADE"))
    version_no: Mapped[int] = mapped_column(Integer)
    content: Mapped[dict] = mapped_column(JSON)
    source: Mapped[str] = mapped_column(String(10))
    ai_run_id: Mapped[int | None] = mapped_column(ForeignKey("ai_runs.id", ondelete="SET NULL"))


class AuditLog(Record, Base):
    __tablename__ = "audit_log"
    __table_args__ = (Index("ix_audit_entity", "entity_type", "entity_id"), OPTIONS)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    action: Mapped[str] = mapped_column(String(80))
    entity_type: Mapped[str] = mapped_column(String(40))
    entity_id: Mapped[str] = mapped_column(String(36))


class AppSetting(Record, Base):
    __tablename__ = "app_settings"
    key: Mapped[str] = mapped_column(String(80), unique=True)
    value: Mapped[dict] = mapped_column(JSON)
