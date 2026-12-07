# Phase 0 — requirements and feasibility

Date: 2026-12-07. Source: the user supplied Research-to-Extension build prompt.

Build an independent research document to extension proposal application. The flow is authenticated upload → extraction and human correction → queued drafting → versioned section editing → queued DOCX/PDF export. Templates define the editable section schema. Administrators manage templates and explicit external AI consent; authors own projects; reviewers may review projects.

## Required constraints

- Python 3.12+, FastAPI, Pydantic v2, SQLAlchemy 2, Alembic, PyMySQL with cryptography. MySQL 8.4/InnoDB/utf8mb4 only, including integration tests.
- React/TypeScript/Vite, Tailwind, shadcn-style accessible components, TipTap restricted document subset, TanStack Query and React Router. FastAPI serves the production SPA; no production Node server.
- Exactly app and db in default Compose. Files in a persistent storage volume; metadata/checksums only in MySQL. No Redis, brokers, AI microservice, or other-system integration. Optional Ollama override only.
- MySQL queue, transactional SKIP LOCKED claims, leases and heartbeats, bounded threads, checkpoint events, retries, cancellation and abandoned-job recovery. LibreOffice semaphore, timeout, unique profile.
- Argon2 passwords, short-lived revocable authentication, role and ownership enforcement, bounded uploads with signature verification, login throttling, no secrets or document bodies in logs/audit. External AI disabled until administrator consent.
- DOCX extraction, text PDF extraction and scanned PDF errors, chunked schema-validated AI with versioned prompts and safe telemetry, deterministic stub, editable extraction preview, autosave versions and restore.
- Template schema stored in DB. Restricted TipTap headings 1–3, paragraphs, bold, italic, lists and simple tables; unsupported nodes/marks rejected. docxtpl render and optional LibreOffice PDF.
- API v1, public UUIDs, pagination, consistent errors, liveness/readiness, generated OpenAPI and frontend types. Responsive requested screens and operational job controls.
- Multi-stage non-root image, migrations on boot, conservative configurable pools/MySQL, backup/restore, CI, real measurements only.

## Feasibility and current environment

The directory was empty and was not a Git repository. Host commands: `python --version` → 3.13.1; `node --version` → 22.14.0; `git --version` → 2.47.1.windows.2. `docker version` finds CLI 28.3.3 but fails connecting to the Docker engine pipe. `soffice` is not on PATH. Use `npm.cmd` because PowerShell script execution blocks npm.ps1. No Docker/MySQL/LibreOffice results may be claimed until run on a capable host. Unit checks may run locally; database integration must never substitute SQLite.

## Risks and defaults

Institution template, identity policy and AI endpoint are unspecified. Ship a generated fixture template and editable schema, a bootstrap administrator from environment, disabled AI by default, and an explicit test/demo stub switch. Provider choice is restricted by server configuration. The UI surfaces external data transfer. Template owners must supply placeholders compatible with the documented RichText mapping. Extraction is heuristic and must be reviewed; output is a draft, never an authoritative interpretation of research. Large input/output limits prevent resource exhaustion. A single app process avoids multiplying worker pools.

Distributed recovery requires fencing: all checkpoint/finalization writes verify the current worker lease. Interrupted external calls can execute again, so checkpoints provide at-least-once processing with idempotent result persistence. Template changes do not mutate existing proposals. Optimistic version checks prevent autosave overwriting concurrent edits. Job parameters contain IDs, never source text or credentials.

## Open questions (non-blocking)

Real institution template, retention period, intended reviewer access policy, approved AI service, production host capacity, and institutional approval for PyMuPDF's license. Defaults: authenticated reviewers read/revise all projects; authors only their own, manual retention, external disabled, one worker, small connection pool. PDF extraction uses PyMuPDF as requested; operators must assess its AGPL/commercial licensing before distribution. No measured capacity recommendation until benchmark runs.

## Phase gates

Each phase has a separate commit and recorded checks in docs/validation.md. Missing infrastructure leaves relevant exit criteria explicitly unverified; it does not justify fabricated passing results. Implement dependent code and runnable CI/harnesses, but release readiness remains conditional on MySQL, Docker, LibreOffice, recovery and E2E checks passing. See ADRs for architecture, queue and document decisions.
