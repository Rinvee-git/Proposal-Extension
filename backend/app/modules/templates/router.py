import json
import re
import zipfile

from docxtpl import DocxTemplate
from fastapi import APIRouter, Form, Query, UploadFile
from lxml import etree
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import select

from app.core.errors import fail
from app.core.repository import audit, by_uuid, paginate
from app.core.schemas import Page, PlaceholderSchema, TemplateView
from app.models import Proposal, Template
from app.modules.auth.policy import can
from app.modules.auth.service import DB, TemplateManager, TemplateReader
from app.modules.documents.service import safe_path, store_upload

router = APIRouter(prefix="/templates", tags=["templates"])


def validate_schema(schema: PlaceholderSchema) -> None:
    keys = [section.key for section in schema.sections]
    if len(keys) != len(set(keys)) or "title" in keys:
        fail("INVALID_SCHEMA", "Section keys must be unique and cannot be title")


def validate_placeholders(path, schema: PlaceholderSchema) -> None:
    expected = {"title", *(section.key for section in schema.sections)}
    # Institution templates are data. Only simple named placeholders are needed;
    # reject executable Jinja expressions/control flow even for administrators.
    with zipfile.ZipFile(path) as archive:
        for name in archive.namelist():
            if not name.endswith((".xml", ".rels")):
                continue
            try:
                xml = etree.fromstring(
                    archive.read(name), etree.XMLParser(resolve_entities=False, no_network=True)
                )
            except etree.XMLSyntaxError:
                fail("INVALID_TEMPLATE", "Template contains invalid XML")
            if any(element.get("TargetMode") == "External" for element in xml.iter()):
                fail("INVALID_TEMPLATE", "External template relationships are not supported")
            text = "".join(xml.itertext())
            if "{%" in text or "{#" in text:
                fail("INVALID_TEMPLATE", "Template control flow and comments are not supported")
            for expression in re.findall(r"\{\{(.*?)\}\}", text, re.DOTALL):
                value = expression.strip()
                if value in expected:
                    continue
                if not value.startswith("p ") or value[2:].strip() not in expected - {"title"}:
                    fail("INVALID_TEMPLATE", "Use title and paragraph section placeholders only")
    try:
        variables = DocxTemplate(str(path)).get_undeclared_template_variables()
    except Exception:
        fail("INVALID_TEMPLATE", "Template placeholders could not be read")
    if variables != expected:
        fail(
            "INVALID_TEMPLATE",
            "Template placeholders must exactly match title and the section schema",
        )


class TemplatePatch(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=255)
    is_active: bool | None = None
    placeholder_schema: PlaceholderSchema | None = None


@router.get("", response_model=Page[TemplateView])
def templates(
    user: TemplateReader,
    db: DB,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    statement = select(Template).order_by(Template.id.desc())
    if not can(user.role, "templates.manage"):
        statement = statement.where(Template.is_active.is_(True))
    return paginate(db, statement, page, page_size)


@router.post("", response_model=TemplateView, status_code=201)
async def create(
    file: UploadFile,
    user: TemplateManager,
    db: DB,
    name: str = Form(min_length=1, max_length=255),
    version: str = Form(min_length=1, max_length=40),
    placeholder_schema: str = Form(),
):
    try:
        schema = PlaceholderSchema.model_validate(json.loads(placeholder_schema))
    except (ValueError, ValidationError):
        fail("INVALID_SCHEMA", "Provide a JSON object with valid sections")
    validate_schema(schema)
    document = await store_upload(file, "template_input", None)
    try:
        validate_placeholders(safe_path(document.storage_path), schema)
        db.add(document)
        db.flush()
        template = Template(
            name=name,
            version=version,
            document_id=document.id,
            placeholder_schema=schema.model_dump(),
        )
        db.add(template)
        db.flush()
        audit(db, user, "template.create", "template", template.uuid)
        db.commit()
    except Exception:
        db.rollback()
        safe_path(document.storage_path).unlink(missing_ok=True)
        raise
    return template


@router.patch("/{uuid}", response_model=TemplateView)
def update(uuid: str, body: TemplatePatch, user: TemplateManager, db: DB):
    template = by_uuid(db, Template, uuid, lock=True)
    if (
        body.placeholder_schema
        and body.placeholder_schema.model_dump() != template.placeholder_schema
    ):
        if db.scalar(select(Proposal.id).where(Proposal.template_id == template.id).limit(1)):
            fail("TEMPLATE_IN_USE", "Upload a new template version to change a used schema", 409)
        validate_schema(body.placeholder_schema)
        from app.models import Document

        document = db.get(Document, template.document_id)
        assert document
        validate_placeholders(safe_path(document.storage_path), body.placeholder_schema)
        template.placeholder_schema = body.placeholder_schema.model_dump()
    if body.name is not None:
        template.name = body.name
    if body.is_active is not None:
        template.is_active = body.is_active
    audit(db, user, "template.update", "template", template.uuid)
    db.commit()
    return template
