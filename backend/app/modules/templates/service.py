import hashlib
import json
import shutil
import uuid
from pathlib import Path

from sqlalchemy import select

from app.core.schemas import PlaceholderSchema
from app.models import Document, Template
from app.modules.documents.service import MIME, safe_path


def seed_template(db) -> None:
    if db.scalar(select(Template.id).limit(1)):
        return
    fixtures = Path(__file__).resolve().parents[3] / "tests/fixtures"
    source = fixtures / "sample_template.docx"
    schema = PlaceholderSchema.model_validate(
        json.loads((fixtures / "placeholder_schema.json").read_text())
    )
    relative = uuid.uuid4().hex + ".docx"
    output = safe_path(relative)
    shutil.copyfile(source, output)
    try:
        document = Document(
            kind="template_input",
            original_name="sample_template.docx",
            storage_path=relative,
            mime_type=MIME[".docx"],
            size_bytes=output.stat().st_size,
            sha256=hashlib.sha256(output.read_bytes()).hexdigest(),
        )
        db.add(document)
        db.flush()
        db.add(
            Template(
                name="Extension proposal",
                version="sample-v1",
                document_id=document.id,
                placeholder_schema=schema.model_dump(),
            )
        )
        db.commit()
    except Exception:
        db.rollback()
        output.unlink(missing_ok=True)
        raise
