import hashlib
import shutil
import subprocess
import tempfile
import threading
import uuid
from pathlib import Path

from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches
from docxtpl import DocxTemplate
from jinja2 import StrictUndefined
from jinja2.sandbox import SandboxedEnvironment
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.core.config import settings
from app.core.db import SessionLocal
from app.models import Document, Project, Proposal, Section, SectionVersion, Template
from app.modules.documents.service import MIME, safe_path
from app.modules.jobs.service import JobContext, JobFailure
from app.modules.proposals.content import validated

LIBREOFFICE = threading.BoundedSemaphore(1)


def numbering(document, ordered: bool) -> int:
    root = document.part.numbering_part.element
    abstract_id = (
        max([int(value) for value in root.xpath("./w:abstractNum/@w:abstractNumId")], default=-1)
        + 1
    )
    number_id = max([int(value) for value in root.xpath("./w:num/@w:numId")], default=0) + 1
    abstract = OxmlElement("w:abstractNum")
    abstract.set(qn("w:abstractNumId"), str(abstract_id))
    level = OxmlElement("w:lvl")
    level.set(qn("w:ilvl"), "0")
    for tag, value in [
        ("start", "1"),
        ("numFmt", "decimal" if ordered else "bullet"),
        ("lvlText", "%1." if ordered else "•"),
        ("lvlJc", "left"),
    ]:
        element = OxmlElement("w:" + tag)
        element.set(qn("w:val"), value)
        level.append(element)
    abstract.append(level)
    first_number = root.find(qn("w:num"))
    if first_number is None:
        root.append(abstract)
    else:
        first_number.addprevious(abstract)
    number = OxmlElement("w:num")
    number.set(qn("w:numId"), str(number_id))
    reference = OxmlElement("w:abstractNumId")
    reference.set(qn("w:val"), str(abstract_id))
    number.append(reference)
    cleanup = root.find(qn("w:numIdMacAtCleanup"))
    if cleanup is None:
        root.append(number)
    else:
        cleanup.addprevious(number)
    return number_id


def inline(paragraph, children: list[dict]) -> None:
    for node in children:
        run = paragraph.add_run(node["text"])
        marks = {mark["type"] for mark in node.get("marks", [])}
        run.bold = "bold" in marks
        run.italic = "italic" in marks


def append_blocks(document, nodes: list[dict], level: int = 0) -> None:
    for node in nodes:
        kind = node["type"]
        if kind in {"paragraph", "heading"}:
            paragraph = (
                document.add_heading("", node["attrs"]["level"])
                if kind == "heading"
                else document.add_paragraph()
            )
            inline(paragraph, node.get("content", []))
        elif kind in {"bulletList", "orderedList"}:
            number_id = numbering(document, kind == "orderedList")
            for item in node["content"]:
                paragraph = document.add_paragraph()
                props = paragraph._p.get_or_add_pPr()
                num_props = OxmlElement("w:numPr")
                for tag, value in [("ilvl", 0), ("numId", number_id)]:
                    element = OxmlElement("w:" + tag)
                    element.set(qn("w:val"), str(value))
                    num_props.append(element)
                props.append(num_props)
                paragraph.paragraph_format.left_indent = Inches(0.25 * (level + 1))
                paragraph.paragraph_format.first_line_indent = Inches(-0.15)
                inline(paragraph, item["content"][0].get("content", []))
                append_blocks(document, item["content"][1:], level + 1)
        elif kind == "table":
            rows = node["content"]
            table = document.add_table(rows=len(rows), cols=len(rows[0]["content"]))
            table.style = "Table Grid"
            for row_index, row in enumerate(rows):
                for col_index, cell in enumerate(row["content"]):
                    destination = table.cell(row_index, col_index)
                    for index, paragraph in enumerate(cell["content"]):
                        target = (
                            destination.paragraphs[0] if index == 0 else destination.add_paragraph()
                        )
                        inline(target, paragraph.get("content", []))
                        if cell["type"] == "tableHeader":
                            for run in target.runs:
                                run.bold = True


def render_docx(template_path: Path, title: str, sections: dict[str, dict], output: Path) -> None:
    template = DocxTemplate(str(template_path))
    context: dict = {"title": title}
    for key, content in sections.items():
        document = template.new_subdoc()
        append_blocks(document, validated(content).get("content", []))
        context[key] = document
    template.render(
        context,
        jinja_env=SandboxedEnvironment(undefined=StrictUndefined, autoescape=True),
        autoescape=True,
    )
    template.save(str(output))


def convert_pdf(source: Path, destination: Path, context: JobContext | None = None) -> None:
    if not settings.pdf_enabled:
        raise JobFailure("PDF_DISABLED", "PDF export is disabled on this server")
    while not LIBREOFFICE.acquire(timeout=0.5):
        if context:
            with SessionLocal() as db:
                context.owned(db)
    try:
        if context:
            with SessionLocal() as db:
                context.owned(db)
        with tempfile.TemporaryDirectory(prefix="proposal-office-") as directory:
            work = Path(directory)
            profile = (work / "profile").as_uri()
            try:
                subprocess.run(
                    [
                        settings.soffice_path,
                        f"-env:UserInstallation={profile}",
                        "--headless",
                        "--convert-to",
                        "pdf",
                        "--outdir",
                        str(work),
                        str(source.resolve()),
                    ],
                    timeout=settings.pdf_timeout_s,
                    check=True,
                    capture_output=True,
                )
            except subprocess.TimeoutExpired:
                raise JobFailure(
                    "PDF_TIMEOUT", "LibreOffice exceeded its conversion timeout"
                ) from None
            except (OSError, subprocess.CalledProcessError):
                raise JobFailure(
                    "PDF_FAILED", "LibreOffice is unavailable or could not convert the document"
                ) from None
            result = work / (source.stem + ".pdf")
            if not result.is_file() or result.read_bytes()[:5] != b"%PDF-":
                raise JobFailure("PDF_FAILED", "LibreOffice produced no valid PDF")
            shutil.copyfile(result, destination)
    finally:
        LIBREOFFICE.release()


def export_job(context: JobContext) -> dict:
    with SessionLocal() as db:
        job = context.owned(db)
        params, project_id, kind = dict(job.params), job.project_id, job.type
        proposal = db.scalar(select(Proposal).where(Proposal.uuid == params["proposal_uuid"]))
        if not proposal:
            raise JobFailure("PROPOSAL_MISSING", "Proposal is unavailable")
        template = db.get(Template, proposal.template_id)
        assert template
        document = db.get(Document, template.document_id)
        assert document
        template_path = safe_path(document.storage_path)
        sections: dict[str, dict] = {}
        for snapshot in params["versions"]:
            section = db.scalar(
                select(Section).where(
                    Section.uuid == snapshot["section_uuid"], Section.proposal_id == proposal.id
                )
            )
            assert section
            version = db.scalar(
                select(SectionVersion).where(
                    SectionVersion.section_id == section.id,
                    SectionVersion.version_no == snapshot["version"],
                )
            )
            if not version:
                raise JobFailure("VERSION_MISSING", "An export snapshot version is unavailable")
            sections[section.key] = version.content

    def register(db, result):
        path = safe_path(result["path"])
        checksum = hashlib.sha256(path.read_bytes()).hexdigest()
        existing = db.scalar(
            select(Document).where(
                Document.project_id == project_id,
                Document.kind == "export",
                Document.sha256 == checksum,
            )
        )
        if existing:
            path.unlink(missing_ok=True)
            return {"document_uuid": existing.uuid}
        document = Document(
            project_id=project_id,
            kind="export",
            original_name="proposal" + path.suffix,
            storage_path=result["path"],
            mime_type=MIME[path.suffix],
            size_bytes=path.stat().st_size,
            sha256=checksum,
        )
        try:
            with db.begin_nested():
                db.add(document)
                db.flush()
        except IntegrityError:
            path.unlink(missing_ok=True)
            existing = db.scalar(
                select(Document).where(
                    Document.project_id == project_id,
                    Document.kind == "export",
                    Document.sha256 == checksum,
                )
            )
            if not existing:
                raise
            return {"document_uuid": existing.uuid}
        return {"document_uuid": document.uuid}

    def render():
        relative = uuid.uuid4().hex + ".docx"
        output = safe_path(relative)
        try:
            render_docx(template_path, params["title"], sections, output)
        except Exception:
            output.unlink(missing_ok=True)
            raise
        return {"path": relative}

    result = context.checkpoint("render", 60, render, register)
    if kind == "export_pdf":

        def pdf():
            with SessionLocal() as db:
                source = db.scalar(select(Document).where(Document.uuid == result["document_uuid"]))
                assert source
                path = safe_path(source.storage_path)
            relative = uuid.uuid4().hex + ".pdf"
            output = safe_path(relative)
            try:
                convert_pdf(path, output, context)
            except Exception:
                output.unlink(missing_ok=True)
                raise
            return {"path": relative}

        result = context.checkpoint("pdf", 90, pdf, register)

    def finish(db, _):
        current = db.scalars(
            select(Section)
            .where(Section.proposal_id == proposal.id)
            .order_by(Section.id)
            .with_for_update()
        ).all()
        matches = {section.uuid: section.current_version for section in current} == {
            item["section_uuid"]: item["version"] for item in params["versions"]
        }
        project = db.get(Project, project_id)
        assert project
        project.status = "exported" if matches else "in_review"
        return {"document_uuid": result["document_uuid"]}

    return context.checkpoint("finalize", 99, lambda: {}, finish)
