# Mighty Kingfisher source artwork

The Mighty Kingfisher mascot belongs to Southern Luzon State University (SLSU). It is supplied by the owner and used with the owner's authorization for this application. No broader rights or redistribution license is asserted.

`mighty-kingfisher-student-blue.png` is the unmodified master copied from the owner's supplied file. `frontend/public/brand/mascot.png` and `mascot-mark.png` are the exact supplied display assets. Do not redraw, recolor, trace, restyle or regenerate them. Resize and lossless compression only. Render mascot artwork only through `frontend/src/components/brand/Logo.tsx`.

Regenerate icon sizes with `.venv/Scripts/python.exe scripts/prepare_brand.py` (or `python scripts/prepare_brand.py` with the backend dependencies installed). This uses already-required PyMuPDF offline, not a new runtime dependency. Measured file sizes and source hashes are written to `docs/measurements/brand-assets.json`. Vite copies committed icons; no production image processor is needed.

Build-time optimization uses Node built-ins in frontend/scripts/optimize-brand.mjs to recompress PNG image data after Vite builds. It leaves source files unchanged and retains decoded pixels, alpha and metadata; verification compared every shipped image to its source. The runtime asset-sizes.json and docs/measurements/2026-12-09-shipped-brand.json record observed shipped sizes.

The owner requested a transparent small mark and matching browser icons on 2026-12-09. `mascot-mark-transparent-source.png` is the background-removal derivative, produced with the built-in image editing tool, separate from all supplied originals. `scripts/prepare_brand.py` resizes it into `mascot-mark-transparent.png` and `icon-transparent-{size}.png`. Logo.tsx remains the sole mascot-rendering component. The full Login mascot is unchanged.

Editing prompt: Background removal only on the supplied circular mascot mark; remove the pale lavender circle and its white perimeter halo; retain the mascot appearance, colors, framing and composition; preserve white feathers and the lower shirt silhouette; transparent alpha with clean antialiased edges; no glow, shadow or added border.
