# Theme crossfade validation — 2026-12-09

Implemented ADR 009 using native root snapshots and a CSS opacity crossfade configured to 420ms. Initial theme application remains synchronous. Both motion preferences, unsupported browsers, and hidden documents bypass the effect. No dependencies or backend/database changes were introduced.

Validation on the Windows development host:

- Frontend lint, typecheck, formatting, and production build passed.
- `npm.cmd test -- --maxWorkers=1 --no-file-parallelism`: 23 tests passed. New cases cover initial application, stale callbacks during rapid changes, unmount/account isolation, and both reduced-motion preferences. Existing persistence, OS theme selection, and unavailable-storage tests remain passing.
- `node scripts/ui-theme-transition-verify.mjs`: passed in Chrome against production assets with fixture APIs. Both directions were checked on Login and Settings. A controlled intermediate animation frame confirmed opacity between 0 and 1 and the configured 420ms duration. Field bounding boxes stayed identical, typed input persisted, the snapshot overlay did not intercept pointer events, rapid changes settled on the final selection, and OS/in-app reduced motion bypassed the animation. Initial render and unsupported-browser fallback also passed with no browser errors.
- Deployed to the existing localhost:8107 app container. Live Chrome checks confirmed native crossfades in both directions on Login and authenticated Settings, and existing admin navigation and controls remained available. No production account/configuration mutations were used for verification. All existing containers are healthy.

Performance benchmarks were not measured; this run verified transition behavior, lifecycle safety, and reduced-motion handling. The implementation uses browser snapshots rather than animating form/editor ancestors or adding animation libraries.
