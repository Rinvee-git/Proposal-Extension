# Mighty Kingfisher source artwork

The Mighty Kingfisher mascot belongs to Southern Luzon State University (SLSU). It is supplied by the owner and used with the owner's authorization for this application. No broader rights or redistribution license is asserted.

`mighty-kingfisher-student-blue.png` is the unmodified master copied from the owner's supplied file. `frontend/public/brand/mascot.png` and `mascot-mark.png` are the exact supplied display assets. Do not redraw, recolor, trace, restyle or regenerate them. Resize and lossless compression only. Render mascot artwork only through `frontend/src/components/brand/Logo.tsx`.

Regenerate icon sizes with `.venv/Scripts/python.exe scripts/prepare_brand.py` (or `python scripts/prepare_brand.py` with the backend dependencies installed). This uses already-required PyMuPDF offline, not a new runtime dependency. Measured file sizes and source hashes are written to `docs/measurements/brand-assets.json`. Vite copies committed icons; no production image processor is needed.
