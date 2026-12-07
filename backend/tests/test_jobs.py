import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from pathlib import Path

import pytest
from sqlalchemy import select, update

from app.core.db import SessionLocal
from app.models import AIRun, Job, JobEvent, Project, User
from app.modules.jobs.service import JobContext, LeaseLost, claim, execute, now, recover


def add_job():
    with SessionLocal.begin() as db:
        user = db.scalar(select(User).where(User.role == "admin"))
        assert user
        project = Project(owner_id=user.id, title="Recovery")
        db.add(project)
        db.flush()
        job = Job(project_id=project.id, owner_id=user.id)
        db.add(job)
        db.flush()
        return job.id, job.uuid


@pytest.mark.mysql
def test_process_kill_recovery_checkpoints_and_fencing(mysql, tmp_path):
    job_id, uuid = add_job()
    signal = tmp_path / "claimed"
    env = {**os.environ, "DATABASE_URL": os.environ["TEST_DATABASE_URL"]}
    process = subprocess.Popen(
        [sys.executable, str(Path(__file__).with_name("crash_worker.py")), str(signal)], env=env
    )
    try:
        deadline = time.monotonic() + 20
        while not signal.exists() and time.monotonic() < deadline:
            assert process.poll() is None
            time.sleep(0.1)
        assert signal.exists(), "Child failed to checkpoint"
        with SessionLocal() as db:
            old_token = db.get(Job, job_id).locked_by
        process.kill()
        process.wait(timeout=10)
        with SessionLocal.begin() as db:
            db.execute(
                update(Job)
                .where(Job.id == job_id)
                .values(lease_expires_at=now() - timedelta(seconds=1))
            )
        assert recover() == 1
        with SessionLocal() as db:
            interrupted = db.scalar(select(AIRun).where(AIRun.job_id == job_id))
            assert interrupted and interrupted.validation_status == "interrupted"
            assert interrupted.duration_ms is None
        claimed = claim()
        assert claimed and claimed[0] == job_id and claimed[1] != old_token
        with pytest.raises(LeaseLost):
            JobContext(job_id, old_token).finish("succeeded")
        context = JobContext(*claimed)

        def must_not_repeat():
            raise AssertionError("Completed step repeated")

        assert context.checkpoint("extract", 20, must_not_repeat)["document_uuid"] == "persisted"
        execute(
            *claimed, {"convert": lambda ctx: ctx.checkpoint("validate", 95, lambda: {"ok": True})}
        )
        response = mysql.get(f"/api/v1/jobs/{uuid}").json()
        assert response["status"] == "succeeded"
        assert response["attempts"] == 2
        with SessionLocal() as db:
            assert (
                len(
                    db.scalars(
                        select(JobEvent).where(
                            JobEvent.step == "extract", JobEvent.status == "succeeded"
                        )
                    ).all()
                )
                == 1
            )
    finally:
        if process.poll() is None:
            process.kill()
            process.wait()


@pytest.mark.mysql
def test_concurrent_claim_cancel_retry_exhaustion(mysql):
    job_id, uuid = add_job()
    with ThreadPoolExecutor(max_workers=4) as executor:
        results = list(executor.map(lambda _: claim(), range(4)))
    assert len([value for value in results if value]) == 1
    assert mysql.post(f"/api/v1/jobs/{uuid}/cancel").status_code == 200
    claimed = next(value for value in results if value)
    execute(*claimed, {"convert": lambda ctx: ctx.checkpoint("x", 50, lambda: {})})
    assert mysql.get(f"/api/v1/jobs/{uuid}").json()["status"] == "cancelled"
    assert mysql.post(f"/api/v1/jobs/{uuid}/retry").status_code == 200
    claim()
    with SessionLocal.begin() as db:
        db.execute(
            update(Job)
            .where(Job.id == job_id)
            .values(attempts=3, lease_expires_at=now() - timedelta(seconds=1))
        )
    recover()
    assert mysql.get(f"/api/v1/jobs/{uuid}").json()["error_code"] == "ATTEMPTS_EXHAUSTED"
    assert mysql.get("/api/v1/jobs?status=failed").json()["total"] == 1
