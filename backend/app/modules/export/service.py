import hashlib
import re
import shutil
import subprocess
import tempfile
import threading
import uuid
from copy import deepcopy
from pathlib import Path
from typing import cast
from zipfile import ZipFile

from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.oxml.text.paragraph import CT_P
from docx.shared import Inches
from docxtpl import DocxTemplate
from jinja2 import StrictUndefined
from jinja2.sandbox import SandboxedEnvironment
from lxml import etree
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


def plain_text(node: dict) -> str:
    if node.get("type") == "text":
        return node["text"]
    separator = "" if node.get("type") in {"paragraph", "heading"} else "\n"
    return separator.join(plain_text(child) for child in node.get("content", []))


def bind_template_tables(template, sections: dict[str, dict]) -> dict[str, dict]:
    """Fill institution grids marked proposal:key:start:end, retaining their furniture.

    Only the first editor table is consumed; prose and further tables stay in the
    section slot. start:end identifies the replaceable body rows, excluding the
    retained header/footer rows. Blank drafts retain the original empty grid.
    """
    result = deepcopy(sections)
    for table in template.docx.tables:
        captions = table._tbl.xpath("./w:tblPr/w:tblCaption/@w:val")
        if not captions or not captions[0].startswith("proposal:"):
            continue
        _, key, first, last = captions[0].split(":")
        if key not in result:
            raise ValueError("Template table key is missing from sections")
        nodes = result[key].get("content", [])
        node = next((item for item in nodes if item["type"] == "table"), None)
        if node is None:
            continue
        start, end = int(first), int(last)
        if not 0 <= start < end <= len(table.rows):
            raise ValueError("Invalid template table body range")
        rows = node["content"]
        if all(cell["type"] == "tableHeader" for cell in rows[0]["content"]):
            rows = rows[1:]
        columns = len(table.columns)
        if any(len(row["content"]) != columns for row in rows):
            raise ValueError(f"{key} requires a {columns}-column table")
        # Filled grids must participate in page flow; the source's floating budget
        # table can otherwise paint through the footer when its body expands.
        for position in table._tbl.xpath("./w:tblPr/w:tblpPr"):
            position.getparent().remove(position)
        for header in table.rows[:start]:
            props = header._tr.get_or_add_trPr()
            if props.find(qn("w:tblHeader")) is None:
                props.append(OxmlElement("w:tblHeader"))
        # A nonmerged data row preserves the reference cell widths/borders.
        prototype = next(
            (deepcopy(row._tr) for row in table.rows[start:end] if len(row._tr.tc_lst) == columns),
            None,
        )
        if prototype is None:
            raise ValueError("Template needs an unmerged body row")
        anchor = table.rows[start]._tr
        for row in rows:
            clone = deepcopy(prototype)
            props = clone.get_or_add_trPr()
            if props.find(qn("w:cantSplit")) is None:
                props.append(OxmlElement("w:cantSplit"))
            for cell, value in zip(clone.tc_lst, row["content"], strict=True):
                paragraph = cell.p_lst[0]
                for child in list(cell):
                    if child.tag != qn("w:tcPr"):
                        cell.remove(child)
                cell.append(paragraph)
                for child in list(paragraph):
                    if child.tag != qn("w:pPr"):
                        paragraph.remove(child)
                from docx.text.paragraph import Paragraph

                target = Paragraph(paragraph, table)
                for index, block in enumerate(value["content"]):
                    if index:
                        target = Paragraph(cast(CT_P, OxmlElement("w:p")), table)
                        cell.append(target._p)
                    # Empty source cells include large placeholder indents. Filled
                    # text needs the usable cell width, while retaining its style.
                    target.paragraph_format.left_indent = 0
                    target.paragraph_format.right_indent = 0
                    target.paragraph_format.first_line_indent = 0
                    inline(target, block.get("content", []))
            anchor.addprevious(clone)
        for row in list(table._tbl.tr_lst)[len(rows) + start : len(rows) + end]:
            table._tbl.remove(row)
        nodes.remove(node)
    return result


def render_docx(template_path: Path, title: str, sections: dict[str, dict], output: Path) -> None:
    template = DocxTemplate(str(template_path))
    template.init_docx()
    sections = {key: validated(value) for key, value in sections.items()}
    sections = bind_template_tables(template, sections)
    # Inline form fields use escaped plain text, retaining the source run styling.
    # Narrative placeholders continue to use rich Word subdocuments.
    with ZipFile(template_path) as archive:
        text = "".join(
            "".join(etree.fromstring(archive.read(name)).itertext())
            for name in archive.namelist()
            if name.startswith("word/") and name.endswith(".xml")
        )
    paragraph_keys = set(re.findall(r"\{\{p\s+(\w+)\s*\}\}", text))
    context: dict = {"title": title}
    for key, content in sections.items():
        if key not in paragraph_keys:
            context[key] = plain_text(content)
            continue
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
        if not params.get("reviewed_by"):
            raise JobFailure("REVIEW_REQUIRED", "Review the proposal and queue a new export")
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
