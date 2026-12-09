# Phase 0: requirements and feasibility

Date: 2026-12-09 (Asia/Shanghai). Authoritative input: the owner-supplied [master prompt](specs/master-prompt.md), read in full before these updates. This is an existing implementation, with earlier phase commits; preserve it and revalidate each gate in order rather than rebuild it blindly. Earlier observations in validation.md are historical, not results of this run.

## Requirements and constraints

An independent SLSU Research-to-Extension Proposal Conversion System: authenticated DOCX/PDF upload, editable extraction preview, section-by-section AI or manual drafting, human review, restricted rich-text editing and versions, queued DOCX and optional PDF export. Template placeholder schemas drive proposal sections. AI output is a draft and must be reviewed before export.

Python 3.12+, FastAPI, Pydantic v2/settings, SQLAlchemy 2, Alembic, MySQL/InnoDB/utf8mb4 and PyMySQL with cryptography. Real MySQL tests only; never SQLite. React, TypeScript, Vite, Tailwind/shadcn-style primitives, TipTap, TanStack Query, React Router. Static production frontend served by FastAPI. Exactly two default containers, app and db (MySQL 8.4); files on a persistent filesystem volume and metadata/checksums in MySQL. No Redis, broker, AI microservice, Three.js or animation library. Every added runtime dependency needs an ADR.

MySQL jobs use SKIP LOCKED claims, leases, heartbeats, bounded worker threads, checkpoint events, recovery, retries and cancellation. LibreOffice uses a single-conversion semaphore, timeout and isolated profile. AI providers: disabled, deterministic test stub, optional Ollama and explicitly approved external HTTP API; validate structured output, limit chunks, version prompts and record safe per-call telemetry. Never log source text or secrets. Argon2 authentication, revocation, authorization, login throttling and bounded signature-checked uploads apply throughout. Lists paginate; API uses UUIDs, consistent errors and generated frontend types.

UI: royal blue light/dark tokens, responsive shell and forms, accessible controls, reduced-motion preference, CSS-only transform/opacity motion with offscreen and hidden-tab pausing. Login uses the supplied full mascot; sidebar uses the circular mark. All mascot rendering goes through Logo.tsx. Preserve artwork and aspect ratio; resize/compress only. Generate app icons from the supplied mark. No full mascot inside a circle/card. See ADR 004.

## Feasibility and repository state

The repository already has backend/frontend code, Alembic migrations, fixtures, queue/recovery tests, export/backup tools, CI, and three accepted ADRs. The previous Phase 0 is preserved in Git history. The initial named AGENTS.md, ui-motion.md and ui-theme-and-brand.md are absent from the worktree and available path history. The newly supplied consolidated master prompt provides the actionable specification; its section 10 is the UI default until separate authoritative files arrive. Do not invent their contents or claim to have read them.

The original mascot, mark and unmodified master are available in D:/Downloads under their supplied names; copy them without altering source pixels. No UI reference directory exists. Ordinary shell startup fails with a sandbox helper setup error; approved commands outside that failing sandbox work. Runtime tools and service availability will be measured in Phase 1. No current benchmark or passing integration claim is made here.

## Risks and defaults

Retain the existing institution QF-EX02 template and generated sample fixture; the owner can upload alternatives. Disable external AI by default. No Google sign-in is advertised unless a complete server flow exists. Keep existing manual drafting and deterministic stub behavior. Preserve current owner/admin/reviewer policy pending institutional confirmation. Retention remains manual. Review PyMuPDF licensing before distribution. Existing local configuration and document contents must never enter commits or logs.

Missing specification files, human-review enforcement, supplied-brand integration, icon generation, deployment recovery and current measured release gates require verification. Open decisions and defaults are tracked in [open-questions.md](open-questions.md). Document infrastructure failures explicitly; do not substitute estimates or SQLite.

## Sequential phase gates

0. Record requirements, feasibility, risks, open questions and ADRs, then run available lint/type/test checks and commit documentation before production changes.
1. Run document rendering/subset spikes and LibreOffice timing; record current host/tool versions and idle RAM or a precise not-measured reason.
2. Verify foundation, production build, two-service Compose, fresh migrations, authentication, design tokens and Logo. Add missing brand assets and reproducible icon generation without a runtime dependency.
3. Verify schema/storage, checksum validation and main query EXPLAIN results against real MySQL.
4. Run claim/concurrency, cancellation and killed-worker recovery tests.
5. Run extraction, provider contracts, validated stub drafting and privacy tests.
6. Complete screens, review/edit/versioning, mascot login and CSS motion; test accessibility/reduced motion and the real-backend browser flow.
7. Verify DOCX/PDF exports, backup/restore and benchmark harness; record real observations and explicit missing measurements.
8. Review security/operations/upgrade documentation, image footprint and release gates. Each phase ends with recorded lint/type/test outcomes and its own commit. Never mark an unavailable gate passed.
