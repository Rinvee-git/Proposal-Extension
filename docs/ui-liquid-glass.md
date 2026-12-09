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

## Reference capsule controls

The owner's supplied clear capsule/blue-band reference supersedes the previous control finish. The owner clarified that the current page UI should remain as it is. This update changes only shared buttons and preference controls: a clear pill shell, a separate blue inner band, lens reflections and a sliding transparent switch lens. Destructive actions retain their semantic red band. Existing page surfaces, layout, sidebar, brand artwork and writing surfaces are unchanged.

Control lens and rim tokens live in `tokens.css`. The production-build Chrome audits and frontend lint, types, formatting, build and 18 unit tests passed. The browser control check now verifies capsule geometry rather than the previous 14px button corner radius. Performance was not measured for this styling change.
