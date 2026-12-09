# Section entrances and skeleton loading

Requested by the owner on 2026-12-09: animate workspace sections when opened and use Tailwind skeleton loaders throughout the system.

## Behavior

- Shared page headings, card titles and empty states enter with a short upward fade. The existing Projects statistic-card animation remains. Headings animate independently of header filters and buttons; fields, tables, editor contents and their ancestors remain stationary.
- `components/Loading.tsx` provides Tailwind pulse skeletons for statistics, tables, lists, forms, generic pages, settings and the proposal editor. Placeholder shapes are decorative and noninteractive; each loading region exposes a named status with `aria-busy`.
- Coverage includes workspace authentication, lazy editor code, project statistics/lists/details, jobs, templates, settings, audit logs, extraction, conversion options, job progress, proposal data and version history.
- Skeletons appear only for initial pending requests. Cached content remains visible during background refreshes. No minimum display delay or artificial network delay is added to production behavior. Errors replace skeletons with existing error states.
- The visibility hook is shared from `components/motion/useLoop.ts` to avoid coupling skeletons to the UI primitives. Pulses pause offscreen and in hidden tabs. OS and in-app reduced motion disable both pulses and entrance animations. The initial authentication skeleton is static while the user's preference is unknown.
- The existing glass design, sliding sidebar, mascot and deployment topology are retained. No new runtime dependencies or services were added.

## Validation

Windows repository checkout; production Vite build; installed Chrome driven by existing Playwright. API delays and failures exist only in the browser test fixture; tests never access the main database.

Commands passed:

- `npm --prefix frontend run lint`
- `npm --prefix frontend run typecheck`
- `npm --prefix frontend run format:check`
- `npm --prefix frontend run test`: 18 tests passed.
- `npm --prefix frontend run build`
- `node scripts/ui-loading-verify.mjs`: 13 held-request scenarios in each of light and dark themes, placeholder pulse, no interactive placeholders, loader removal, background refresh preservation, error replacement, mobile overflow, section entrances, offscreen/hidden-tab pause and both reduced-motion modes.
- `node scripts/ui-theme-verify.mjs`: contrast, stationary editing controls and tables, preference persistence and reduced motion.
- `node scripts/ui-sidebar-verify.mjs`: sliding selection, keyboard/history/rapid navigation, nested routes, role filtering, mobile alignment and reduced motion.

Screenshots for loading projects, settings and the mobile proposal editor were inspected. Ignored results and images are in `.local/skeletons/`. Performance benchmarks were not measured; no performance improvement is claimed.

Deployment targets only the existing `proposal-extension` app at port 8107, retaining the MySQL and optional Ollama containers and volumes.

## Login cursor depth

The owner requested pointer-responsive Login decoration. `useLoginParallax` eases bounded cursor coordinates using a single scheduled animation frame, stopping once settled. The mascot group, chips and bars respond at different depths; a soft radial light moves using transform only. The form and its ancestors stay stationary. Pointer leave/window blur return to rest, and cleanup cancels pending frames on hidden/offscreen state or reduced motion. Fine desktop pointers only; touch and narrow screens retain the static layout. OS and app Reduce motion disable the effect. No new dependency or changes to mascot artwork.

Verify with `node scripts/ui-login-pointer-verify.mjs` after building the frontend.

The right Login panel now has its own decorative sibling scene: a soft cursor-responsive glow, a fine orbit, glass document/sparkle tiles and small points of light. Only decorative children move; the form panel and card never transform. The shared visibility/motion gate pauses drift and removes cursor listeners when hidden or reduced. Tiles are hidden on mobile; no new dependency or mascot edits.

Login cohesion update: both panels inherit cursor coordinates from a single LoginScene controller. A continuous glow and grid span the page, the desktop divider is removed, and decorative layers move gently in the same direction. Only decoration transforms; the form remains stationary. Per-decoration visibility gates still pause loops, while the shared controller handles pointer cleanup and reduced motion.

Animation refinement: shared cursor motion now uses a time-based critically damped spring, with a slower return to rest and no idle frame loop. This avoids refresh-rate-dependent easing. Idle floats share an eight-second rhythm, smaller travel and closer phase offsets; glass accents gain a small cursor-linked rotation. Form stability and all reduced-motion/visibility gates remain in place.
