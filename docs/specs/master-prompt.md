Codex Master Prompt (single paste)
Before pasting: put mascot.png and mascot-mark.png in frontend/public/brand/ and the original mighty-kingfisher-student-blue.png in docs/brand-source/ of the repository. Then copy everything below the line into Codex as one message. Nothing else needs to be attached.
Build a new, independent web application: the Research-to-Extension Proposal Conversion System, for the university (SLSU). A user uploads a completed research document (.docx or .pdf). A configurable AI provider drafts an extension proposal section by section. A human edits it in a rich-text editor. The system exports it to the institution's .docx template and to PDF. AI drafts are always reviewed by a human before export.
1. Working rules
1.  Work in the phases in section 12. Finish a phase, run its tests, commit with a clear message, then continue.
2.  Before any production code, create docs/phase0.md (requirements, feasibility, risks, open questions) and ADRs in docs/adr/ from this prompt. If something is missing, record it in docs/open-questions.md, choose the simplest reasonable default, and continue. Do not stop to ask unless the project truly cannot proceed.
3.  Never fabricate benchmarks or measurements. Any number you report must come from a command you ran, with the command and environment recorded. If you cannot measure (for example no Docker in your sandbox), write the harness and write "not measured" with the reason.
4.  Prefer the simplest thing that works. No speculative abstractions, no extra services, no premature optimization.
5.  Every phase ends with passing lint, type checks and tests. Never commit secrets; provide .env.example only.
2. Hard constraints
• Backend: Python, FastAPI, Pydantic, SQLAlchemy, Alembic. No Laravel or PHP.
• Primary database: MySQL with InnoDB. No SQLite, including in tests (test against a real MySQL container).
• Driver: PyMySQL (plus the cryptography package for caching_sha2_password). Justify any other driver in an ADR.
• No separate AI microservice. AI and document processing are modules inside the FastAPI backend.
• No Redis, no message broker, no extra microservices. Jobs are queued in MySQL.
• No Node.js dev server in production. Vite compiles to static files; FastAPI serves them.
• Deployment is exactly two containers: app and db (MySQL). Docker, Docker Compose, multi-stage builds, persistent volumes.
• Documents live on the filesystem volume. The database stores metadata only (path, size, MIME type, SHA-256). No large BLOBs.
• Local AI (Ollama) is optional and not in the default Compose file.
• Independent from any other system (no RipeTeam dependency, naming or integration).
• Resource efficiency matters: small DB pool, limited job concurrency, conservative MySQL configuration.
• No Three.js, React Three Fiber, or animation libraries. The 3D look is CSS-only. Any new runtime dependency needs an ADR.
3. Technology stack
• Frontend: React, TypeScript, Vite, Tailwind CSS, shadcn/ui, TipTap (editor), TanStack Query, React Router.
• Backend: Python 3.12+, FastAPI, Pydantic v2 with pydantic-settings, SQLAlchemy 2.x, Alembic, PyMySQL, httpx, argon2-cffi (or bcrypt), PyJWT, pytest.
• Documents: python-docx, docxtpl, PyMuPDF (PDF input only), LibreOffice headless for DOCX to PDF.
• Tooling: ruff, mypy, pytest; ESLint, Prettier, Vitest; Playwright for one end-to-end test.
4. Architecture
One FastAPI modular monolith. Modules call each other through service functions, never over HTTP.
backend/app/
  main.py          app, /api router, static mount + SPA fallback, lifespan (start/stop workers)
  core/            config, security, logging, db engine/session
  models/          SQLAlchemy models
  modules/         auth, projects, documents, proposals, templates, jobs, ai, export
                   (each: router.py, schemas.py, service.py, repository.py)
Flow: upload stores the file and a documents row; starting a conversion creates a conversion_jobs row; a worker runs extract, chunk, AI draft per section, validate, save; the frontend polls job status; the user edits sections in TipTap (each save creates a section_versions row); export creates a job (docxtpl render, then optional LibreOffice PDF).
FastAPI serves /api/* and the compiled frontend, with an index.html fallback for client routes.
5. Job system (MySQL-backed)
• Table conversion_jobs: type (convert, export_docx, export_pdf), status (queued, running, succeeded, failed, cancelled), progress, attempts, max_attempts, locked_by, lease_expires_at, heartbeat_at, error_code, error_message, params JSON.
• Workers claim jobs with SELECT ... FOR UPDATE SKIP LOCKED, take a lease, and heartbeat while running.
• Workers are threads inside the app process. JOB_WORKERS defaults to 1. A separate semaphore limits LibreOffice to 1 concurrent conversion, run as a subprocess with a timeout and an isolated profile directory.
• Recovery: on startup and periodically, expired-lease jobs return to queued, or become failed when attempts >= max_attempts.
• Checkpointing: each pipeline step writes a job_events row; a retried job resumes after the last completed step.
• Cancellation sets a flag checked between steps.
• Tests must include killing a worker mid-job and verifying recovery.
6. AI provider layer
One interface in modules/ai: generate_structured(system, prompt, schema, timeout_s) returning a validated Pydantic model. Implementations: disabled, ollama (HTTP to OLLAMA_BASE_URL, may be another host), external (authorized API; URL, model and key from environment variables), plus a deterministic stub provider for tests and benchmarks.
• External is off by default and needs an explicit admin setting. The UI warns when document text will leave the server.
• Parse output into Pydantic models; on failure retry with the error appended up to a configurable limit, then record the failure.
• Chunk long documents and draft section by section; never send a whole thesis in one prompt.
• Prompts live in versioned files in modules/ai/prompts/. Record an ai_runs row per call (provider, model, prompt version, token counts if available, duration, validation status, retries). Never store API keys or full document text in it.
7. Document processing
• Extract: python-docx for .docx (headings, paragraphs, lists, tables); PyMuPDF for text-based PDFs. Scanned PDFs are out of scope: detect no extractable text and return a clear error.
• Render: docxtpl with a template .docx. Convert TipTap JSON to docx through a restricted subset: H1 to H3, paragraphs, bold, italic, bullet and ordered lists, simple tables. Restrict the editor to the same subset so nothing is silently dropped.
• PDF: soffice --headless --convert-to pdf as a subprocess with timeout. PDF export can be disabled by an environment flag so a lean build can omit LibreOffice.
• Provide a sample template in backend/tests/fixtures/ with placeholders for title, rationale, objectives, target beneficiaries, activities, budget, evaluation. The placeholder schema is stored in templates.placeholder_schema, not hard-coded, because the owner will replace the template with the institution's real one.
8. Database (MySQL / InnoDB)
Conventions: utf8mb4, InnoDB, BIGINT UNSIGNED auto-increment keys plus a public uuid column, created_at/updated_at everywhere, explicit foreign keys with deliberate ON DELETE, indexes only where a query needs them (verify with EXPLAIN), every change via Alembic.
Table
Key columns
users
email (unique), password_hash, role (admin, reviewer, author), is_active
research_projects
owner_id FK, title, status; index (owner_id, status)
documents
project_id FK, kind (source, template_input, export), original_name, storage_path, mime_type, size_bytes, sha256; unique (project_id, sha256, kind)
extractions
document_id FK, structure JSON, extractor_version
templates
name, version, document_id FK, placeholder_schema JSON, is_active
proposals
project_id FK, template_id FK, title, status
proposal_sections
proposal_id FK, key, position, content JSON (TipTap), current_version; unique (proposal_id, key)
section_versions
section_id FK, version_no, content JSON, source (ai, user), ai_run_id FK nullable; unique (section_id, version_no)
conversion_jobs
see section 5; index (status, lease_expires_at)
job_events
job_id FK, step, status, detail JSON; index (job_id, created_at)
ai_runs
job_id FK, provider, model, prompt_version, input_tokens, output_tokens, duration_ms, validation_status, retry_count
audit_log
user_id FK, action, entity_type, entity_id; index (entity_type, entity_id)
app_settings
key (unique), value JSON (non-secret settings)
SQLAlchemy pool settings come from configuration: DB_POOL_SIZE (small default such as 5), DB_MAX_OVERFLOW (such as 2), pool_recycle, pool_pre_ping=True.
9. API (/api/v1)
JSON, Pydantic schemas, error format {"error":{"code","message"}}, pagination on lists. Generate OpenAPI and derive frontend types from it.
• Auth: POST /auth/login, POST /auth/logout, GET /auth/me, GET /auth/providers (which sign-in options are configured).
• Projects: GET/POST /projects, GET/PATCH /projects/{id}.
• Documents: POST /projects/{id}/documents (multipart), GET /documents/{id}/download.
• Extraction: GET/PUT /projects/{id}/extraction (user corrections).
• Jobs: POST /projects/{id}/conversions, GET /jobs, GET /jobs/{id}, POST /jobs/{id}/cancel, POST /jobs/{id}/retry.
• Proposals: GET /proposals/{id}, GET/PUT /proposals/{id}/sections/{key}, GET .../versions, POST .../regenerate, POST .../restore/{version}, POST /proposals/{id}/exports (format docx or pdf).
• Templates: GET/POST /templates, PATCH /templates/{id}. Settings (admin): GET/PATCH /settings.
• Health: GET /health, GET /health/ready (checks the database).
Security: Argon2 or bcrypt, short-lived tokens, role checks on every route, login rate limiting, upload validation (extension, magic bytes, size limit, generated storage names, no path traversal), never log document contents or keys, external AI use confirmed in the UI and audit-logged.
10. UI specification
React, Tailwind, shadcn/ui. Responsive; sidebar collapses on narrow screens; interactive elements at least 44 px tall; real button, a, label elements; icon-only buttons have aria-label; WCAG AA contrast in light and dark modes.
10.1 Design tokens (single file frontend/src/styles/tokens.css; no hard-coded hex in components)
Token
Value
Use
bg
#EEF2FD
page background, with glow radial-gradient(900px 500px at 85% -10%, #D4DEFC, transparent 60%)
surface
#FFFFFF
cards
surface-glass
rgba(255,255,255,.88) + blur(8px)
login card, overlays
border / border-strong
#D5DCF3 / #BCC6EA
cards, tables / inputs
text / text-muted
#101A4A / #5B6594
body / helper
navy
#14206B
wordmark, stat values
primary / primary-2
#2D50E0 / #2F6BC8
buttons gradient 135deg
primary-dark / primary-tint
#1A2F9E / #E4EAFD
active nav text / active bg
sky / sky-soft
#4EA0FF / #6EA8FF
charts, bar tops, shimmer
grid-line
#C9D4F7
login floor
Status badges: success #DFF3E6/#16613A; info and running #DDE9FB/#1D4A8F; warning #FBECD0/#7A4A05; destructive #FDE2E2/#9B1C1C; neutral #E6EAF9/#3A4478. Provide a full dark palette (background near #0B1033, surface #141B4D, text #E8ECFF, primary raised to #5B7BFF) and persist the theme per user. Font: Inter (400 to 700) with system fallback. Radius 8 px controls, 12 px cards; card padding 20 px; page title 24 px bold.
Primary button: linear-gradient(135deg,#2D50E0,#2F6BC8), white text, shadow 0 6px 14px -6px rgba(45,80,224,.7), hover lift 2 px. Card shadow 0 1px 2px rgba(20,32,107,.06), 0 8px 24px -12px rgba(20,32,107,.18); hover 0 2px 4px rgba(20,32,107,.08), 0 22px 40px -16px rgba(20,32,107,.30). Focus ring: 2 px primary plus 0 0 0 4px rgba(45,80,224,.18).
10.2 App shell
Left sidebar 224 px, white, right border. Top: the mascot mark (36 px, circular) beside the product name "Proposal Converter" (name and alt text come from brand.config.ts). Nav: Projects, Templates, Jobs, Settings (Templates and Settings admin-only). Active item: primary-tint background, primary-dark bold text. Main area padding 28/36 px, 20 px vertical gap. Every page opens with a header row: title and one-line subtitle left, primary action right.
10.3 Screens
• Login /login: two panels, stacking on narrow screens. Left brand panel (about 55%): pale lavender-blue with a radial glow; a perspective grid floor (div with two crossed linear-gradient line patterns, 48 px cells, perspective(500px) rotateX(62deg), transform-origin: bottom, about 80% opacity); the full Mighty Kingfisher mascot (mascot.png, uncropped, transparent, about 400 px tall, drop-shadow(0 24px 24px rgba(20,32,107,.35)), 6 s float animation) centered; wordmark below (56 px bold, navy with the second word in primary) and the tagline "UPLOAD · DRAFT · EXPORT" (12 px, letter-spacing .3em); three floating pill chips ("Abstract", "Methodology", "H₀ rejected"; 2 px #CFD8F7 border, white at 70%, primary bold text, 6 s float, staggered); three 3D blue bars at the lower right (rotateY(-25deg), gradient sky to primary, dark primary-dark side face, grow-in once). Right panel: glass card, max width 440 px: "Welcome back", "Sign in to continue to your workspace.", Email, Password with an inline show/hide button (aria-label, aria-pressed), full-width gradient Sign in (loading state, inline role="alert" error, rate-limit message with retry-after), and an "OR SIGN IN WITH" divider with a Google button shown only if GET /auth/providers reports it (optional, off by default, OAuth code flow with PKCE, no tokens in localStorage). Under 900 px wide, hide the full mascot or show the mark above the form so the form stays above the fold.
• Projects /projects: header "Projects" / "Research documents and their extension proposals" with New conversion; three stat cards (Running jobs, Awaiting review, Exported; real counts from the API); card "Recent projects" with a table (Project with source file muted below; Status badge Converting/In review/Exported/Failed; Template; Updated, relative). Empty, loading and error states.
• New conversion /projects/new: header plus a step badge ("Step 1 of 4: Upload"; steps Upload, Extraction preview, Generate, Review). Left column (about 60%): card Source document (dashed drop zone, "Drop a .docx or .pdf here", "Type, size and checksum are validated on upload", Choose file, progress and validation errors) and card Options (selects Proposal template and AI provider: Ollama (local), External API (admin-approved), Disabled (manual drafting); only configured options shown; the off-site data warning is prominent when External is selected). Right column (about 40%): card Job progress with a progress bar and step list (Extract structure, Split into chunks, Draft sections, Validate output; Queued/Running/Done/Failed), helper text "Progress is saved after each step. If the server restarts, the job resumes from the last completed step.", Cancel job; poll every 2 s while running. Include an Extraction preview step where the user can correct detected structure (title, objectives, methods, findings, recommendations) before AI generation.
• Proposal editor /proposals/:id: header with the title, "Draft v{n} - saved" (with saving and error states) and buttons Export DOCX (secondary) and Export PDF (primary; hidden when PDF is disabled); exports are jobs with a toast and download link. Three columns: Sections list (210 px, driven by the template's placeholder schema); TipTap editor card with a toolbar (Bold, Italic, Heading 2, List, Table), line height 1.7, 15 px body, debounced autosave creating a version each save; right column (260 px) with Draft source (badge AI draft or Edited, provider, validation status, Regenerate section) and Versions (v3 - You - time, v1 - AI draft - time; preview with Restore). Regenerate never overwrites user text without first creating a version.
• Templates (admin): list, upload .docx, edit placeholder schema, activate versions. Jobs: table with type, status, progress, attempts, started, duration; filter; retry failed; cancel running. Settings (admin): AI provider selection, external-AI toggle with a confirmation dialog about off-site transfer, read-only environment-driven limits, link to the audit log, and a Reduce motion toggle.
10.4 Motion (CSS only)
Only animate transform and opacity. Build small components in frontend/src/components/motion/: DepthCard (hover on pointer devices: perspective(900px) translateY(-4px) rotateX(2deg) rotateY(-2.5deg), 350 ms, optional pointer tilt up to about 4 degrees with one rAF-throttled handler), RiseIn (from opacity:0; perspective(900px) translateY(28px) rotateX(-10deg), 700 ms, cubic-bezier(.2,.7,.2,1), animation-fill-mode: backwards, staggered by 80 ms, only on first mount), LayerStack (96 by 80 px isometric stack of three translucent primary planes at 0, 16, 32 px translateZ, 5 s float loop; used beside the Projects header button and above the upload drop zone), ShimmerProgress (200% gradient primary, sky-soft, primary, 1.6 s loop while running), StatusBadge (running variant pulses). Nav items tilt slightly on hover.
Rules: the TipTap writing area, form fields and tables never animate or tilt. Looping animations are limited to LayerStack, ShimmerProgress, the running badge and the login decor, and pause when offscreen or the tab is hidden. Respect prefers-reduced-motion and the in-app Reduce motion setting (test that no element animates when enabled). Decorative 3D elements are aria-hidden. Nothing blocks clicks or conveys status by motion alone.
10.5 Brand: Mighty Kingfisher mascot
Official artwork supplied by the owner (the SLSU Mighty Kingfisher, a student mascot in a light-blue shirt with a lanyard ID). Files already in the repository: frontend/public/brand/mascot.png (full, transparent), frontend/public/brand/mascot-mark.png (512 px circular head-and-shoulders mark), and the unmodified master in docs/brand-source/. Do not redraw, trace, recolor, restyle or AI-regenerate it; resize and compress only. Use it only through frontend/src/components/brand/Logo.tsx with variant full or mark and a size prop; alt text "Mighty Kingfisher mascot". Keep aspect ratio and about 10% clear space; never place the full mascot in a circle or card. Generate favicon and app-icon sizes (16, 32, 180, 192, 512) from the mark with a script in scripts/. Optimize at build time and record the shipped sizes. If the files are missing, build anyway with a neutral placeholder and a warning. Add docs/brand-source/README.md stating the mascot belongs to the university and is used with the owner's authorization. Exported documents include the mark only if the template schema declares a logo slot.
11. Deployment
• Dockerfile (multi-stage): (1) frontend-build: Node, npm ci, npm run build, carry only dist/; (2) backend-deps: Python slim, dependencies into a virtualenv; (3) runtime: Python slim, copy the venv, code and dist/, install LibreOffice headless components only when a build argument enables PDF, run as non-root, no Node or build tools.
• docker-compose.yml: exactly two services. db: MySQL 8.4 LTS (or 8.0 with a documented reason), named volume, healthcheck, config from docker/mysql/conf.d/low-memory.cnf, optional memory limit. app: built from the Dockerfile, waits for healthy db, named volume at /data/storage, config from .env, restart: unless-stopped, optional memory limit, entrypoint runs alembic upgrade head then Uvicorn. Provide an optional docker-compose.ollama.yml override; never include Ollama by default. Provide .env.example documenting every variable.
• MySQL config: conservative values with a comment on each trade-off for innodb_buffer_pool_size, max_connections, table_open_cache, tmp_table_size, max_heap_table_size, per-connection buffers and redo log capacity. These are starting values to tune from measurements, not proven optima. Keep performance_schema on during measurement and document how to disable it afterwards.
• Backup and restore: scripts in scripts/ using mysqldump --single-transaction plus a copy of the storage volume, with a documented and tested restore.
12. Phases and exit criteria
Phase
Deliverable
Exit criteria
0. Requirements and feasibility
docs/phase0.md, ADRs
Constraints, risks, open questions recorded
1. Spikes and baseline
Throwaway scripts in spikes/
LibreOffice conversion cost measured; docxtpl renders the sample template; TipTap subset maps to docx; empty-stack idle RAM recorded or marked not measured
2. Foundation
Repo skeleton, multi-stage Docker build, Compose, config, DB connection, Alembic baseline, auth, CI, design tokens, Logo component
docker compose up works; migrations apply from empty
3. Data layer and storage
Full schema, repositories, storage service
All migrations applied; checksum upload works; EXPLAIN review of main queries
4. Job system
Queue, workers, leases, recovery, cancellation
Kill-mid-job recovery test passes; concurrency caps enforced
5. Extraction and AI
Extractors, provider interface, stub, Ollama and external providers, section drafting, validation
Sample documents produce validated drafts with the stub; all providers pass the same contract tests
6. Frontend
All screens in section 10, TipTap editor, versioning, motion components, themes
End-to-end flow from login to edited proposal against the real backend
7. Export and measurement
docxtpl export, PDF export, benchmark harness, tuning
Measurement report with real data only; backup and restore tested
8. Hardening and release
Security review, docs, operations guide
README, deployment guide, upgrade procedure, final image-size and footprint report
13. Testing
• Backend: pytest against real MySQL; unit tests for services; integration tests for every route; job-recovery tests; AI contract tests with the stub; document round-trip tests.
• Frontend: Vitest and Testing Library; a snapshot or visual test for Login; a test that reduced motion disables animations; one Playwright test covering login, upload, conversion with the stub, edit and export.
• CI: lint, type check, tests, Docker build.
14. Measurement harness (phase 7; no fabricated numbers)
Create scripts/benchmark/ that records, with date, host specification and software versions, using fixed sample documents and the stub provider: idle RAM of app and db (docker stats --no-stream, several samples); peak RAM and CPU per scenario; MySQL memory (performance_schema memory tables, cross-checked with container usage); database storage (information_schema.tables); Docker image sizes (docker images, docker history); conversion duration per step (from job_events) and total; concurrent jobs at 1, 2, 3 and 4 (duration, peak RAM, failures). Also record production bundle size and a Lighthouse run for Login and Projects, and the shipped mascot file sizes. Write results to docs/measurements/<date>.md, report ranges over repeated runs, report AI latency separately, and write "not measured" where applicable.
15. Definition of done
• docker compose up --build starts two containers and the app is usable with no setup beyond .env.
• The full flow works with the stub provider: login, upload, extraction, draft, edit, version, export to DOCX (and PDF when enabled).
• A job interrupted by a container restart is recovered.
• Login shows the full mascot on a transparent background; the sidebar shows the circular mark; both themes pass contrast checks.
• Tests, lint and type checks pass in CI.
• docs/ has phase 0, ADRs, an operations guide and the measurement report (real data or explicit "not measured").
• No constraint in section 2 is violated.
Begin with Phase 0 now, then proceed through the phases in order.