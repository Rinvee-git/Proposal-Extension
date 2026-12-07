import json

import httpx
import pymupdf
import pytest
from pydantic import SecretStr, ValidationError
from sqlalchemy import func, select
from test_storage import FIXTURES, template

from app.core.config import settings
from app.core.db import SessionLocal
from app.models import AIRun
from app.modules.ai.pipeline import conversion
from app.modules.ai.service import DisabledProvider, Draft, HTTPProvider, StubProvider
from app.modules.documents.extraction import chunk_structure, extract
from app.modules.jobs.service import JobFailure, claim, execute
from app.modules.proposals.content import content_from_paragraphs, validate_content


def setup_conversion(client, kind="stub"):
    template_response = template(client)
    assert template_response.status_code == 201, template_response.text
    project = client.post("/api/v1/projects", json={"title": "Garden study"}).json()
    client.post(
        f"/api/v1/projects/{project['uuid']}/documents",
        files={"file": ("research.docx", (FIXTURES / "research.docx").read_bytes())},
    )
    preview = client.get(f"/api/v1/projects/{project['uuid']}/extraction")
    assert preview.status_code == 200, preview.text
    corrected = {**preview.json(), "objectives": "Corrected objective for local use"}
    assert (
        client.put(f"/api/v1/projects/{project['uuid']}/extraction", json=corrected).status_code
        == 200
    )
    response = client.post(
        f"/api/v1/projects/{project['uuid']}/conversions",
        json={"template_uuid": template_response.json()["uuid"], "provider": kind},
    )
    assert response.status_code == 202, response.text
    return project, response.json()


def run_job(client, job):
    claimed = claim()
    assert claimed
    execute(*claimed, {"convert": conversion})
    response = client.get(f"/api/v1/jobs/{job['uuid']}").json()
    assert response["status"] == "succeeded", response
    return response


@pytest.mark.mysql
def test_full_draft_edit_versions_restore_and_regenerate(mysql):
    project, job = setup_conversion(mysql)
    assert mysql.put(f"/api/v1/projects/{project['uuid']}/extraction", json={}).status_code == 409
    completed = run_job(mysql, job)
    uuid = completed["result"]["proposal_uuid"]
    proposal = mysql.get(f"/api/v1/proposals/{uuid}").json()
    assert len(proposal["sections"]) == 6
    section_url = f"/api/v1/proposals/{uuid}/sections/rationale"
    first = mysql.get(section_url).json()
    assert first["source"] == "ai"
    content = content_from_paragraphs(["A reviewed extension rationale."])
    saved = mysql.put(section_url, json={"content": content, "base_version": 1})
    assert saved.status_code == 200, saved.text
    assert saved.json()["current_version"] == 2
    assert mysql.put(section_url, json={"content": content, "base_version": 1}).status_code == 409
    assert (
        mysql.put(
            section_url,
            json={"content": {"type": "doc", "content": [{"type": "image"}]}, "base_version": 2},
        ).status_code
        == 400
    )
    versions = mysql.get(section_url + "/versions").json()
    assert versions["total"] == 2
    restored = mysql.post(section_url + "/restore/1", json={"base_version": 2})
    assert restored.json()["current_version"] == 3
    regen = mysql.post(section_url + "/regenerate", json={"provider": "stub", "base_version": 3})
    assert regen.status_code == 202, regen.text
    run_job(mysql, regen.json())
    assert mysql.get(section_url).json()["current_version"] == 4
    with SessionLocal() as db:
        assert db.scalar(select(func.count(AIRun.id))) == 7
    assert mysql.get("/api/v1/settings").json()["external_ai_enabled"] is False
    assert mysql.patch("/api/v1/settings", json={"external_ai_enabled": True}).status_code == 400
    assert (
        mysql.patch(
            "/api/v1/settings",
            json={"external_ai_enabled": True, "confirm_external_transfer": True},
        ).status_code
        == 200
    )
    assert mysql.get("/api/v1/settings/audit").json()["total"] > 0


@pytest.mark.mysql
def test_manual_drafting_and_regeneration_conflict(mysql):
    _, job = setup_conversion(mysql, "disabled")
    completed = run_job(mysql, job)
    url = f"/api/v1/proposals/{completed['result']['proposal_uuid']}/sections/rationale"
    assert mysql.get(url).json()["source"] == "user"
    regenerated = mysql.post(
        url + "/regenerate", json={"provider": "stub", "base_version": 1}
    ).json()
    mysql.put(
        url, json={"content": content_from_paragraphs(["Preserve this edit"]), "base_version": 1}
    )
    execute(*claim(), {"convert": conversion})
    assert (
        mysql.get(f"/api/v1/jobs/{regenerated['uuid']}").json()["error_code"] == "VERSION_CONFLICT"
    )
    assert (
        mysql.get(url).json()["content"]["content"][0]["content"][0]["text"] == "Preserve this edit"
    )


@pytest.mark.parametrize("kind", ["stub", "ollama", "external"])
def test_provider_contract(kind, monkeypatch):
    monkeypatch.setattr(settings, "external_api_key", SecretStr("test-key"))
    monkeypatch.setattr(settings, "external_base_url", "https://approved.example/v1")
    monkeypatch.setattr(settings, "ollama_base_url", "http://localhost:11434")

    def handler(request):
        body = json.loads(request.content)
        assert body["messages"][0]["role"] == "system"
        content = json.dumps({"paragraphs": ["Evidence-based draft for review"]})
        response = (
            {"message": {"content": content}}
            if kind == "ollama"
            else {"choices": [{"message": {"content": content}}]}
        )
        return httpx.Response(200, json=response)

    adapter = StubProvider() if kind == "stub" else HTTPProvider(kind, httpx.MockTransport(handler))
    result = adapter.generate_structured(
        system="Draft cautiously", prompt="Section: Rationale\nSource", schema=Draft, timeout_s=10
    )
    assert Draft.model_validate(result).paragraphs


def test_disabled_scanned_pdf_and_restricted_content(tmp_path):
    with pytest.raises(JobFailure, match="AI_DISABLED"):
        DisabledProvider().generate_structured(system="", prompt="", schema=Draft, timeout_s=1)
    file = tmp_path / "scanned.pdf"
    with pymupdf.open() as pdf:
        pdf.new_page()
        pdf.save(file)
    with pytest.raises(JobFailure, match="SCANNED_PDF"):
        extract(file)
    structure = extract(FIXTURES / "research.docx")
    assert structure["objectives"]
    assert all(len(chunk) <= 1000 for chunk in chunk_structure(structure, 1000))
    assert validate_content(content_from_paragraphs(["Valid"]))
    with pytest.raises(ValueError):
        validate_content({"type": "doc", "content": [{"type": "heading", "attrs": {"level": 4}}]})
    with pytest.raises(ValidationError):
        Draft.model_validate({"paragraphs": [], "extra": "rejected"})
