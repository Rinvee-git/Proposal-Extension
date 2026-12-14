# Research-to-Extension Proposal Converter

A FastAPI/MySQL application for turning completed research into editable, versioned extension proposals. Upload DOCX or text PDFs, review extracted findings, draft with a configured AI provider or write manually, then export an institution DOCX and optionally PDF.

React, TypeScript, Tailwind/shadcn-style components, TipTap, TanStack Query and React Router form the UI. FastAPI serves its compiled assets and runs a bounded MySQL-backed worker pool. The default deployment has exactly two services: app and MySQL 8.4. Documents live in a storage volume; no Redis, broker, production Node server or separate AI service is used.

## Start

1. Copy `.env.example` to `.env`. Replace DB_PASSWORD, DB_ROOT_PASSWORD, JWT_SECRET and BOOTSTRAP_PASSWORD with unique values. Use a URL-safe alphanumeric database password; the JWT secret must have at least 32 characters and bootstrap password at least 12. Set BOOTSTRAP_EMAIL and the origin for your deployment.
2. Run `docker compose -f docker-compose.yml up --build -d --wait` on a Docker host.
3. Open [localhost:8000](http://localhost:8000) (or your configured `APP_PORT`) and sign in with the bootstrap credentials. Migrations, the first administrator, and the supplied **QF-EX02 Extension Proposal** template are initialized automatically. Additional template versions can be uploaded through Templates.

Default AI is disabled; the complete manual drafting flow works without any AI endpoint. For deterministic verification set ENABLE_STUB_PROVIDER=true and AI_PROVIDER=stub. The stub produces visibly labeled test drafts, not research analysis. Ollama requires an available model on OLLAMA_BASE_URL; an optional Compose override is supplied. External AI requires environment credentials **and** an administrator's confirmed opt-in in Settings. Its off-site transfer is visible and audited.

For automatic local drafting, follow [local AI setup](docs/operations.md#local-ai-proposal-generation). Uploaded research is drafted into one proposal using the selected template, including its table matrices. AI output is a proposal draft: verify factual claims, costs, schedules and missing-information markers before submission.

Drafting uses section-specific evidence and instructions within the existing QF-EX02 format. Reviewed extraction corrections take priority; long sources are selected into bounded evidence packets rather than concatenated into repeated section drafts. Administrative fields copy explicit source values directly, with absent values marked `For confirmation`; a beneficiary group named in recommendations can still be extracted by the model. Research objectives and methods are labelled as background. Objectives, implementation, monitoring and outcomes have distinct tasks. Concrete date, amount and quantity checks trigger model corrections before a section is saved. Canonical model-generated table rows use named fields, which the app maps into the original form columns. Exact duplicate table headers are removed, while misplaced headers and incomplete narrative sentences require regeneration. Canonical budget rows require item-specific source values, and complete row/column totals are calculated with decimal arithmetic; missing values remain `For confirmation`. These checks reduce concrete-value errors, but do not establish factual accuracy of every qualitative claim. A model can still exhaust validation retries, in which case the conversion identifies the failed section instead of accepting invalid output.

Institutional Google sign-in is available when configured: a verified university Workspace account must match an active HRMIS employee. Eligible first-time users receive User access (the internal author role); administrator-assigned roles and disabled-account restrictions are preserved. See [institutional sign-in setup](docs/operations.md#institutional-google-sign-in) for the exact callback, environment settings and Google Cloud configuration. Password login remains available.

Administrators manage accounts under **Users**: create password accounts, assign User/Reviewer/Admin roles, disable or enable access, and reset passwords. Changes to roles, access, or passwords invalidate existing sessions and are audited. The designated owner, `rbetonio@southernleytestateu.edu.ph`, is a protected administrator. New Google sign-ins cannot select their own role. Account creation is administrator-only; credentials must be shared securely because the system does not send account invitation emails. See [ADR 007](docs/adr/007-user-management.md).

Role permissions follow the fixed policy in [ADR 008](docs/adr/008-role-permissions.md). Effective permissions are returned by `/api/v1/auth/me` and enforced independently by the API. This version does not include an interactive permission editor.

| Access | User | Reviewer | Admin |
| --- | --- | --- | --- |
| Projects and jobs | Own projects | Existing review scope | All |
| Templates | View active templates and schemas | View active templates and schemas | Upload, edit, activate, deactivate |
| Global AI settings | View | View | Edit |
| Personal theme and motion | Edit | Edit | Edit |
| User management and audit logs | No | No | Yes |

Before export, review every section and confirm the listed versions. Changed versions require a fresh acknowledgement; the queued export keeps its reviewed snapshot. DOCX export is always available. To include LibreOffice, set PDF_ENABLED=true before building. Otherwise the image omits LibreOffice and the PDF control is hidden. PDF conversion is serialized and uses isolated profiles and a timeout.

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
- [Current container measurements](docs/measurements/2026-12-09.md), [four-worker results](docs/measurements/2026-12-09-workers4.md), [UI and brand measurements](docs/measurements/2026-12-09-ui.md), [earlier observations](docs/measurements/2026-12-07.md), [security review](docs/security.md), [release checks and footprint](docs/release.md)
- [UI motion measurements and browser checks](docs/measurements/ui-motion.md)

The 2026-12-09 revalidation passed 30 backend tests against MySQL 8.4.13, 18 frontend tests, lint/types/format checks, and the real-backend browser flow. Actual two-container lean/PDF builds, fresh startup/migrations, SIGKILL restart recovery, reviewed DOCX/PDF export and Compose backup/restore were verified. Supplied mascot artwork remains unchanged. Repeated container measurements with one and four workers, image footprints, Lighthouse and shipped asset sizes are recorded in [the release report](docs/release.md). Small stub fixtures do not establish production capacity or live AI quality. The GitHub Actions workflow is configured but has not been run remotely in this session.

PyMuPDF is used for PDF input as requested. Review its AGPL/commercial license against your institution's distribution requirements before release. Scanned PDFs/OCR, collaborative live editing and automatic institutional approval are outside this version.
