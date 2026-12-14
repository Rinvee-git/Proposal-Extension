from io import BytesIO
from zipfile import ZIP_DEFLATED, ZipFile

import pytest
from docx import Document
from sqlalchemy import func, select
from test_conversion import run_job, setup_conversion
from test_storage import SCHEMA

from app.core.config import settings
from app.core.db import SessionLocal
from app.models import AIRun, Job
from app.modules.ai import pipeline
from app.modules.ai.service import Draft, StubProvider
from app.modules.auth.router import attempts
from app.modules.documents.service import safe_path
from app.modules.jobs.service import claim, execute


@pytest.mark.mysql
def test_revocation_role_checks_and_login_throttle(mysql):
    cookie = mysql.cookies.get("access_token")
    assert mysql.post("/api/v1/auth/logout").status_code == 200
    assert (
        mysql.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {cookie}"}).status_code
        == 401
    )
    mysql.post(
        "/api/v1/auth/login",
        json={"email": "author@example.org", "password": "testing-password-123"},
    )
    assert (
        mysql.patch(
            "/api/v1/settings",
            json={"external_ai_enabled": True, "confirm_external_transfer": True},
        ).status_code
        == 403
    )
    project = mysql.post("/api/v1/projects", json={"title": "Private author research"}).json()
    assert mysql.get(f"/api/v1/projects/{project['uuid']}").status_code == 200
    mysql.post(
        "/api/v1/auth/login",
        json={"email": "reviewer@example.org", "password": "testing-password-123"},
    )
    assert mysql.get(f"/api/v1/projects/{project['uuid']}").status_code == 200
    attempts.clear()
    for _ in range(10):
        assert (
            mysql.post(
                "/api/v1/auth/login", json={"email": "missing@example.org", "password": "wrong"}
            ).status_code
            == 401
        )
    assert (
        mysql.post(
            "/api/v1/auth/login",
            json={"email": "admin@example.org", "password": "testing-password-123"},
        ).status_code
        == 429
    )


@pytest.mark.mysql
def test_upload_limits_and_executable_template_rejection(mysql, monkeypatch):
    import json

    project = mysql.post("/api/v1/projects", json={"title": "Validation"}).json()
    url = f"/api/v1/projects/{project['uuid']}/documents"
    assert (
        mysql.post(url, files={"file": ("empty.docx", b"")}).json()["error"]["code"] == "EMPTY_FILE"
    )
    monkeypatch.setattr(settings, "max_upload_mb", 1)
    assert (
        mysql.post(url, files={"file": ("large.pdf", b"%PDF-" + b"x" * 1024**2)}).status_code == 413
    )
    buffer = BytesIO()
    with ZipFile(buffer, "w", ZIP_DEFLATED) as archive:
        archive.writestr("word/document.xml", b"X" * 1024**2)
        archive.writestr("[Content_Types].xml", b"XML")
    monkeypatch.setattr(settings, "max_archive_mb", 0)
    boundary = "proposal-upload-test"
    multipart = (
        f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="chunked.pdf"\r\nContent-Type: application/pdf\r\n\r\n'.encode()
        + b"%PDF-"
        + b"x" * (2 * 1024**2)
        + f"\r\n--{boundary}--\r\n".encode()
    )
    response = mysql.post(
        url,
        content=iter(
            [multipart[index : index + 65536] for index in range(0, len(multipart), 65536)]
        ),
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
    )
    assert response.status_code == 413, response.text
    assert response.json()["error"]["code"] == "UPLOAD_TOO_LARGE"
    assert (
        mysql.post(url, files={"file": ("bomb.docx", buffer.getvalue())}).json()["error"]["code"]
        == "ARCHIVE_TOO_LARGE"
    )
    monkeypatch.setattr(settings, "max_archive_mb", 100)
    document = Document()
    document.add_paragraph("{{ title }}")
    for spec in SCHEMA["sections"]:
        document.add_paragraph("{{p " + spec["key"] + " }}")
    document.add_paragraph("{% for i in range(100000000) %}x{% endfor %}")
    data = BytesIO()
    document.save(data)
    result = mysql.post(
        "/api/v1/templates",
        data={"name": "Untrusted", "version": "1", "placeholder_schema": json.dumps(SCHEMA)},
        files={"file": ("template.docx", data.getvalue())},
    )
    assert result.status_code == 400
    assert result.json()["error"]["code"] == "INVALID_TEMPLATE"
    with pytest.raises(Exception):
        safe_path("../outside.docx")


@pytest.mark.mysql
def test_ai_validation_retries_are_audited_without_content(mysql, monkeypatch):
    class InvalidFirst(StubProvider):
        calls = 0

        def generate_structured(self, **kwargs):
            self.calls += 1
            if self.calls == 1:
                return Draft.model_validate({"paragraphs": []})
            return super().generate_structured(**kwargs)

    adapter = InvalidFirst()
    monkeypatch.setattr(pipeline, "provider", lambda kind, *, model=None: adapter)
    _, job = setup_conversion(mysql)
    run_job(mysql, job)
    with SessionLocal() as db:
        assert (
            db.scalar(select(func.count(AIRun.id)).where(AIRun.validation_status == "invalid")) == 1
        )
        assert (
            db.scalar(select(func.count(AIRun.id)).where(AIRun.validation_status == "valid")) == 6
        )
        assert set(AIRun.__table__.columns.keys()).isdisjoint(
            {"prompt", "text", "api_key", "document_text"}
        )


@pytest.mark.mysql
def test_queued_job_checks_provider_authorization_again(mysql, monkeypatch):
    project, job = setup_conversion(mysql)
    monkeypatch.setattr(settings, "enable_stub_provider", False)
    execute(*claim(), {"convert": pipeline.conversion})
    assert mysql.get(f"/api/v1/jobs/{job['uuid']}").json()["error_code"] == "PROVIDER_UNAVAILABLE"
    with SessionLocal() as db:
        assert db.scalar(select(func.count(AIRun.id))) == 0
        assert db.scalar(select(Job.status)) == "failed"
    monkeypatch.setattr(settings, "enable_stub_provider", True)
    url = f"/api/v1/projects/{project['uuid']}/extraction"
    corrected = {**mysql.get(url).json(), "findings": "Revised findings after the failed job"}
    assert mysql.put(url, json=corrected).status_code == 200
    assert mysql.post(f"/api/v1/jobs/{job['uuid']}/retry").status_code == 200
    execute(*claim(), {"convert": pipeline.conversion})
    assert mysql.get(f"/api/v1/jobs/{job['uuid']}").json()["error_code"] == "INPUT_CHANGED"
