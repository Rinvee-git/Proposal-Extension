# User management validation — 2026-12-09

Validated on the Windows development host in this repository:

- `.venv/Scripts/python.exe -m ruff check backend scripts spikes`: passed.
- `.venv/Scripts/python.exe -m mypy --config-file backend/pyproject.toml backend/app`: passed.
- `npm.cmd run lint`, `npm.cmd run typecheck`, `npm.cmd run format:check` in frontend: passed.
- `npm.cmd test -- --maxWorkers=1 --no-file-parallelism` in frontend: 20 passed. The initial default-worker attempt ran out of host memory; the bounded rerun passed.
- `npm.cmd run build` in frontend: passed.
- `node scripts/ui-users-verify.mjs`: passed against deterministic fixture accounts and the production build in Chrome. Covers both themes, owner controls, create-account default role, disabling access, search, mobile navigation, contrast/labels, and regular-user route protection. Never uses the main database.
- OpenAPI regeneration: passed; backend/openapi.json and frontend/src/api.generated.d.ts hashes remained identical on regeneration.

Backend integration tests were staged in the existing app container with a guarded disposable MySQL test schema. The initial run was interrupted by Docker/WSL becoming unresponsive. After the host recovered, the complete suite was rerun sequentially using the updated source: **54 passed, 2 skipped** in 125.43 seconds. The optional MySQL-client backup test and LibreOffice test were skipped because those tools are absent in the lean app container. The disposable test schema was removed after the successful run.

Deployment completed on the existing `proposal-extension` Compose project at localhost:8107. A database/storage backup was taken and its manifest verified before replacing only the existing app container. App, MySQL, and the existing optional Ollama container are healthy. No additional containers, runtime dependencies, schema migrations, or production test accounts were introduced.

Chrome verification against the main app used a temporary server-issued owner session held in memory: Users navigation, the Create account control, protected owner listing, authenticated API listing, and unauthenticated rejection all passed. The browser context was discarded afterward. No account mutations were performed during this live verification. Record counts before and after deployment were identical: 1 user, 5 projects, 12 documents, 5 proposals, 84 proposal sections; migration revision remained 007_google_auth.

No performance benchmarks were measured because this change concerns account behavior rather than performance.
