# ADR 001: two-container modular monolith

Accepted. FastAPI owns domain services, worker threads and static SPA. MySQL 8.4 with PyMySQL/cryptography is the only database. Files use UUID-derived paths on a mounted volume. One Uvicorn process, conservative configurable pools, one worker by default. No auxiliary queue/service is necessary. Production uses Python 3.12; local Python 3.13 is suitable for non-container checks. Test integration against real MySQL only.

Connections use READ COMMITTED. Project row locks serialize conversion requests; subsequent active-job checks must see a predecessor's committed insert even if authorization queried earlier in the transaction. Repeatable-read snapshots would retain the earlier view. READ COMMITTED provides fresh statement reads without introducing a project-to-job row lock order that conflicts with worker finalization. Explicit locking still protects job claims/leases and section version writes.
