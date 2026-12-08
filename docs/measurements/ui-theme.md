# Royal blue research theme - 8 December 2026

## Implementation

All product colors are centralized in `frontend/src/styles/tokens.css`, stored as RGB channels to preserve Tailwind opacity utilities, with semantic aliases for controls and card/ring/background variables. The app uses local Inter 400/500/600/700. The shell and existing workspace layouts use the new palette. The replacement Login has a 55/45 desktop split, glass form card, CSS perspective floor, enlarged LayerStack, three research chips and three bars; below 960 px the brand panel becomes a short banner. Desktop 1440 x 1000 and mobile 390 x 844 light/dark screenshots were visually inspected. The product retains its own name and book wordmark; no reference mascot, logo or artwork was copied. `components/brand/Logo.tsx` is the replacement point for an owner-supplied logo. No runtime dependency was added; package manifests and lockfile are unchanged.

The editor writing surface remains white with a fixed readable ink color in both themes. Its toolbar uses secondary controls and active tinted buttons. Input and control target heights remain at least 44 px. Status badges use distinct success/info/warning/danger/neutral pairs. CSS animations pause offscreen or on document visibility changes; both device and in-app reduced motion disable all running animations. Theme and motion choices persist in browser storage scoped by authenticated user UUID, with a separate guest preference. They are not synchronized across devices. Blocked storage still permits session-only theme switching. The sidebar exposes theme choice to every role and Settings repeats it for administrators.

`GET /api/v1/auth/providers` returns an empty provider list for this password-only implementation. Google OAuth is not implemented or advertised, so both the divider and Google button stay hidden. The frontend's conditional rendering is tested with an advertised fixture provider; this is not a test of a working Google flow. No OAuth tokens are placed in localStorage. Login retains its existing cookie/session behavior. A password visibility button exposes its pressed state. Rate limiting now preserves a numeric Retry-After header through the exception handler, and the inline alert displays a retry hint.

## Measurement method

`scripts/ui-theme-audit.mjs before` ran against the original production build before changing the UI; `after` ran against the finished build. The server in `scripts/ui-motion-audit.mjs serve` supplies a fixed, same-origin API fixture with 20 projects at `127.0.0.1:8118`; no real user data or application database is used for these audits. Lighthouse **12.8.2**, desktop preset, Chrome 158 headless, performance and accessibility categories. The table uses the original baseline and the final-build navigation results; intermediate runs during corrections are not substituted for the original baseline. These are single observations on an 8 GB Windows host, not statistical estimates, a capacity test or evidence of causation. Cache/compression and unused-code findings remain in the raw data. Native mobile hardware was not profiled.

Raw Lighthouse reports and screenshots remain under `.local/ui-theme/{before,after,verification}/`. Exact measurements, contrast checks and incomplete automated checks are retained in [ui-theme.json](ui-theme.json).

| Metric | Login before | Login after | Projects before | Projects after |
| --- | ---: | ---: | ---: | ---: |
| Lighthouse performance | 99 | 98 | 99 | 99 |
| Lighthouse accessibility | 100 | 100 | 100 | 100 |
| First contentful paint, ms | 754.76 | 872.31 | 771.21 | 763.29 |
| Largest contentful paint, ms | 794.76 | 956.96 | 872.32 | 870.93 |
| Total blocking time, ms | 0 | 0 | 0 | 0 |
| Cumulative layout shift | 7e-05 | 0.000385 | 0 | 0 |
| Speed index, ms | 836.77 | 1050.34 | 929.12 | 840.29 |

Login performance fell from 99 to 98, with higher observed FCP, LCP and speed index. Projects kept its 99 score. Both final screens scored 100 for automated accessibility and had zero measured blocking time. The added login composition and asset increase are accepted for the requested visual design; these observations do not establish a general performance improvement or isolate the reason for a regression.

## Production assets

Every emitted JavaScript and CSS asset is counted, including the lazy editor chunk; gzip size is the sum of `gzipSync` for each emitted file. HTML and unchanged font assets are excluded. Sizes below are exact bytes.

| Asset | Before | After | Increase | Before gzip | After gzip | Gzip increase |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| JavaScript | 799643 | 803610 | 3967 | 248806 | 249860 | 1054 |
| CSS | 38291 | 44990 | 6699 | 7741 | 9342 | 1601 |

## Contrast verification

`scripts/ui-theme-verify.mjs` ran axe color-contrast checks in light and dark mode across Login, Projects, New conversion, Templates, Jobs, Settings and Proposal editor: **14 screen/theme combinations, zero reported contrast violations**. Axe cannot resolve some gradient/transparent backgrounds automatically and returned incomplete nodes; those are retained rather than described as automatic passes. Separate WCAG relative-luminance calculations cover the foreground/background token pairs, the strongest glow color, button gradient endpoints, all status pairs, white editor surface/selection/header, input outlines and focus color. The background gradients interpolate between checked colors. Disabled controls and aria-hidden decoration are exempt; hover/active control pairs are represented by their semantic tokens.

| Theme | Pair checks | Lowest normal-text ratio (required 4.5) | Lowest control/icon ratio (required 3) | Result |
| --- | ---: | ---: | ---: | --- |
| light | 32 | 4.693:1 | 3.097:1 | pass |
| dark | 32 | 4.644:1 | 3.437:1 | pass |

Contrast corrections to the reference values: input outlines use **#7B88B8** instead of #BCC6EA (3.468:1 against white and 3.097:1 against the page); helper text uses **#535D8B** instead of #5B6594 (4.734:1 against the full #D4DEFC glow). Dark primary is **#6484FF**, slightly brighter than #5B7BFF, to pass normal-size links on #141B4D cards; dark button text uses navy for contrast on its brighter gradient. Dark glow is #16204F, keeping primary links at 4.644:1 at that extreme. Step numbers use primary-dark on tinted circles; primary on tint is reserved for decorative icons (at least 3:1). All hard-coded product color values are confined to the token file.

## Regression checks

- All **18 Vitest tests** passed, including the login structure snapshot, password toggle, optional provider visibility, reduced login motion, per-user theme persistence/isolation, OS-theme precedence and unavailable-storage fallback.
- All **29 backend tests** passed against the existing isolated MySQL **8.0.45** test instance, including provider discovery and Retry-After behavior. This does not claim running that entire suite on MySQL 8.4; the deployed app's 8.4 database passed its readiness smoke check.
- The existing real-backend Playwright workflow passed on Chrome: login, template upload, source upload, extraction correction, stub conversion, versioned autosave, navigation/reopen, DOCX download and mobile navigation. Its email selector was updated to the requested Email address label. It used only the dedicated test database on loopback port 33307 and a test server on port 8108.
- The existing motion verification passed on Chrome **158.0.8127.108**, Edge **158.0.4370.61**, Firefox **159.0** and Playwright WebKit **27.2**. Checks include stable editor ancestors, typing/autosave, focus rings, menu behavior, hidden/offscreen pausing, dark rendering and zero running animations after reduced motion. WebKit is an engine check; native Safari was not tested on Windows.
- The theme browser script additionally passed guest/authenticated preference isolation, reload persistence, password reveal, absent OAuth controls, a 37-second rate-limit alert, mobile stacking/no horizontal overflow, a usable form after deleting the entire decorative panel, and no uncaught browser exceptions. CSS bar growth, chips and stack are static under OS or in-app reduced motion.
- ESLint, TypeScript/production build, Prettier, repository Ruff and app mypy checks passed. No runtime dependency or animation library was introduced.

The final frontend and backend discovery route were applied to the local app at port 8107. A final headless Chrome smoke check confirmed the served HTML matches the final build, the corrected tokens and new login render, provider discovery is empty, dark preference survives reload and no uncaught browser errors occur. Research generation, database data and template contents were not changed by this retheme. The test-only MySQL process was shut down after verification.
