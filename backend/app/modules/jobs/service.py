import logging
import threading
import time
import uuid
from collections.abc import Callable
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.db import SessionLocal
from app.models import AIRun, Job, JobEvent, Project

logger = logging.getLogger(__name__)


def now() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


class LeaseLost(Exception):
    pass


class Cancelled(Exception):
    pass


class JobFailure(Exception):
    def __init__(self, code: str, message: str):
        self.code = code
        self.message = message
        super().__init__(code)


def recover() -> int:
    with SessionLocal.begin() as db:
        jobs = db.scalars(
            select(Job)
            .where(Job.status == "running", Job.lease_expires_at < now())
            .with_for_update(skip_locked=True)
        ).all()
        for job in jobs:
            for run in db.scalars(
                select(AIRun).where(AIRun.job_id == job.id, AIRun.validation_status == "running")
            ):
                run.validation_status = "interrupted"
            job.status = (
                "cancelled"
                if job.cancel_requested
                else ("failed" if job.attempts >= job.max_attempts else "queued")
            )
            job.locked_by = None
            job.lease_expires_at = None
            if job.status == "failed":
                job.error_code = "ATTEMPTS_EXHAUSTED"
                job.error_message = "Worker lease expired; retry limit reached"
                project = db.get(Project, job.project_id)
                if project and job.type == "convert":
                    project.status = "failed"
            if job.status in {"failed", "cancelled"}:
                job.completed_at = now()
            db.add(JobEvent(job_id=job.id, step="recovery", status=job.status, detail={}))
        return len(jobs)


def claim() -> tuple[int, str] | None:
    with SessionLocal.begin() as db:
        job = db.scalar(
            select(Job)
            .where(Job.status == "queued", Job.cancel_requested.is_(False))
            .order_by(Job.lease_expires_at, Job.id)
            .limit(1)
            .with_for_update(skip_locked=True)
        )
        if job is None:
            return None
        token = uuid.uuid4().hex
        job.status = "running"
        job.locked_by = token
        job.attempts += 1
        job.started_at = job.started_at or now()
        job.completed_at = None
        job.heartbeat_at = now()
        job.lease_expires_at = now() + timedelta(seconds=settings.job_lease_seconds)
        return job.id, token


class JobContext:
    def __init__(self, job_id: int, token: str):
        self.job_id = job_id
        self.token = token

    def owned(self, db: Session, *, allow_cancel: bool = False) -> Job:
        job = db.scalar(select(Job).where(Job.id == self.job_id).with_for_update())
        if (
            not job
            or job.status != "running"
            or job.locked_by != self.token
            or not job.lease_expires_at
            or job.lease_expires_at <= now()
        ):
            raise LeaseLost()
        if job.cancel_requested and not allow_cancel:
            raise Cancelled()
        return job

    def heartbeat(self) -> None:
        with SessionLocal.begin() as db:
            job = self.owned(db, allow_cancel=True)
            job.heartbeat_at = now()
            job.lease_expires_at = now() + timedelta(seconds=settings.job_lease_seconds)

    def checkpoint(
        self,
        step: str,
        progress: int,
        work: Callable[[], dict],
        persist: Callable[[Session, dict], dict] | None = None,
    ) -> dict:
        with SessionLocal.begin() as db:
            self.owned(db)
            existing = db.scalar(
                select(JobEvent)
                .where(
                    JobEvent.job_id == self.job_id,
                    JobEvent.step == step,
                    JobEvent.status == "succeeded",
                )
                .limit(1)
            )
            if existing:
                return existing.detail
            db.add(JobEvent(job_id=self.job_id, step=step, status="running", detail={}))
        started = time.perf_counter()
        try:
            result = work()
            with SessionLocal.begin() as db:
                job = self.owned(db)
                detail = persist(db, result) if persist else result
                detail = {**detail, "duration_ms": round((time.perf_counter() - started) * 1000)}
                db.add(JobEvent(job_id=self.job_id, step=step, status="succeeded", detail=detail))
                job.progress = max(job.progress, min(progress, 99))
                return detail
        except Exception as exc:
            try:
                with SessionLocal.begin() as db:
                    self.owned(db)
                    db.add(
                        JobEvent(
                            job_id=self.job_id,
                            step=step,
                            status="failed",
                            detail={
                                "error_code": exc.code
                                if isinstance(exc, JobFailure)
                                else "STEP_FAILED",
                                "duration_ms": round((time.perf_counter() - started) * 1000),
                            },
                        )
                    )
            except Exception:
                pass  # Original failure wins if ownership or the database is unavailable.
            raise

    def finish(
        self,
        status: str,
        result: dict | None = None,
        code: str | None = None,
        message: str | None = None,
    ) -> None:
        with SessionLocal.begin() as db:
            job = self.owned(db, allow_cancel=True)
            if job.cancel_requested:
                status = "cancelled"
            job.status = status
            job.result = result or {}
            job.error_code = code
            job.error_message = message
            job.progress = 100 if status == "succeeded" else job.progress
            job.completed_at = now()
            for run in db.scalars(
                select(AIRun).where(AIRun.job_id == job.id, AIRun.validation_status == "running")
            ):
                run.validation_status = "interrupted"
            job.locked_by = None
            job.lease_expires_at = None
            if job.type == "convert":
                project = db.get(Project, job.project_id)
                if project:
                    project.status = "in_review" if status == "succeeded" else status
            db.add(JobEvent(job_id=job.id, step="complete", status=status, detail={}))


Handler = Callable[[JobContext], dict]


def execute(job_id: int, token: str, handlers: dict[str, Handler]) -> None:
    context = JobContext(job_id, token)
    heartbeat_stop = threading.Event()

    def heartbeat():
        while not heartbeat_stop.wait(settings.job_lease_seconds / 3):
            try:
                context.heartbeat()
            except Exception:
                # Do not log SQL parameters or document/provider content.
                return

    thread = threading.Thread(target=heartbeat, name="job-heartbeat", daemon=True)
    thread.start()
    try:
        with SessionLocal() as db:
            job = context.owned(db)
            kind = job.type
        if kind not in handlers:
            raise JobFailure("UNSUPPORTED_JOB", "This job type is unavailable")
        context.finish("succeeded", handlers[kind](context))
    except LeaseLost:
        return
    except Cancelled:
        try:
            context.finish("cancelled")
        except LeaseLost:
            pass
    except Exception as exc:
        code = exc.code if isinstance(exc, JobFailure) else "PROCESSING_FAILED"
        message = (
            exc.message
            if isinstance(exc, JobFailure)
            else "Processing failed; review the input and server configuration"
        )
        try:
            context.finish("failed", code=code, message=message)
        except LeaseLost:
            pass
        logger.warning("Job failed with code %s", code)
    finally:
        heartbeat_stop.set()
        thread.join(timeout=2)


class WorkerPool:
    def __init__(self, handlers: dict[str, Handler]):
        self.handlers = handlers
        self.stop = threading.Event()
        self.threads: list[threading.Thread] = []

    def start(self) -> None:
        recover()
        for index in range(settings.job_workers):
            thread = threading.Thread(target=self.loop, name=f"worker-{index}", daemon=True)
            self.threads.append(thread)
            thread.start()

    def loop(self) -> None:
        last_recovery = 0.0
        while not self.stop.is_set():
            try:
                if time.monotonic() - last_recovery > settings.job_lease_seconds / 2:
                    recover()
                    last_recovery = time.monotonic()
                claimed = claim()
                if claimed:
                    execute(*claimed, self.handlers)
                    continue
            except Exception:
                logger.warning("Queue operation unavailable; retrying")
            self.stop.wait(settings.job_poll_seconds)

    def shutdown(self) -> None:
        self.stop.set()
        for thread in self.threads:
            thread.join(timeout=2)
        # Still-running threads keep their lease until process exit, then recovery resumes them.
