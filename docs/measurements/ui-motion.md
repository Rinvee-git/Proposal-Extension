# UI motion measurements — 7 December 2026

Implemented with CSS transforms/opacity, React and existing UI primitives. No runtime dependency or Storybook was added. Package manifest and lockfile are unchanged. The isolated Lighthouse installation under `.local/ui-motion-tools` is a host audit tool, excluded from the app image/build context.

## Method and scope

Built production assets with `npm.cmd run build` in `frontend`. Ran Lighthouse **12.8.2**, desktop preset, performance/accessibility categories, against `http://127.0.0.1:8118`. Chrome identified itself as HeadlessChrome 158.0.0.0. `scripts/ui-motion-audit.mjs` serves the production `dist` directory with a fixed same-origin JSON fixture: 20 projects and one editor section containing 400 paragraphs. The before run was captured before editing the frontend; the after run used the final motion build. One Lighthouse navigation per screen per phase; these are observations, not statistical estimates. The fixture server has no compression/cache policy in either phase. Backend, network deployment, server memory and real research data are outside this audit.

Raw reports and screenshots remain in `.local/ui-motion/{before,after}/`. The measured summaries are retained in [ui-motion.json](ui-motion.json). Do not regenerate “before” from the new code and treat it as the original baseline.

| Metric | Projects before | Projects after | Editor before | Editor after |
| --- | ---: | ---: | ---: | ---: |
| Lighthouse performance | 97 | 99 | 94 | 93 |
| Lighthouse accessibility | 100 | 100 | 100 | 100 |
| First contentful paint, ms | 727.8 | 744.4 | 1111.1 | 1142.7 |
| Largest contentful paint, ms | 883.7 | 878.1 | 1399.5 | 1353.7 |
| Total blocking time, ms | 0 | 0 | 0 | 0 |
| Cumulative layout shift | 0.094291 | 0 | 0.0000424 | 0.0000126 |
| Speed index, ms | 727.8 | 919.9 | 1111.1 | 1142.7 |

Regressions are retained in the table: Projects speed index rose by 192.1 ms; its FCP rose by 16.6 ms. Editor FCP/speed index rose by 31.6 ms and its rounded performance score fell one point. Entrance opacity/transform decoration and the additional preference/component code are accepted costs for the requested design. Zero measured blocking time, improved LCP in both screens, no added editor movement and the small asset increase support retaining the feature. These single runs do not establish causation or rule out run-to-run variation; the scores are not a claim of improved general performance. Existing cache/compression and unused-code audit findings remain visible in the JSON.

## Production bundle

Read every emitted `.js` and `.css` asset (including the lazy editor chunk), summed actual byte lengths, then summed `node:zlib.gzipSync` lengths for each file. Fonts and HTML are excluded and unchanged. Decimal KB is used below; exact bytes are in JSON.

| Asset | Before bytes | After bytes | Increase | Before gzip | After gzip | Gzip increase |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| JavaScript | 794626 | 799631 | 5005 | 247213 | 248798 | 1585 |
| CSS | 30539 | 37879 | 7340 | 5999 | 7649 | 1650 |

The feature adds about **1.6 KB gzip JavaScript** and **1.7 KB gzip CSS** to the complete asset set. These are measured asset sizes, not a claim about browser memory or frame rate.

## Typing profile

After the 400-paragraph editor settled, Playwright clicked the writing area and typed 192 characters with a 25 ms inter-key delay. A capture-phase input listener recorded time until the next `requestAnimationFrame`; a PerformanceObserver collected long tasks during typing and the subsequent autosave wait. This is an input-to-next-animation-frame proxy, not full presentation latency or FPS.

| Observation | Before | After |
| --- | ---: | ---: |
| Median input-to-next-rAF, ms | 1.9 | 2.0 |
| P95 input-to-next-rAF, ms | 3.0 | 3.4 |
| Maximum, ms | 10.8 | 9.0 |
| Observed long tasks during sample | 0 | 0 |
| Editor ancestors with animation/transform | 0 | 0 |

The median and p95 rose slightly; the maximum fell. The interaction completed and autosave remained functional. The editor screenshot was visually inspected; the writing area has no entrance/hover/route animation, including on its ancestors. No human-operated DevTools trace was captured: this is a reproducible keyboard-driven browser profile rather than a manual trace. Modest physical devices were not available for direct profiling.

## Behavior and browser verification

`scripts/ui-motion-verify.mjs` uses the same fixture server and production assets. Chrome 158.0.8127.108, Edge 158.0.4370.61, Playwright Firefox 159.0 and Playwright WebKit 27.2 passed hover/active-navigation checks, offscreen pausing, forced preference persistence, OS reduced motion, stable editor ancestors, typing/autosave, visible keyboard focus ring, synchronized Settings/menu toggles, static Jobs page, drag feedback, mobile menu, dark rendering and absence of uncaught browser exceptions. The running-job panel also checks shimmer/badge activity and zero running CSS animations after enabling reduced motion. Screenshots and machine-readable results are under `.local/ui-motion/verification/`.

Native Safari was not tested on this Windows host; WebKit is an engine compatibility check, not a claim of testing the Safari application. Unsupported 3D transforms receive flat planes and opacity-only entrances through `@supports`. That fallback is implemented but was not tested on an actual legacy browser.

Eleven Vitest tests passed, including the seven motion tests. They cover every new primitive, stopped/hidden/offscreen loops, per-user preference isolation, and OS preference precedence. Browser checks verify actual computed CSS behavior: enabling Reduce motion produces **zero running CSS animations**, including pseudo-elements. The setting is keyed by authenticated user UUID in this browser's localStorage; it persists across reload/logout without sharing another user's preference. It is not synchronized across devices. The system preference always wins. If storage is unavailable, the toggle still works for the current session.

## Implementation decisions

- Moving entrances are reserved for Projects chrome/stat cards. Cards containing fields, tables or editor content use stationary opacity entrances; the writing area has none. `DepthCard` also suppresses tilt whenever it contains inputs, selects, textareas, tables or contenteditable content. This deliberately prioritizes stationary controls over the requested hover lift on form-containing cards.
- Shadows are static on resting layers; a pointer-transparent pseudo-element fades in the hover shadow. Shimmer translates a gradient layer and the status ring scales/fades a border. Neither background-position nor box-shadow is animated. No persistent `will-change` is applied.
- Looping motion is limited to the visible decorative layer stack and running-job shimmer/badges. IntersectionObserver and document visibility pause it. Ambient stacks on Login/Projects/upload are decorative; job indicators run only for an active job. Loading placeholders and step icons no longer spin/pulse continuously. Jobs itself stays static after its entrance.
- Reduced motion disables animations/transitions globally, including third-party portals, and removes decorative hover/drag transforms. Touch controls retain their 44 px minimum targets. Status text and numeric progress remain available without animation.
- Dark mode follows the device color scheme and provides surface, text, glow, plane, gradient, ring and shadow variants. No theme library was introduced.

## Reproduction

From the repository root, with frontend dependencies installed:

```powershell
npm.cmd install --prefix .local/ui-motion-tools --no-save --package-lock=false lighthouse@12.8.2
cd frontend
npm.cmd run build
npm.cmd exec playwright -- install firefox webkit
cd ..
node scripts/ui-motion-audit.mjs after
node scripts/ui-motion-verify.mjs
```

Chrome and Edge must be installed for their named channel checks. Audit and verification share port 8118 and should run sequentially. `node scripts/ui-motion-audit.mjs serve` starts the fixed fixture UI for inspection. The fixture writes only in-memory fake proposal content and local reports; it never connects to MySQL or changes real projects.
