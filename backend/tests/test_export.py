from io import BytesIO
from pathlib import Path

import pymupdf
import pytest
from docx import Document
from test_conversion import run_job, setup_conversion
from test_storage import FIXTURES

from app.core.config import settings
from app.modules.export.service import convert_pdf, export_job, render_docx
from app.modules.jobs.service import claim, execute
from app.modules.proposals.content import content_from_paragraphs


def rich_content():
    def text(value):
        return {"type": "text", "text": value}

    def paragraph(value):
        return {"type": "paragraph", "content": [text(value)]}

    return {
        "type": "doc",
        "content": [
            {"type": "heading", "attrs": {"level": 2}, "content": [text("Heading")]},
            {
                "type": "paragraph",
                "content": [
                    {
                        "type": "text",
                        "text": "Bold & italic <safe>",
                        "marks": [{"type": "bold"}, {"type": "italic"}],
                    }
                ],
            },
            {
                "type": "bulletList",
                "content": [{"type": "listItem", "content": [paragraph("Bullet")]}],
            },
            {
                "type": "orderedList",
                "attrs": {"start": 1},
                "content": [{"type": "listItem", "content": [paragraph("Numbered")]}],
            },
            {
                "type": "table",
                "content": [
                    {
                        "type": "tableRow",
                        "content": [
                            {"type": "tableHeader", "content": [paragraph("Header")]},
                            {"type": "tableCell", "content": [paragraph("Value")]},
                        ],
                    }
                ],
            },
        ],
    }


def test_restricted_word_roundtrip(tmp_path):
    output = tmp_path / "proposal.docx"
    keys = ["rationale", "objectives", "target_beneficiaries", "activities", "budget", "evaluation"]
    render_docx(
        FIXTURES / "sample_template.docx",
        "Safe <title> & review",
        {key: rich_content() for key in keys},
        output,
    )
    document = Document(output)
    assert document.paragraphs[0].text == "Safe <title> & review"
    assert len(document.tables) == 6
    assert document.tables[0].cell(0, 1).text == "Value"
    bold = next(
        paragraph for paragraph in document.paragraphs if paragraph.text == "Bold & italic <safe>"
    )
    assert bold.runs[0].bold and bold.runs[0].italic
    assert document.part.numbering_part.element.xpath("./w:num")


@pytest.mark.mysql
def test_export_uses_queued_version_snapshot(mysql):
    _, job = setup_conversion(mysql)
    proposal = run_job(mysql, job)["result"]["proposal_uuid"]
    url = f"/api/v1/proposals/{proposal}"
    versions = {s["key"]: s["current_version"] for s in mysql.get(url).json()["sections"]}
    assert (
        mysql.post(url + "/exports", json={"format": "docx"}).json()["error"]["code"]
        == "REVIEW_REQUIRED"
    )
    stale = mysql.post(
        url + "/exports", json={"format": "docx", "human_reviewed": True, "reviewed_versions": {}}
    )
    assert stale.status_code == 409 and stale.json()["error"]["code"] == "REVIEW_STALE"
    export = mysql.post(
        url + "/exports",
        json={"format": "docx", "human_reviewed": True, "reviewed_versions": versions},
    )
    assert export.status_code == 202, export.text
    mysql.put(
        url + "/sections/rationale",
        json={
            "content": content_from_paragraphs(["Later edit must not change queued export"]),
            "base_version": 1,
        },
    )
    rejected = mysql.post(
        url + "/exports",
        json={"format": "docx", "human_reviewed": True, "reviewed_versions": versions},
    )
    assert rejected.status_code == 409 and rejected.json()["error"]["code"] == "REVIEW_STALE"
    from sqlalchemy import select

    from app.core.db import SessionLocal
    from app.models import AuditLog, Job

    with SessionLocal() as db:
        queued = db.scalar(select(Job).where(Job.uuid == export.json()["uuid"]))
        assert queued.params["reviewed_by"] == mysql.get("/api/v1/auth/me").json()["uuid"]
        assert db.scalar(
            select(AuditLog).where(
                AuditLog.action == "export.reviewed", AuditLog.entity_id == queued.uuid
            )
        )
    execute(*claim(), {"export_docx": export_job})
    completed = mysql.get(f"/api/v1/jobs/{export.json()['uuid']}").json()
    assert completed["status"] == "succeeded", completed
    download = mysql.get(f"/api/v1/documents/{completed['result']['document_uuid']}/download")
    document = Document(BytesIO(download.content))
    assert "Later edit must not change queued export" not in "\n".join(
        p.text for p in document.paragraphs
    )
    assert mysql.get("/api/v1/projects/stats").json()["awaiting_review"] == 1
    assert (
        mysql.post(url + "/exports", json={"format": "pdf"}).json()["error"]["code"]
        == "PDF_DISABLED"
    )


@pytest.mark.libreoffice
def test_real_libreoffice(tmp_path, monkeypatch):
    import shutil

    executable = shutil.which("soffice")
    windows = Path("C:/Program Files/LibreOffice/program/soffice.exe")
    if not executable and windows.exists():
        executable = str(windows)
    if not executable:
        pytest.skip("LibreOffice not installed")
    monkeypatch.setattr(settings, "pdf_enabled", True)
    monkeypatch.setattr(settings, "soffice_path", executable)
    output = tmp_path / "proposal.pdf"
    source = tmp_path / "rich.docx"
    keys = ["rationale", "objectives", "target_beneficiaries", "activities", "budget", "evaluation"]
    render_docx(
        FIXTURES / "sample_template.docx",
        "Community water research",
        {key: rich_content() for key in keys},
        source,
    )
    convert_pdf(source, output)
    with pymupdf.open(output) as pdf:
        assert len(pdf) > 0
        text = "".join(page.get_text() for page in pdf)
        assert "water" in text.lower()
        assert "Bold & italic <safe>" in text
        assert "Numbered" in text and "Header" in text


def test_pdf_concurrency_limit_and_timeout(tmp_path, monkeypatch):
    import subprocess
    import threading
    import time
    from concurrent.futures import ThreadPoolExecutor

    from app.modules.jobs.service import JobFailure

    monkeypatch.setattr(settings, "pdf_enabled", True)
    active = 0
    peak = 0
    lock = threading.Lock()

    def fake_run(arguments, **kwargs):
        nonlocal active, peak
        with lock:
            active += 1
            peak = max(peak, active)
        time.sleep(0.05)
        directory = Path(arguments[arguments.index("--outdir") + 1])
        (directory / (Path(arguments[-1]).stem + ".pdf")).write_bytes(b"%PDF-test")
        with lock:
            active -= 1

    monkeypatch.setattr(subprocess, "run", fake_run)
    with ThreadPoolExecutor(max_workers=3) as pool:
        list(
            pool.map(
                lambda index: convert_pdf(FIXTURES / "research.docx", tmp_path / f"{index}.pdf"),
                range(3),
            )
        )
    assert peak == 1

    def timeout(*args, **kwargs):
        raise subprocess.TimeoutExpired("soffice", 1)

    monkeypatch.setattr(subprocess, "run", timeout)
    with pytest.raises(JobFailure, match="PDF_TIMEOUT"):
        convert_pdf(FIXTURES / "research.docx", tmp_path / "timeout.pdf")
    monkeypatch.setattr(subprocess, "run", fake_run)
    convert_pdf(FIXTURES / "research.docx", tmp_path / "after-timeout.pdf")


@pytest.mark.mysql
def test_legacy_export_retry_requires_review(mysql):
    from sqlalchemy import select

    from app.core.db import SessionLocal
    from app.models import Job

    _, conversion = setup_conversion(mysql)
    proposal_uuid = run_job(mysql, conversion)["result"]["proposal_uuid"]
    url = f"/api/v1/proposals/{proposal_uuid}"
    proposal = mysql.get(url).json()
    queued = mysql.post(
        url + "/exports",
        json={
            "format": "docx",
            "human_reviewed": True,
            "reviewed_versions": {s["key"]: s["current_version"] for s in proposal["sections"]},
        },
    ).json()
    with SessionLocal.begin() as db:
        job = db.scalar(select(Job).where(Job.uuid == queued["uuid"]))
        # Represent a failed job from an earlier release, before review was recorded.
        job.params = {key: value for key, value in job.params.items() if key != "reviewed_by"}
        job.status = "failed"
    assert mysql.post(f"/api/v1/jobs/{queued['uuid']}/retry").status_code == 200
    execute(*claim(), {"export_docx": export_job})
    failed = mysql.get(f"/api/v1/jobs/{queued['uuid']}").json()
    assert failed["status"] == "failed"
    assert failed["error_code"] == "REVIEW_REQUIRED"
    assert not any(e["step"] in {"render", "pdf", "finalize"} for e in failed["events"])
