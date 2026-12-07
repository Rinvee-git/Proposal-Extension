"""Run once on each host; emits observed elapsed time, never an estimated resource cost."""

import json
import platform
import shutil
import subprocess
import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path

from docx import Document
from docxtpl import DocxTemplate

root = Path(__file__).resolve().parents[1]
fixture = root / "backend/tests/fixtures/sample_template.docx"
with tempfile.TemporaryDirectory() as directory:
    output = Path(directory)
    template = DocxTemplate(str(fixture))
    started = time.perf_counter()
    context = {"title": "Spike"}
    for key in [
        "rationale",
        "objectives",
        "target_beneficiaries",
        "activities",
        "budget",
        "evaluation",
    ]:
        section = template.new_subdoc()
        section.add_paragraph("Sample")
        context[key] = section
    template.render(context)
    template.save(str(output / "render.docx"))
    elapsed = time.perf_counter() - started
    assert (
        sum(paragraph.text == "Sample" for paragraph in Document(str(output / "render.docx")).paragraphs)
        == 6
    )
    results: dict[str, object] = {
        "date": datetime.now(UTC).isoformat(),
        "host": platform.platform(),
        "python": platform.python_version(),
        "docxtpl_render_seconds": elapsed,
        "idle_app_ram": "not measured: Docker daemon unavailable",
        "idle_mysql_ram": "not measured: Docker daemon unavailable",
    }
    soffice = shutil.which("soffice")
    if soffice:
        started = time.perf_counter()
        subprocess.run(
            [
                soffice,
                f"-env:UserInstallation={output.as_uri()}/profile",
                "--headless",
                "--convert-to",
                "pdf",
                "--outdir",
                str(output),
                str(output / "render.docx"),
            ],
            check=True,
            timeout=90,
            capture_output=True,
        )
        results["pdf_seconds"] = time.perf_counter() - started
        results["pdf_exists"] = (output / "render.pdf").is_file()
    else:
        results["pdf_seconds"] = "not measured: LibreOffice absent"
    print(json.dumps(results, indent=2))
