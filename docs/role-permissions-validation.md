# Role permissions validation — 2026-12-09

The fixed role policy is defined in ADR 008. Permissions are returned by authentication responses, consumed by navigation and page/action controls, and independently checked by backend dependencies. No database migration or runtime dependency was added.

Checks run on the Windows development host:

- Backend Ruff and mypy: passed.
- Frontend lint, TypeScript, formatting, production build: passed.
- Frontend tests with `npm.cmd test -- --maxWorkers=1 --no-file-parallelism`: 20 passed.
- Full backend suite in the existing app container against a guarded disposable MySQL schema: 58 passed, 2 skipped in 134.47 seconds. Optional MySQL-client backup and LibreOffice tests were skipped because those tools are absent in the lean app container. The test schema was removed after completion.
- `node scripts/ui-permissions-verify.mjs`: passed for User, Reviewer, and Admin in both themes. Covers visible navigation, read-only template names/schemas, hidden template actions, disabled global provider controls, hidden privacy/audit actions, editable personal display preferences, restricted routes, mobile navigation, and contrast/labels. Uses fixture accounts only and asserts no configuration mutations occur.
- `node scripts/ui-users-verify.mjs`: passed; existing account management and owner protection remain intact.
- `node scripts/ui-sidebar-verify.mjs`: passed; sidebar highlight alignment, transitions, reduced motion, and regular-user navigation remain correct.

A main database/storage backup was taken and its manifest verified before replacing only the app container in the existing proposal-extension Compose project. Live Chrome verification on localhost:8107 confirmed the owner receives effective permissions, Users remains visible, admin template upload controls remain visible, and the admin default-provider control remains enabled. No live account or configuration mutations were used for verification.

All existing containers are healthy. Before/after counts matched: 1 user, 5 projects, 12 documents, 5 proposals, and 84 proposal sections. Schema revision stayed 007_google_auth. Existing optional Ollama deployment was preserved; no extra containers were created. Performance benchmarks were not measured because this change concerns access behavior.
