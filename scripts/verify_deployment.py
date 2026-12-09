"""Exercise only the disposable proposal-revalidation two-container deployment."""

import argparse
import hashlib
import json
import subprocess
import time
from datetime import UTC, datetime
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--env-file", default=".local/revalidation.env")
    parser.add_argument("--url", default="http://127.0.0.1:8121")
    parser.add_argument("--restart", action="store_true")
    parser.add_argument("--report", default="docs/measurements/2026-12-09-deployment.json")
    args = parser.parse_args()
    config = dict(
        line.split("=", 1)
        for line in (ROOT / args.env_file).read_text().splitlines()
        if line and not line.startswith("#") and "=" in line
    )
    compose = [
        "docker",
        "compose",
        "--env-file",
        args.env_file,
        "-f",
        "docker-compose.yml",
        "-f",
        "docker-compose.benchmark.yml",
        "-p",
        "proposal-revalidation",
    ]

    def command(*parts: str) -> str:
        return subprocess.run(
            [*compose, *parts], cwd=ROOT, check=True, capture_output=True, text=True, timeout=120
        ).stdout.strip()

    assert set(command("config", "--services").splitlines()) == {"app", "db"}
    result = {
        "date": datetime.now(UTC).isoformat(),
        "project": "proposal-revalidation",
        "command": f"python scripts/verify_deployment.py --env-file {args.env_file}"
        + (" --restart" if args.restart else ""),
        "services": ["app", "db"],
    }
    with httpx.Client(base_url=args.url, timeout=20) as client:

        def wait_ready() -> None:
            for _ in range(90):
                try:
                    if client.get("/api/v1/health/ready").is_success:
                        return
                except httpx.TransportError:
                    pass
                time.sleep(1)
            raise RuntimeError("Disposable deployment did not become ready")

        def payload(response: httpx.Response):
            if not response.is_success:
                raise RuntimeError(f"Validation request failed: HTTP {response.status_code}")
            return response.json()

        wait_ready()
        payload(
            client.post(
                "/api/v1/auth/login",
                json={"email": config["BOOTSTRAP_EMAIL"], "password": config["BOOTSTRAP_PASSWORD"]},
            )
        )
        template = payload(client.get("/api/v1/templates"))["items"][0]
        project = payload(
            client.post("/api/v1/projects", json={"title": "Deployment recovery fixture"})
        )
        project_url = "/api/v1/projects/" + project["uuid"]
        fixture = ROOT / "backend/tests/fixtures/research.docx"
        payload(
            client.post(
                project_url + "/documents",
                files={
                    "file": (
                        fixture.name,
                        fixture.read_bytes(),
                        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    )
                },
            )
        )
        extraction = payload(client.get(project_url + "/extraction"))
        # Preserve the extraction contract returned by the actual API.
        result["extraction_loaded"] = bool(extraction)
        job = payload(
            client.post(
                project_url + "/conversions",
                json={"template_uuid": template["uuid"], "provider": "stub"},
            )
        )
        job_url = "/api/v1/jobs/" + job["uuid"]
        checkpoint = None
        if args.restart:
            for _ in range(200):
                job = payload(client.get(job_url))
                done = [event for event in job.get("events", []) if event["status"] == "succeeded"]
                if job["status"] == "running" and done:
                    checkpoint = done[0]
                    command("kill", "-s", "SIGKILL", "app")
                    command("up", "-d", "app")
                    wait_ready()
                    break
                if job["status"] in {"succeeded", "failed"}:
                    raise RuntimeError("Job finished before crash could be injected")
                time.sleep(0.02)
            if checkpoint is None:
                raise RuntimeError("No committed checkpoint observed before crash")
        for _ in range(180):
            job = payload(client.get(job_url))
            if job["status"] in {"succeeded", "failed", "cancelled"}:
                break
            time.sleep(1)
        assert job["status"] == "succeeded", "Recovery/drafting did not succeed"
        if checkpoint:
            assert job["attempts"] >= 2
            successes = [
                e
                for e in job["events"]
                if e["step"] == checkpoint["step"] and e["status"] == "succeeded"
            ]
            assert len(successes) == 1 and successes[0] == checkpoint
            result["container_restart"] = {
                "attempts": job["attempts"],
                "checkpoint_reused": checkpoint["step"],
            }
        proposal_url = "/api/v1/proposals/" + job["result"]["proposal_uuid"]
        proposal = payload(client.get(proposal_url))
        section = next(
            (s for s in proposal["sections"] if s["key"] == "rationale"), proposal["sections"][0]
        )
        payload(
            client.put(
                proposal_url + "/sections/" + section["key"],
                json={
                    "base_version": section["current_version"],
                    "content": {
                        "type": "doc",
                        "content": [
                            {
                                "type": "paragraph",
                                "content": [
                                    {"type": "text", "text": "Reviewed deployment fixture."}
                                ],
                            }
                        ],
                    },
                },
            )
        )
        proposal = payload(client.get(proposal_url))
        formats = (
            ["docx", "pdf"] if payload(client.get("/api/v1/settings"))["pdf_enabled"] else ["docx"]
        )
        result["exports"] = {}
        for format_ in formats:
            export = payload(
                client.post(
                    proposal_url + "/exports",
                    json={
                        "format": format_,
                        "human_reviewed": True,
                        "reviewed_versions": {
                            s["key"]: s["current_version"] for s in proposal["sections"]
                        },
                    },
                )
            )
            for _ in range(120):
                export = payload(client.get("/api/v1/jobs/" + export["uuid"]))
                if export["status"] in {"succeeded", "failed"}:
                    break
                time.sleep(1)
            assert export["status"] == "succeeded", "Export failed"
            document = client.get(
                "/api/v1/documents/" + export["result"]["document_uuid"] + "/download"
            )
            document.raise_for_status()
            assert document.content.startswith(b"PK" if format_ == "docx" else b"%PDF")
            result["exports"][format_] = {
                "bytes": len(document.content),
                "sha256": hashlib.sha256(document.content).hexdigest(),
            }
        result["runtime_uid"] = command("exec", "-T", "app", "id", "-u")
        assert result["runtime_uid"] == "10001"
        result["production_node"] = command(
            "exec", "-T", "app", "sh", "-c", "command -v node || true"
        )
        assert not result["production_node"]
        result["mysql_version"] = command(
            "exec",
            "-T",
            "db",
            "sh",
            "-c",
            'MYSQL_PWD="$MYSQL_ROOT_PASSWORD" mysql -uroot -N -B -e "SELECT VERSION()"',
        )
        payload(client.post("/api/v1/auth/logout"))
    (ROOT / args.report).write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print("Deployment checks passed; report:", args.report)


if __name__ == "__main__":
    main()
