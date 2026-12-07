# ADR 001: two-container modular monolith

Accepted. FastAPI owns domain services, worker threads and static SPA. MySQL 8.4 with PyMySQL/cryptography is the only database. Files use UUID-derived paths on a mounted volume. One Uvicorn process, conservative configurable pools, one worker by default. No auxiliary queue/service is necessary. Production uses Python 3.12; local Python 3.13 is suitable for non-container checks. Test integration against real MySQL only.
