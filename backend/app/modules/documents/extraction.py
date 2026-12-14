import hashlib
import json
from pathlib import Path

import pymupdf
from docx import Document as WordDocument
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import Document, Extraction
from app.modules.documents.service import safe_path
from app.modules.jobs.service import JobFailure


class Block(BaseModel):
    type: str
    text: str = Field(max_length=500_000)
    level: int | None = None
    rows: list[list[str]] | None = None


class Structure(BaseModel):
    title: str = Field("", max_length=1000)
    objectives: str = Field("", max_length=100_000)
    methods: str = Field("", max_length=100_000)
    findings: str = Field("", max_length=100_000)
    recommendations: str = Field("", max_length=100_000)
    blocks: list[Block] = Field(default_factory=list, max_length=20000)


def structure_digest(structure: dict) -> str:
    return hashlib.sha256(
        json.dumps(structure, sort_keys=True, ensure_ascii=False).encode()
    ).hexdigest()


def extract(path: Path) -> dict:
    blocks: list[dict] = []
    try:
        if path.suffix.lower() == ".pdf":
            with pymupdf.open(path) as pdf:
                if pdf.is_encrypted:
                    raise JobFailure("ENCRYPTED_PDF", "Password-protected PDFs are unsupported")
                if len(pdf) > 2000:
                    raise JobFailure("PDF_TOO_LONG", "PDF exceeds the page limit")
                length = 0
                for page in pdf:
                    text = page.get_text("text").strip()
                    length += len(text)
                    if length > settings.max_extracted_chars:
                        raise JobFailure(
                            "DOCUMENT_TOO_LONG", "Extracted text exceeds the configured limit"
                        )
                    if text:
                        blocks.append({"type": "paragraph", "text": text})
            if not blocks:
                raise JobFailure(
                    "SCANNED_PDF", "No extractable text; scanned PDFs require OCR before upload"
                )
        else:
            document = WordDocument(str(path))
            for block in document.iter_inner_content():
                if hasattr(block, "rows"):
                    rows = [[cell.text for cell in row.cells] for row in block.rows]
                    blocks.append(
                        {
                            "type": "table",
                            "rows": rows,
                            "text": "\n".join(" | ".join(row) for row in rows),
                        }
                    )
                else:
                    text = block.text.strip()
                    if not text:
                        continue
                    style = block.style.name if block.style else ""
                    level = (
                        int(style[-1])
                        if style.startswith("Heading ") and style[-1:].isdigit()
                        else None
                    )
                    kind = (
                        "heading"
                        if level or style == "Title"
                        else (
                            "list"
                            if "List" in style or block._p.xpath("./w:pPr/w:numPr")
                            else "paragraph"
                        )
                    )
                    blocks.append({"type": kind, "text": text, "level": level})
        if sum(len(block["text"]) for block in blocks) > settings.max_extracted_chars:
            raise JobFailure("DOCUMENT_TOO_LONG", "Extracted text exceeds the configured limit")
        if not blocks:
            raise JobFailure("EMPTY_DOCUMENT", "No extractable document content")
        values: dict = {"title": blocks[0]["text"][:1000], "blocks": blocks}
        active = None
        for extracted_block in blocks:
            lower = extracted_block["text"].lower().strip(":. ")
            detected = next(
                (
                    key
                    for key, labels in {
                        "objectives": ["objective", "objectives", "aims"],
                        "methods": ["methods", "methodology"],
                        "findings": ["findings", "results"],
                        "recommendations": ["recommendations", "conclusions"],
                    }.items()
                    if lower in labels
                ),
                None,
            )
            if detected:
                active = detected
            elif extracted_block.get("type") == "heading":
                active = None
            elif active:
                values[active] = (values.get(active, "") + "\n" + extracted_block["text"]).strip()[
                    :100_000
                ]
        return Structure.model_validate(values).model_dump()
    except JobFailure:
        raise
    except Exception:
        raise JobFailure(
            "EXTRACTION_FAILED", "Document could not be parsed; check its format"
        ) from None


def extraction_for(db: Session, document: Document) -> Extraction:
    existing = db.scalar(select(Extraction).where(Extraction.document_id == document.id))
    if existing:
        return existing
    value = Extraction(document_id=document.id, structure=extract(safe_path(document.storage_path)))
    db.add(value)
    db.flush()
    return value


def chunk_structure(structure: dict, limit: int) -> list[str]:
    # Corrections take priority over the original blocks and are explicitly labeled.
    corrected = "\n".join(
        f"{key}: {structure.get(key, '')}"
        for key in ["title", "objectives", "methods", "findings", "recommendations"]
    )
    original = "\n".join(block.get("text", "") for block in structure.get("blocks", []))
    text = "REVIEWED STRUCTURE\n" + corrected + "\nORIGINAL SOURCE\n" + original
    return [text[start : start + limit] for start in range(0, len(text), limit)]
