# Validation ledger

All commands are run from the repository root on Windows, unless noted. Integration checks require a reachable real MySQL database and never use SQLite.

| Phase | Checks / outcome |
|---|---|
| 0 | Requirements, constraints, defaults, risks and ADRs recorded. Empty-directory and tool availability inspected. Docker engine pipe unavailable; LibreOffice absent. |
| 1 | Installed dependencies in .venv. `python scripts/create_fixture.py`, `python spikes/subset.py`, and `python spikes/baseline.py` passed (with LibreOffice program directory added to PATH). Actual spike output is in phase1-baseline.json. `ruff check spikes scripts/create_fixture.py` and `mypy --config-file backend/pyproject.toml spikes scripts/create_fixture.py` pass after correcting optional style access. Found installed LibreOffice and initialized a separate MySQL 8.0.45 test instance on loopback port 33307; production remains MySQL 8.4. Container RAM remains not measured. |
| 2 | `ruff check backend`, `mypy --config-file backend/pyproject.toml backend/app`, `pytest backend/tests -q` (2 passed); `alembic -c backend/alembic.ini upgrade head` and `current` show 001 on real isolated MySQL. Frontend lint/type/test/build run with npm.cmd. Docker runtime build/start unverified because daemon unavailable. Compose configuration requires the documented .env setup. |
| 3 | Full explicit Alembic migration generated/applied on MySQL. `pytest backend/tests -q` with TEST_DATABASE_URL ran 3 tests including streamed upload/checksum/deduplication/download, template validation, access control and logout. `python scripts/explain.py` records observed query plans in explain.md. Ruff and mypy pass. |
| 4 | `ruff check backend`, mypy and real-MySQL pytest pass (5 tests). Recovery test starts a separate Python OS process, waits for its committed checkpoint, kills it, expires its lease, recovers/reclaims the job, rejects the stale owner and verifies no repeated completed step. Concurrent claims, cancellation, retry and attempt exhaustion tested. |
| 5 | Ruff/mypy and pytest pass (11 tests). Real MySQL exercises extraction correction → stub/manual draft → edits → conflict → version list/restore → regeneration, plus external consent and audit routes. Ollama/external adapters use mocked HTTP transports in shared provider contract tests; no live provider credentials were available. Scanned-PDF rejection and chunk limits tested. |

Unverified infrastructure gates must be run using CI and docs/operations.md before release.
