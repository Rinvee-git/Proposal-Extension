"""Resize the approved transparent derivative; preserve the supplied source artwork."""

import hashlib
import json
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parents[1]
BRAND = ROOT / "frontend/public/brand"


def main() -> None:
    source = ROOT / "docs/brand-source/mascot-mark-transparent-source.png"
    if not source.exists():
        raise SystemExit("Transparent source missing; supplied artwork will not be changed")
    mark = pymupdf.Pixmap(str(source))
    scaled = pymupdf.Pixmap(mark, 512.0, 512.0)
    scaled.save(str(BRAND / "mascot-mark-transparent.png"))
    for size in (16, 32, 180, 192, 512):
        scaled = pymupdf.Pixmap(mark, float(size), float(size))
        scaled.save(str(BRAND / f"icon-transparent-{size}.png"))
    files = [
        *sorted(BRAND.glob("*.png")),
        ROOT / "docs/brand-source/mighty-kingfisher-student-blue.png",
    ]
    records = [
        {
            "path": path.relative_to(ROOT).as_posix(),
            "bytes": path.stat().st_size,
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        }
        for path in files
    ]
    destination = ROOT / "docs/measurements/brand-assets.json"
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(
        json.dumps({"command": "python scripts/prepare_brand.py", "files": records}, indent=2)
        + "\n",
        encoding="utf-8",
    )
    print(destination.relative_to(ROOT))


if __name__ == "__main__":
    main()
