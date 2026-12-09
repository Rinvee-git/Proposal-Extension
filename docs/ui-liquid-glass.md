# Liquid glass interface

The owner requested the preference controls' liquid glass treatment across the system on 2026-12-09. This extends the shared design without adding runtime dependencies or services.

## Implementation

- `frontend/src/styles/tokens.css` owns the glass highlight, fill, rim and shadow tokens alongside the royal blue palettes.
- `frontend/src/styles/glass.css` applies translucent surfaces, stationary reflections and soft edges through semantic classes on shared UI components.
- Login, workspace navigation, cards, buttons, fields, drop zones, badges, progress, dialogs, notifications and the editor frame use the shared treatment. Status colors retain their semantic meaning.
- The proposal writing surface stays opaque. Fields, tables, writing surfaces and their containers do not receive new animations. Button feedback uses transform and opacity only; forced and device reduced motion disable transitions.
- Mobile navigation uses a more opaque surface and opens without moving its preference inputs. Unsupported backdrop filters fall back to a readable surface.
- Shared dialogs restore keyboard focus to the opening control when dismissed. Focus trapping and Escape dismissal remain provided by Radix.
- Mascot assets and document exports are unchanged.

## Verification

Environment: Windows repository checkout, production Vite build, installed Chrome driven through the existing Playwright dependency. Browser fixtures run against deterministic in-memory API responses and never write to the main database.

Commands run successfully:

- `npm --prefix frontend run lint`
- `npm --prefix frontend run typecheck` (also performed by `npm --prefix frontend run build`)
- `npm --prefix frontend run test`: 18 tests passed.
- `npm --prefix frontend run format:check`
- `npm --prefix frontend run build`
- `node scripts/ui-theme-verify.mjs`: light/dark contrast, stable fields and editor ancestors, keyboard preferences, persistence, mobile login and reduced motion.
- `node scripts/ui-glass-verify.mjs`: workspace screenshots in both themes, dialog contrast/focus trapping/focus restoration/Escape, typing/autosave, keyboard formatting, opaque writing surface, every workspace route at 390px width, mobile navigation and reduced motion.

Generated screenshots and browser summaries are ignored under `.local/ui-theme/verification/` and `.local/ui-glass/`. Screenshots of the editor, confirmation dialog, projects and mobile upload screen were inspected visually.

Performance benchmarks: not measured for this styling change; no performance improvement is claimed. Browser coverage for the new system-wide treatment is Chrome; other browser engines were not measured in this change.

Deployment uses the existing `proposal-extension` Compose project and its main app at port 8107. Only the app image/container is updated; MySQL, Ollama and their volumes are retained.

## Refined glass finish

The owner requested a less dated finish on 2026-12-09 after reviewing Templates. Broad white gradient reflections, bright beveled edges and metallic-looking switch knobs were removed. Shared surfaces now use even translucency, restrained one-pixel edges, diffuse shadows and subtle blue tint. The desktop sidebar floats within the existing navigation column; mobile navigation retains its established layout. Primary actions keep the royal blue palette, and opaque writing surfaces and semantic status colors are preserved.

The same frontend checks and both production-build Chrome verification scripts listed above were rerun for this refinement. No runtime dependency, database, AI configuration or deployment topology changes were introduced.

## Sidebar switch transition

The owner requested a sliding glass selection for workspace navigation. `SidebarNavigation.tsx` keeps one decorative indicator mounted while routes change; `sidebar.css` moves it with a CSS transform and gently stretches the lens while pressed. Link labels, icons, page content and writing surfaces stay stationary. Existing sidebar styling and the cleaner button treatment are preserved.

The selected row follows nested routes, with proposals under Projects and audit logs under Settings. Administrator-only links remain filtered; the indicator index is computed from the visible links. Links retain keyboard behavior and `aria-current`; the decoration is hidden from assistive technology and never intercepts clicks. Both device and in-app reduced motion remove transitions while preserving selection position.

Validation on Windows with the production Vite build and installed Chrome: frontend lint, type checks, formatting, build and all 18 unit tests passed. `node scripts/ui-sidebar-verify.mjs` verified a controlled intermediate frame of the actual CSS transition, persistent indicator identity, rapid navigation, history, keyboard navigation, nested routes, stable writing-area ancestors, reduced motion, author menus and mobile alignment. `node scripts/ui-theme-verify.mjs` passed light/dark contrast and preference regressions. Browser output and screenshots are ignored under `.local/sidebar-glass/`. No performance benchmark is claimed.

## Display control placement

The owner clarified that Theme and Reduce motion controls should remain on Login and under Settings > Display preferences. Only their sidebar placement is removed. Preference providers, stored per-user and guest values, automatic OS preferences and existing Settings permissions are preserved. Browser audits verify both control locations, their reload persistence and their absence from the rest of the workspace.

## Light Login refinement

The owner requested more visual depth in light mode. Login-only light selectors use a blue daylight background, a more distinct white glass card with a short blue/sky accent, clearer floating glass tiles/chips and a richer perspective grid. Existing semantic royal-blue colors, layout, shared cursor spring and reduced-motion behavior are retained. Dark mode and workspace surfaces are unaffected.
