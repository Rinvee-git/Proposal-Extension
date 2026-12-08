# Research-to-Extension Proposal Converter

A FastAPI/MySQL application for turning completed research into editable, versioned extension proposals. Upload DOCX or text PDFs, review extracted findings, draft with a configured AI provider or write manually, then export an institution DOCX and optionally PDF.

React, TypeScript, Tailwind/shadcn-style components, TipTap, TanStack Query and React Router form the UI. FastAPI serves its compiled assets and runs a bounded MySQL-backed worker pool. The default deployment has exactly two services: app and MySQL 8.4. Documents live in a storage volume; no Redis, broker, production Node server or separate AI service is used.

## Start

1. Copy `.env.example` to `.env`. Replace DB_PASSWORD, DB_ROOT_PASSWORD, JWT_SECRET and BOOTSTRAP_PASSWORD with unique values. Use a URL-safe alphanumeric database password; the JWT secret must have at least 32 characters and bootstrap password at least 12. Set BOOTSTRAP_EMAIL and the origin for your deployment.
2. Run `docker compose up --build -d` on a Docker host.
3. Open [localhost:8000](http://localhost:8000) (or your configured `APP_PORT`) and sign in with the bootstrap credentials. Migrations, the first administrator, and the supplied **QF-EX02 Extension Proposal** template are initialized automatically. Additional template versions can be uploaded through Templates.

Default AI is disabled; the complete manual drafting flow works without any AI endpoint. For deterministic verification set ENABLE_STUB_PROVIDER=true and AI_PROVIDER=stub. The stub produces visibly labeled test drafts, not research analysis. Ollama requires an available model on OLLAMA_BASE_URL; an optional Compose override is supplied. External AI requires environment credentials **and** an administrator's confirmed opt-in in Settings. Its off-site transfer is visible and audited.

For automatic local drafting, follow [local AI setup](docs/operations.md#local-ai-proposal-generation). Uploaded research is drafted into one proposal using the selected template, including its table matrices. AI output is a proposal draft: verify factual claims, costs, schedules and missing-information markers before submission.

DOCX export is always available. To include LibreOffice, set PDF_ENABLED=true before building. Otherwise the image omits LibreOffice and the PDF control is hidden. PDF conversion is serialized and uses isolated profiles and a timeout.

## Development and verification

Use Python 3.12+ and Node 22. Run commands from the repository root. Install the backend with `python -m pip install -c backend/constraints.txt -e './backend[dev]'`, and the frontend with `npm --prefix frontend ci`. On Windows use `npm.cmd` if PowerShell blocks npm.ps1.

Configure a real MySQL DATABASE_URL, then run `alembic -c backend/alembic.ini upgrade head`. Build with `npm --prefix frontend run build` and start `uvicorn app.main:app --host 127.0.0.1 --port 8000`. Vite development mode is optional (`npm --prefix frontend run dev`); production assets are served by FastAPI.

Checks:

```text
ruff check backend scripts spikes
mypy --config-file backend/pyproject.toml backend/app
pytest backend/tests
npm --prefix frontend run lint
npm --prefix frontend run typecheck
npm --prefix frontend test
npm --prefix frontend run build
python scripts/generate_openapi.py
npm --prefix frontend run test:e2e
```

Set TEST_DATABASE_URL to a **dedicated MySQL database ending in `_test`** before pytest or Playwright. Integration fixtures recreate tables in that database. SQLite is rejected. MySQL client tools are needed for the dump/restore test; LibreOffice is needed for real PDF tests. Set E2E_PYTHON if the desired Python is not on PATH, and E2E_CHANNEL=chrome to use an installed Chrome instead of Playwright Chromium. Browser tests use a separate port (8107 by default), a real backend, real MySQL and the stub provider. CI provisions MySQL 8.4, installs document/client tools, runs all checks/E2E and builds the Docker image.

The generated API contract is checked into backend/openapi.json and frontend/src/api.generated.d.ts. Regenerate after endpoint/schema changes; CI rejects drift. Python constraints and npm's lockfile record dependency versions. Updating constraints requires rerunning checks.

## Documentation and verification status

- [Requirements and decisions](docs/phase0.md), [ADRs](docs/adr/001-modular-monolith.md), [validation ledger](docs/validation.md)
- [Deployment, backup, restore and upgrades](docs/operations.md)
- [Templates and editor subset](docs/templates.md), [benchmark reproduction](docs/benchmark.md)
- [Observed measurements](docs/measurements/2026-12-07.md), [security review](docs/security.md), [release checks and footprint](docs/release.md)
- [UI motion measurements and browser checks](docs/measurements/ui-motion.md)

The implementation has been exercised locally against real MySQL 8.0.45 and LibreOffice, including a killed worker process, backup/restore and browser export. Docker is now available: app image builds and the default app/MySQL 8.4 startup have been observed, including the institution template and motion UI updates. Container-restart crash recovery, PDF-enabled image builds, image footprint and container resource measurements remain unverified. UI measurements use a deterministic browser fixture, not backend capacity tests. Do not treat the local fixture timings as production capacity or the configured CI as an observed CI run.

PyMuPDF is used for PDF input as requested. Review its AGPL/commercial license against your institution's distribution requirements before release. Scanned PDFs/OCR, collaborative live editing and automatic institutional approval are outside this version.
