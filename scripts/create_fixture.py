"""Generate a real docxtpl template and fixed research input (no synthetic measurements)."""

from pathlib import Path

from docx import Document

KEYS = ["rationale", "objectives", "target_beneficiaries", "activities", "budget", "evaluation"]


def create(destination: Path) -> None:
    destination.mkdir(parents=True, exist_ok=True)
    template = Document()
    template.add_heading("{{ title }}", 0)
    for key in KEYS:
        template.add_heading(key.replace("_", " ").title(), 1)
        template.add_paragraph("{{p " + key + " }}")
    template.save(str(destination / "sample_template.docx"))
    source = Document()
    source.add_heading("Community garden water conservation", 0)
    for heading, content in [
        ("Objectives", "Evaluate water-saving irrigation in community gardens."),
        ("Methods", "Compare two plots over twelve weeks using water meter readings."),
        ("Findings", "The mulched plot used less water. Results require local validation."),
        ("Recommendations", "Demonstrate mulching and record water use with participants."),
    ]:
        source.add_heading(heading, 1)
        source.add_paragraph(content)
    source.save(str(destination / "research.docx"))


if __name__ == "__main__":
    create(Path(__file__).resolve().parents[1] / "backend/tests/fixtures")
