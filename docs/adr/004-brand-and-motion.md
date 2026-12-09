# ADR 004: supplied mascot and CSS-only brand presentation

Accepted 2026-12-09. Source: owner-supplied master prompt, sections 2 and 10.

Use the exact supplied full mascot and circular mark from D:/Downloads, retaining the unmodified master in docs/brand-source. Never redraw, recolor, trace or regenerate these assets. Logo.tsx is the only component that references mascot URLs and supports full/mark variants plus size. Centralize product name and mascot alt text in brand.config.ts. Login displays the uncropped full mascot with clear space; narrow screens and sidebar display the mark. If assets become unavailable, show a neutral fallback and visible warning rather than substitute artwork.

Generate PNG favicon/app-icon sizes 16, 32, 180, 192 and 512 from the mark with a reproducible build script. Use the already-required PyMuPDF image facilities offline rather than add a runtime dependency or require a production image processor. The committed generated icons are copied by Vite. Report measured shipped bytes. The source master is never shipped as a runtime dependency. Add attribution/authorization documentation.

Use existing CSS motion and centralized royal blue tokens, respecting reduced motion, viewport visibility and hidden tabs. No animation library or WebGL dependency. Retain accessibility contrast adjustments already documented in tokens.css; verify measured contrast instead of assuming nominal colors pass.

Preserve the modular-monolith, queue and document/AI decisions in ADRs 001-003. No new runtime dependency is authorized by this decision.

Build optimization: frontend/scripts/optimize-brand.mjs uses Node built-ins to recompress PNG IDAT data losslessly after Vite builds. Pixel scanlines and metadata stay identical; supplied files and master are untouched. The runtime ships the smaller output and an asset-sizes.json byte/hash report. No added runtime dependency.

Owner-requested update (2026-12-09): small marks remove only their flat pale background at render time with a native SVG color-key filter in Logo.tsx. The source PNGs, foreground RGB pixels, full Login mascot and generated icons stay unchanged. No runtime dependency or regenerated artwork is used.

Follow-up (2026-12-09): the owner reported dark-mode artifacts and requested the browser tab icon too. Supersede the runtime color-key filter with a transparent background-removal derivative. Keep the three supplied originals untouched; use the same derivative through Logo.tsx and resize it for browser/touch/manifest icons. Versioned asset filenames avoid stale favicon caches. Background removal uses the built-in image editing tool; icon resizing uses the existing offline PyMuPDF script. No runtime dependency is added.
