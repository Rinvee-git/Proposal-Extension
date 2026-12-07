import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

FIXTURES = Path(__file__).parent / "fixtures"
SCHEMA = {
    "sections": [
        {"key": key, "label": key.replace("_", " ").title()}
        for key in [
            "rationale",
            "objectives",
            "target_beneficiaries",
            "activities",
            "budget",
            "evaluation",
        ]
    ]
}


def template(client):
    return client.post(
        "/api/v1/templates",
        data={"name": "Extension", "version": "1", "placeholder_schema": json.dumps(SCHEMA)},
        files={"file": ("template.docx", (FIXTURES / "sample_template.docx").read_bytes())},
    )


@pytest.mark.mysql
def test_upload_template_permissions_and_logout(mysql):
    client = mysql
    assert client.get("/api/v1/health/ready").status_code == 200
    project = client.post("/api/v1/projects", json={"title": "Research"}).json()
    url = f"/api/v1/projects/{project['uuid']}/documents"
    assert client.post(url, files={"file": ("fake.docx", b"not-docx")}).status_code == 400
    data = (FIXTURES / "research.docx").read_bytes()
    upload = client.post(url, files={"file": ("../../research.docx", data)})
    assert upload.status_code == 201, upload.text
    document = upload.json()
    assert document["sha256"] == hashlib.sha256(data).hexdigest()
    assert document["original_name"] == "research.docx"
    assert (
        client.post(url, files={"file": ("research.docx", data)}).json()["uuid"] == document["uuid"]
    )
    assert client.get(f"/api/v1/documents/{document['uuid']}/download").content == data
    response = template(client)
    assert response.status_code == 201, response.text
    with ThreadPoolExecutor(max_workers=2) as pool:
        statuses = list(
            pool.map(
                lambda _: (
                    client.post(
                        f"/api/v1/projects/{project['uuid']}/conversions",
                        json={"template_uuid": response.json()["uuid"], "provider": "disabled"},
                    ).status_code
                ),
                range(2),
            )
        )
    assert sorted(statuses) == [202, 409]
    assert client.get("/api/v1/projects/stats").status_code == 200
    assert (
        client.patch(f"/api/v1/projects/{project['uuid']}", json={"title": "Renamed"}).status_code
        == 200
    )
    client.post("/api/v1/auth/logout")
    assert client.get("/api/v1/projects").status_code == 401
    client.post(
        "/api/v1/auth/login",
        json={"email": "author@example.org", "password": "testing-password-123"},
    )
    assert client.get(f"/api/v1/projects/{project['uuid']}").status_code == 404
    assert template(client).status_code == 403
