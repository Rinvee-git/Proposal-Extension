import hashlib
import json
import shutil
import uuid
from pathlib import Path

from docx import Document as WordDocument
from sqlalchemy import select

from app.core.schemas import PlaceholderSchema
from app.models import Document, Template
from app.modules.documents.service import MIME, safe_path
from app.modules.proposals.content import content_from_paragraphs


def table_defaults(path: Path) -> dict[str, dict]:
    """Expose marked reference grids as editable rectangular TipTap tables."""
    result = {}
    for table in WordDocument(str(path)).tables:
        captions = table._tbl.xpath("./w:tblPr/w:tblCaption/@w:val")
        if not captions or not captions[0].startswith("proposal:"):
            continue
        _, key, first, last = captions[0].split(":")
        start, end = int(first), int(last)
        headers = []
        for column in range(len(table.columns)):
            labels = list(
                dict.fromkeys(
                    row.cells[column].text.strip()
                    for row in table.rows[:start]
                    if row.cells[column].text.strip()
                )
            )
            # Activity-design metadata precedes the actual column heading row.
            if start == 5:
                labels = [table.rows[start - 1].cells[column].text]
            headers.append(" / ".join(labels))

        def cell(value, header=False):
            return {
                "type": "tableHeader" if header else "tableCell",
                "content": content_from_paragraphs([value])["content"],
            }

        rows = [{"type": "tableRow", "content": [cell(label, True) for label in headers]}]
        for row in table.rows[start:end]:
            seen = set()
            cells = []
            for value in row.cells:
                text = "" if value._tc in seen else value.text
                seen.add(value._tc)
                cells.append(cell(text))
            rows.append({"type": "tableRow", "content": cells})
        result[key] = {"type": "table", "content": rows}
    return result


def seed_template(db) -> None:
    # Install the bundled institution format on existing databases as a new
    # immutable version. Earlier proposals keep their original template IDs.
    name, version = "QF-EX02 Extension Proposal", "qf-ex02-v1"
    if db.scalar(select(Template.id).where(Template.name == name, Template.version == version)):
        return
    fixtures = Path(__file__).resolve().parents[3] / "templates/qf-ex02"
    source = fixtures / "template.docx"
    schema = PlaceholderSchema.model_validate(json.loads((fixtures / "schema.json").read_text()))
    from app.modules.templates.router import validate_placeholders, validate_schema

    validate_schema(schema)
    validate_placeholders(source, schema)
    relative = uuid.uuid4().hex + ".docx"
    output = safe_path(relative)
    shutil.copyfile(source, output)
    try:
        document = Document(
            kind="template_input",
            original_name="QF-EX02 Extension Proposal.docx",
            storage_path=relative,
            mime_type=MIME[".docx"],
            size_bytes=output.stat().st_size,
            sha256=hashlib.sha256(output.read_bytes()).hexdigest(),
        )
        db.add(document)
        db.flush()
        db.add(
            Template(
                name=name,
                version=version,
                document_id=document.id,
                placeholder_schema=schema.model_dump(),
            )
        )
        db.commit()
    except Exception:
        db.rollback()
        output.unlink(missing_ok=True)
        raise
