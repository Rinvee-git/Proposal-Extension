# Release verification and footprint

Development verification on Windows, Python 3.13.1, Node 22.14.0, MySQL 8.0.45 and installed LibreOffice:

| Check | Observed result |
|---|---|
| Ruff / mypy | passed |
| Real-MySQL backend pytest | 20 passed |
| Frontend lint / TypeScript / production build | passed |
| Vitest | 4 passed |
| Playwright real backend flow | 1 passed, including DOCX download and mobile navigation |
| Actual LibreOffice conversion of supported Word content | passed |
| Killed worker / checkpoints / stale-owner fencing / interrupted AI telemetry | passed |
| MySQL dump / isolated restore / storage checksum verification | passed |
| Alembic model consistency | no new upgrade operations |
| npm audit / pip check | zero reported npm vulnerabilities / no broken Python requirements |
| Compose configuration | default exactly app and db; benchmark and optional Ollama overrides validate |

Commands and phase-specific results are in validation.md. These are local results; the configured GitHub Actions workflow has not been executed remotely. There is a non-failing Starlette TestClient deprecation warning about httpx; production HTTP calls continue to use httpx as specified.

| Final deployment footprint | Observed result |
|---|---|
| Runtime / stage image sizes | not measured: Docker engine unavailable |
| Idle app / DB container RAM | not measured: Docker engine unavailable |
| Peak container RAM / CPU | not measured: Docker engine unavailable |
| Production MySQL 8.4 footprint | not measured: local installed MySQL was 8.0.45 |

Actual local step timings, repeated 1–4-job batch ranges, DB allocation and instrumented MySQL memory are in measurements/2026-12-07.md and its raw JSON. These small-fixture observations are not production capacity estimates. Benchmark and image-stage harnesses are ready for a capable host. Exact Docker startup, container-restart recovery and Docker backup transport remain release gates; a passing process-kill test is not presented as a container-restart measurement.
