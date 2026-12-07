"""Repeat fixed, stubbed conversions against a dedicated MySQL *_bench database.

Example: DATABASE_URL=.../proposal_bench ENABLE_STUB_PROVIDER=true python scripts/benchmark/run.py
Docker collection is optional; unavailable metrics are explicitly unmeasured.
"""

import argparse
import hashlib
import importlib.metadata
import json
import os
import platform
import re
import secrets
import shutil
import subprocess
import threading
import time
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path

import httpx
from alembic import command
from alembic.config import Config
from app.core.config import settings
from app.core.db import SessionLocal, engine
from app.models import AIRun, Document, Job, JobEvent, Project, Template, User
from app.modules.ai.pipeline import conversion
from app.modules.auth.service import hasher
from app.modules.documents.extraction import extraction_for
from app.modules.documents.service import MIME, safe_path
from app.modules.jobs.service import WorkerPool
from app.modules.templates.service import seed_template
from sqlalchemy import select, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import SQLAlchemyError

ROOT = Path(__file__).resolve().parents[2]
CONTAINERS: list[str] = []


def docker_stats() -> list[dict]:
    result = subprocess.run(
        ["docker", "stats", "--no-stream", "--format", "{{json .}}", *CONTAINERS],
        capture_output=True,
        text=True,
        timeout=15,
        check=True,
    )
    return [json.loads(line) for line in result.stdout.splitlines() if line.strip()]


def span(values: list[float]) -> str:
    return f"{min(values):.3f}–{max(values):.3f}" if values else "not measured"


def memory_mib(value: str) -> float:
    match = re.fullmatch(r"([\d.]+)\s*([KMGT]?i?B)", value.strip())
    if not match:
        raise ValueError("Unrecognized Docker memory unit")
    units = {
        "B": 1,
        "kB": 1000,
        "KB": 1000,
        "MB": 1000**2,
        "GB": 1000**3,
        "TB": 1000**4,
        "KiB": 1024,
        "MiB": 1024**2,
        "GiB": 1024**3,
        "TiB": 1024**4,
    }
    return float(match[1]) * units[match[2]] / 1024**2


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--workers", type=int, choices=[1, 2, 3, 4], default=1)
    parser.add_argument("--interval", type=float, default=1)
    parser.add_argument("--warmup", type=float, default=5)
    parser.add_argument("--idle-samples", type=int, default=5)
    parser.add_argument("--docker", action="store_true")
    parser.add_argument(
        "--api-url",
        help="Submit through the running app; required for Docker resource measurements",
    )
    args = parser.parse_args()
    if not (make_url(settings.database_url).database or "").endswith("_bench"):
        parser.error(
            "Use a dedicated MySQL *_bench database; benchmark creates persistent sample data"
        )
    if not settings.enable_stub_provider:
        parser.error("Set ENABLE_STUB_PROVIDER=true")
    if args.docker and not args.api_url:
        parser.error("--docker requires --api-url so work runs in the measured app container")
    if args.repeats < 2 or args.interval <= 0 or args.idle_samples < 2:
        parser.error("Use at least two repeats/idle samples and a positive sampling interval")
    settings.job_workers = args.workers
    settings.storage_root.mkdir(parents=True, exist_ok=True)
    command.upgrade(Config(str(ROOT / "backend/alembic.ini")), "head")
    user_secret = secrets.token_urlsafe(24)
    with SessionLocal() as db:
        if not args.api_url:
            seed_template(db)
        template = db.scalar(select(Template).where(Template.is_active.is_(True)).limit(1))
        assert template
        template_uuid = template.uuid
        user = User(
            email=f"benchmark-{secrets.token_hex(8)}@example.invalid",
            password_hash=hasher.hash(user_secret),
            role="author",
        )
        db.add(user)
        db.commit()
        owner_id = user.id
        user_email = user.email
    api_client = httpx.Client(base_url=args.api_url, timeout=120) if args.api_url else None
    if api_client:
        response = api_client.post(
            "/api/v1/auth/login", json={"email": user_email, "password": user_secret}
        )
        response.raise_for_status()
        response = api_client.get("/api/v1/settings")
        response.raise_for_status()
        if "stub" not in response.json()["providers"]:
            raise RuntimeError("Measured app must enable the deterministic stub provider")
    fixture = ROOT / "backend/tests/fixtures/research.docx"
    source_hash = hashlib.sha256(fixture.read_bytes()).hexdigest()
    observations: dict = {
        "date": datetime.now(UTC).isoformat(),
        "host": platform.platform(),
        "processor": platform.processor(),
        "logical_cpus": os.cpu_count(),
        "python": platform.python_version(),
        "versions": {
            name: importlib.metadata.version(name)
            for name in ["fastapi", "sqlalchemy", "docxtpl", "PyMuPDF"]
        },
        "fixture_sha256": source_hash,
        "workers": args.workers,
        "repeats": args.repeats,
        "interval_s": args.interval,
        "warmup_s": args.warmup,
        "idle_samples": [],
        "scenario_samples": [],
        "runs": [],
    }
    docker_available = False
    if args.docker:
        try:
            containers = subprocess.run(
                ["docker", "compose", "ps", "-q", "app", "db"],
                capture_output=True,
                text=True,
                check=True,
            )
            CONTAINERS[:] = containers.stdout.strip().splitlines()
            if len(CONTAINERS) != 2:
                raise RuntimeError("Expected exactly the running app and db containers")
            docker_stats()
            docker_available = True
        except (OSError, subprocess.SubprocessError):
            observations["docker_error"] = "Docker daemon unavailable"
    else:
        observations["docker_error"] = "Docker collection not requested; local process timings only"
    pool = WorkerPool({"convert": conversion})
    if not api_client:
        pool.start()
    stop = threading.Event()
    phase: dict = {}
    try:
        time.sleep(args.warmup)
        if docker_available:
            for _ in range(args.idle_samples):
                observations["idle_samples"].append(docker_stats())
                time.sleep(args.interval)

        def sample():
            while not stop.wait(args.interval):
                try:
                    observations["scenario_samples"].append(
                        {"time": time.time(), **phase, "containers": docker_stats()}
                    )
                except (OSError, subprocess.SubprocessError):
                    observations["docker_error"] = (
                        "Docker sampling failed; inspect partial raw samples"
                    )
                    return

        sampler = threading.Thread(target=sample, daemon=True)
        if docker_available:
            sampler.start()
        for concurrency in [1, 2, 3, 4]:
            for repeat in range(args.repeats):
                phase.update(concurrency=concurrency, repeat=repeat + 1)
                ids: list[int] = []
                started = time.perf_counter()
                if api_client:
                    for _ in range(concurrency):
                        response = api_client.post(
                            "/api/v1/projects", json={"title": "Fixed garden research benchmark"}
                        )
                        response.raise_for_status()
                        project_uuid = response.json()["uuid"]
                        response = api_client.post(
                            f"/api/v1/projects/{project_uuid}/documents",
                            files={"file": (fixture.name, fixture.read_bytes())},
                        )
                        response.raise_for_status()
                        response = api_client.get(f"/api/v1/projects/{project_uuid}/extraction")
                        response.raise_for_status()
                        response = api_client.post(
                            f"/api/v1/projects/{project_uuid}/conversions",
                            json={"template_uuid": template_uuid, "provider": "stub"},
                        )
                        response.raise_for_status()
                        with SessionLocal() as db:
                            job = db.scalar(select(Job).where(Job.uuid == response.json()["uuid"]))
                            if not job:
                                raise RuntimeError(
                                    "DATABASE_URL and measured API must use the same benchmark database"
                                )
                            ids.append(job.id)
                with SessionLocal.begin() as db:
                    for _ in range(0 if api_client else concurrency):
                        project = Project(
                            owner_id=owner_id, title="Fixed garden research benchmark"
                        )
                        db.add(project)
                        db.flush()
                        relative = secrets.token_hex(16) + ".docx"
                        shutil.copyfile(fixture, safe_path(relative))
                        document = Document(
                            project_id=project.id,
                            kind="source",
                            original_name=fixture.name,
                            storage_path=relative,
                            mime_type=MIME[".docx"],
                            size_bytes=fixture.stat().st_size,
                            sha256=source_hash,
                        )
                        db.add(document)
                        db.flush()
                        extraction_for(db, document)
                        job = Job(
                            project_id=project.id,
                            owner_id=owner_id,
                            params={
                                "document_uuid": document.uuid,
                                "template_uuid": template_uuid,
                                "provider": "stub",
                            },
                        )
                        db.add(job)
                        db.flush()
                        ids.append(job.id)
                while time.perf_counter() - started < 300:
                    with SessionLocal() as db:
                        jobs = db.scalars(select(Job).where(Job.id.in_(ids))).all()
                        if all(job.status in {"succeeded", "failed", "cancelled"} for job in jobs):
                            break
                    time.sleep(0.1)
                duration = time.perf_counter() - started
                with SessionLocal() as db:
                    jobs = db.scalars(select(Job).where(Job.id.in_(ids))).all()
                    events = db.scalars(
                        select(JobEvent).where(
                            JobEvent.job_id.in_(ids), JobEvent.status == "succeeded"
                        )
                    ).all()
                    runs = db.scalars(select(AIRun).where(AIRun.job_id.in_(ids))).all()
                    observations["runs"].append(
                        {
                            "concurrency": concurrency,
                            "repeat": repeat + 1,
                            "duration_s": duration,
                            "failures": sum(job.status != "succeeded" for job in jobs),
                            "steps": [
                                {"step": event.step, "duration_ms": event.detail.get("duration_ms")}
                                for event in events
                                if "duration_ms" in event.detail
                            ],
                            "stub_ai_call_ms": [
                                run.duration_ms for run in runs if run.duration_ms is not None
                            ],
                        }
                    )
        with engine.connect() as connection:
            observations["mysql_version"] = connection.scalar(text("SELECT VERSION()"))
            observations["database_storage"] = [
                {key.lower(): value for key, value in row.items()}
                for row in connection.execute(
                    text(
                        "SELECT table_name, data_length, index_length FROM information_schema.tables WHERE table_schema=DATABASE()"
                    )
                ).mappings()
            ]
            try:
                observations["mysql_instrumented_bytes"] = int(
                    connection.scalar(
                        text(
                            "SELECT SUM(CURRENT_NUMBER_OF_BYTES_USED) FROM performance_schema.memory_summary_global_by_event_name"
                        )
                    )
                    or 0
                )
            except SQLAlchemyError:
                observations["mysql_instrumented_bytes"] = (
                    "not measured: performance_schema access unavailable"
                )
    finally:
        stop.set()
        pool.shutdown()
        if api_client:
            api_client.post("/api/v1/auth/logout")
            api_client.close()
    if docker_available:
        observations["image_sizes"] = subprocess.run(
            ["docker", "images", "--format", "{{json .}}"],
            capture_output=True,
            text=True,
            check=True,
        ).stdout
        observations["image_history"] = subprocess.run(
            ["docker", "compose", "images", "-q", "app"], capture_output=True, text=True, check=True
        ).stdout
        image = observations["image_history"].strip().splitlines()
        if image:
            observations["image_history"] = subprocess.run(
                ["docker", "history", image[0], "--no-trunc"],
                capture_output=True,
                text=True,
                check=True,
            ).stdout
    date = datetime.now(UTC).date().isoformat()
    destination = ROOT / "docs/measurements"
    destination.mkdir(parents=True, exist_ok=True)
    (destination / f"{date}.json").write_text(
        json.dumps(observations, indent=2, default=str), encoding="utf-8"
    )
    lines = [
        "# Observed measurements",
        "",
        f"Recorded {observations['date']}",
        "",
        "Command: `python scripts/benchmark/run.py " + " ".join(__import__("sys").argv[1:]) + "`",
        "",
        f"Host: {observations['host']}; {observations['processor']}; logical CPUs: {observations['logical_cpus']}; Python {observations['python']}; MySQL {observations['mysql_version']}.",
        "",
        f"Software: `{observations['versions']}`. Fixed fixture SHA-256: `{source_hash}`.",
        "",
        f"Configured workers: {args.workers}. Repeats: {args.repeats}. Sampling interval: {args.interval}s. Warm-up: {args.warmup}s. Submitted jobs are concurrent; active processing is bounded by configured workers. Timings include queue waits and polling resolution; these are small-fixture results, not production capacity.",
        "",
        "| Submitted jobs | Batch seconds (range) | Failures across repeats |",
        "|---|---|---|",
    ]
    for concurrency in [1, 2, 3, 4]:
        rows = [row for row in observations["runs"] if row["concurrency"] == concurrency]
        lines.append(
            f"| {concurrency} | {span([row['duration_s'] for row in rows])} | {sum(row['failures'] for row in rows)} |"
        )
    steps: dict[str, list[float]] = defaultdict(list)
    for run in observations["runs"]:
        for step in run["steps"]:
            steps[step["step"]].append(step["duration_ms"])
    lines += [
        "",
        "Step durations below come from committed job events. Draft steps include stub AI calls and persistence.",
        "",
        "| Step | Milliseconds (range) |",
        "|---|---|",
    ]
    lines += [f"| {step} | {span(values)} |" for step, values in sorted(steps.items())]
    lines += [
        "",
        f"Stub AI call latency, separately: {span([value for run in observations['runs'] for value in run['stub_ai_call_ms']])} ms. Real AI latency: not measured (no live provider used).",
        "",
        "| Footprint | Observed value |",
        "|---|---|",
        f"| MySQL instrumented current bytes (one end sample; not total RSS) | {observations['mysql_instrumented_bytes']} |",
        f"| DB data allocation bytes | {sum(int(row['data_length'] or 0) for row in observations['database_storage'])} |",
        f"| DB index allocation bytes | {sum(int(row['index_length'] or 0) for row in observations['database_storage'])} |",
        f"| Idle app/db container RAM | {'See raw repeated idle_samples' if docker_available else 'not measured: ' + observations['docker_error']} |",
        f"| Peak container RAM / CPU | {'See raw timestamped scenario_samples' if docker_available else 'not measured: ' + observations['docker_error']} |",
        f"| Image size / layer footprint | {'See raw image_sizes/image_history' if docker_available else 'not measured: Docker daemon unavailable'} |",
        "",
        "Durations in AI telemetry are rounded to whole milliseconds; zero denotes below the rounding resolution. MySQL Performance Schema memory is global to the isolated server instance and may include other test schemas. Database allocation includes prior harness runs in this schema. API mode includes upload/extraction request time in each batch; local mode prepares fixture metadata/extraction directly. Cross-check instrumented MySQL bytes against DB container usage when Docker collection is available. Performance Schema covers instrumented allocations, not all memory. No tuning change is justified by this small local run. Raw samples and software versions are in the matching JSON file.",
    ]
    if docker_available:
        lines += ["", "| Phase / container | Memory MiB (range) | CPU % (range) |", "|---|---|---|"]
        groups: dict[str, dict[str, list[float]]] = {}
        for idle in observations["idle_samples"]:
            for row in idle:
                key = "Idle / " + row["Name"]
                group = groups.setdefault(key, {"memory": [], "cpu": []})
                group["memory"].append(memory_mib(row["MemUsage"].split("/")[0]))
                group["cpu"].append(float(row["CPUPerc"].rstrip("%")))
        for sample in observations["scenario_samples"]:
            for row in sample["containers"]:
                key = str(sample.get("concurrency", "warmup")) + " submitted / " + row["Name"]
                group = groups.setdefault(key, {"memory": [], "cpu": []})
                group["memory"].append(memory_mib(row["MemUsage"].split("/")[0]))
                group["cpu"].append(float(row["CPUPerc"].rstrip("%")))
        lines += [
            f"| {name} | {span(group['memory'])} | {span(group['cpu'])} |"
            for name, group in groups.items()
        ]
        lines += [
            "",
            "Upper endpoints are sampled peaks; sub-interval spikes may be missed. Docker CPU percentages can exceed 100% on multicore hosts.",
        ]
    (destination / f"{date}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Measurement report: {destination / (date + '.md')}")


if __name__ == "__main__":
    main()
