# Release verification: 2026-12-09

This is the current revalidation of the existing implementation against the owner-supplied master prompt in specs/master-prompt.md. Earlier dated observations remain historical. Phase 0 decisions precede the new production changes; the phase ledger and Git commits record the work in order.

## Observed checks

| Check | Result |
|---|---|
| Backend pytest against real MySQL 8.4.13 | 30 passed, including worker-process recovery, AI contracts, storage/security, versions, reviewed/legacy export guards and actual dump/restore |
| Backend Ruff / mypy | passed |
| Frontend ESLint / TypeScript / Prettier / Vitest | passed; 18 tests |
| Production Vite build and build-time lossless PNG processing | passed; supplied/master hashes preserved and shipped decoded pixels/alpha matched |
| Playwright against real FastAPI/MySQL | login, upload, extraction correction, stub draft, edit/version, review acknowledgement and DOCX download passed |
| Production-container Chrome | login, full mascot, sidebar mark, Projects, dark-theme persistence and mobile navigation passed |
| Both-theme contrast and motion behavior | checked screens passed; reduced motion stops all animations; offscreen/hidden-tab loops pause; fields/tables/editor have no animated ancestors |
| Default Compose services | exactly app and db; MySQL 8.4 |
| Fresh Docker startup / migrations | passed in isolated project/volumes |
| Lean and PDF-enabled images | built; non-root app UID 10001 and no production Node verified |
| Actual app-container SIGKILL recovery | passed on attempt 2 with extraction checkpoint reused; test lease 8 seconds, product default 60 |
| Container DOCX and real LibreOffice PDF export/download | passed |
| Compose backup / verify / restore | saved project count returned, post-backup probe removed, all 3 stored-document hashes matched |
| MySQL low-memory configuration | actual runtime values verified after correcting Windows bind-mount permission handling |
| Repeated container benchmark | one-worker and four-worker configs, each 3 repeats of batches of 1-4 submitted jobs; zero failed jobs |
| npm audit / pip check | zero reported npm vulnerabilities / no broken Python requirements |
| Remote GitHub Actions | not run in this session; workflow configured, local equivalent checks recorded |

Commands and phase results are in validation.md. The backend suite emits a non-failing Starlette/httpx deprecation warning; no extra runtime dependency was added to silence it. No independent penetration test or OS/container vulnerability audit is claimed.

## Measurements and reproduction

- [Default one-worker container results](measurements/2026-12-09.md) and matching JSON; [four-worker results](measurements/2026-12-09-workers4.md).
- [UI, Lighthouse and shipped brand bytes](measurements/2026-12-09-ui.md); raw Lighthouse and contrast/motion results use the same date prefix.
- Image .Size CLI readings and raw layer histories: measurements/2026-12-09-images.json. Lean/PDF/MySQL variant readings: measurements/2026-12-09-image-variants.json. These preserve the actual command outputs rather than estimating shared disk use.
- Host environment, active MySQL variables, lean/PDF restart checks, production browser checks and Compose restore each have separate dated JSON evidence.
- Operations, upgrade/rollback and backup instructions are in operations.md; reviewed-export API changes are in templates.md and ADR 005. ADR 006 documents the verified MySQL config-permission fix.

Capacity samples use fixed small documents and the deterministic stub. Idle samples are from a warm fixture-bearing stack; MySQL instrumentation covers the isolated server, including its test schemas. Peak values are fixed-interval sampled peaks and may miss shorter spikes. Single desktop Lighthouse runs use a synthetic same-origin API and do not measure backend capacity. No production optimum or real AI latency/quality is inferred. Capacity runs preceded final static UI motion hardening; backend/worker behavior was unchanged by that UI change.

## Deployment decisions

Fresh installations use .env.example and `docker compose -f docker-compose.yml up --build -d --wait`. Existing local COMPOSE_FILE settings may explicitly opt into the optional Ollama override; the supplied base file remains two services. External AI stays off without credentials and administrator consent. All exports require explicit acknowledgement of the current section versions; unreviewed legacy jobs must be replaced by new reviewed exports.

Institutional ingress/cookies, live AI approval/quality, retention/reviewer policy and PyMuPDF licensing remain owner/operator decisions. No live AI endpoint was called in this revalidation. The separately named AGENTS.md and UI specification files were not supplied; open-questions.md records using the complete consolidated master prompt as the authoritative default.

## Final observed footprint

These are direct Docker CLI readings from the recorded images. The commands expose different size readings; no shared-on-disk usage is inferred.

| Image | image inspect .Size bytes | image ls size string |
|---|---|---|
| proposal-measure:runtime | 119612934 | 477MB |
| proposal-revalidation:pdf | 270778905 | 1.02GB |
| mysql:8.4 | 238268746 | 1.1GB |

| Workers | Container | Idle MiB range | Scenario sampled peak MiB | Scenario sampled peak CPU % |
|---|---|---|---|---|
| 1 | app | 133.900-133.900 | 165.300 | 124.860 |
| 1 | db | 438.100-438.700 | 441.600 | 50.790 |
| 4 | app | 95.950-95.960 | 157.200 | 117.210 |
| 4 | db | 439.500-440.400 | 444.000 | 75.720 |

MySQL instrumentation cross-check: 1 worker(s): end instrumented MySQL allocation 465434594 bytes; DB container samples 438.100-441.600 MiB; 4 worker(s): end instrumented MySQL allocation 466709465 bytes; DB container samples 439.500-444.000 MiB. These measure different scopes and times: Performance Schema is an end-of-run sum of instrumented allocations, while container usage is timestamped and includes other memory. They are not expected to be equal. CLI samples have limited displayed precision; sub-interval peaks may be missed.

The disposable proposal-revalidation containers were stopped after checks; their test volumes/images were retained. The owner's original .env and application data were preserved.
