"""Adapt the retained QF-EX02 form, changing only word/document.xml."""

import argparse
import hashlib
import json
from copy import deepcopy
from pathlib import Path
from zipfile import ZipFile

from lxml import etree

ROOT = Path(__file__).resolve().parents[1]
DESTINATION = ROOT / "backend/templates/qf-ex02"
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
NS = {"w": W[1:-1]}

BASIC = [
    (4, "proposal_number", "Proposal number", "Proposal No.: "),
    (9, "extension_type", "Extension type (Program, Project, Activity or Others)", "Extension: "),
    (10, "proponents", "Proponent(s)", "Proponent(s): "),
    (11, "department", "Department / Unit / Office", "Department/Unit/Office: "),
    (12, "priority_program", "Priority program", "Priority Program: "),
    (13, "implementing_agencies", "Implementing agency(ies)", "Implementing Agency(ies): "),
    (14, "collaborating_agencies", "Collaborating agencies", "Collaborating Agencies: "),
    (15, "project_sites", "Project sites", "Project Sites: "),
    (16, "project_duration", "Project duration", "Project Duration: "),
    (17, "target_beneficiaries", "Target beneficiaries", "Target Beneficiaries: "),
    (
        18,
        "proposed_budget",
        "Proposed budget and counterpart sharing",
        "Proposed Budget (counterpart sharing): ",
    ),
    (
        19,
        "agenda",
        "Extension services agenda / priorities",
        "Trust and Priorities/ Extension Services Agenda: ",
    ),
    (27, "sdg", "Sustainable Development Goals", "SDG: "),
]
NARRATIVE = [
    (
        32,
        37,
        "rationale",
        "Rationale (research evidence, gender issues, RIES alignment and proponent capability)",
    ),
    (
        40,
        42,
        "general_objective",
        "General objective (identified needs, RIES agenda and GAD principles)",
    ),
    (44, 46, "specific_objectives", "Specific SMART objectives, including GAD"),
    (49, 50, "impact_pathways", "Impact pathways: activities to outcomes and impacts"),
    (
        52,
        53,
        "implementation_strategies",
        "Implementation strategies and beneficiary selection criteria",
    ),
    (
        55,
        55,
        "activity_design",
        "Activity design: topics, hours, discrete outcomes and person in charge (4-column table)",
    ),
    (
        57,
        57,
        "timetable",
        "Activity timetable / GANTT (activities plus 13 date columns; 14 columns)",
    ),
    (59, 59, "roles_responsibilities", "Roles and responsibilities of agencies and beneficiaries"),
    (
        61,
        63,
        "management",
        "Management matrix: proponent, male, female, involvement, duties, expertise (6 columns)",
    ),
    (65, 65, "organizational_structure", "Organizational structure"),
    (
        67,
        68,
        "monitoring_evaluation",
        "Monitoring and evaluation, frequency and sex-disaggregated indicators",
    ),
    (
        70,
        74,
        "risks_benefits",
        "Risks and benefits: deliverable, risk, contingency, mitigation, benefits (5 columns)",
    ),
    (
        76,
        77,
        "sustainability",
        "Sustainability: objectives, expected outcomes, after 6 months, after a year (4-column table)",
    ),
    (79, 80, "expected_outcomes", "Expected outcomes and 6P outputs"),
    (
        82,
        82,
        "budget_requirements",
        "Budget: item, unit, quantity, unit price, SLSU, counterpart, total (7 columns; include totals)",
    ),
]
TABLES = [
    ("activity_design", 5, 7),
    ("timetable", 2, 4),
    ("management", 1, 2),
    ("risks_benefits", 1, 2),
    ("sustainability", 1, 2),
    ("budget_requirements", 2, 9),
]


def prepare(source: Path, destination: Path = DESTINATION) -> None:
    destination.mkdir(parents=True, exist_ok=True)
    original = source.read_bytes()
    (destination / "reference.docx").write_bytes(original)
    with ZipFile(source) as archive:
        root = etree.fromstring(archive.read("word/document.xml"))
        body = root.find(W + "body")
        assert body is not None
        paragraphs = body.findall(W + "p")
        assert len(paragraphs) == 114, "Unexpected revision; remap the reference before adapting"

        def replace(index: int, value: str) -> None:
            paragraph = paragraphs[index]
            runs = paragraph.findall(W + "r")
            properties = runs[0].find(W + "rPr") if runs else None
            for child in list(paragraph):
                if child.tag != W + "pPr":
                    paragraph.remove(child)
            run = etree.SubElement(paragraph, W + "r")
            if properties is not None:
                run.append(deepcopy(properties))
            text = etree.SubElement(run, W + "t")
            text.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
            text.text = value

        replace(7, "Title: {{ title }}")
        replace(8, "")
        for index, key, _, label in BASIC:
            replace(index, label + "{{ " + key + " }}")
        for first, last, key, _ in NARRATIVE:
            replace(first, "{{p " + key + " }}")
            for index in range(first + 1, last + 1):
                body.remove(paragraphs[index])
        # The form explicitly requires the proposal proper on a separate page.
        properties = paragraphs[29].find(W + "pPr")
        if properties is None:
            properties = etree.SubElement(paragraphs[29], W + "pPr")
        etree.SubElement(properties, W + "pageBreakBefore")
        # Keep the approval block together instead of stranding signers' roles
        # on the next page when the preceding budget grows.
        properties = paragraphs[83].find(W + "pPr")
        if properties is None:
            properties = etree.SubElement(paragraphs[83], W + "pPr")
        etree.SubElement(properties, W + "pageBreakBefore")
        for table, (key, start, end) in zip(body.findall(W + "tbl"), TABLES, strict=True):
            properties = table.find(W + "tblPr")
            assert properties is not None
            caption = etree.SubElement(properties, W + "tblCaption")
            caption.set(W + "val", f"proposal:{key}:{start}:{end}")
        # These example labels are guidance, not actual scheduled activities.
        for node in root.findall(".//" + W + "t"):
            if node.text in {
                "Coordination with the proponent and beneficiaries",
                "MOA signing",
                "Ex.",
            }:
                node.text = ""
        patched = etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)
        with ZipFile(destination / "template.docx", "w") as output:
            for entry in archive.infolist():
                output.writestr(
                    entry, patched if entry.filename == "word/document.xml" else archive.read(entry)
                )
    sections = [{"key": key, "label": label} for _, key, label, _ in BASIC]
    sections += [{"key": key, "label": label} for _, _, key, label in NARRATIVE]
    (destination / "schema.json").write_text(json.dumps({"sections": sections}, indent=2) + "\n")
    (destination / "provenance.json").write_text(
        json.dumps(
            {
                "source_name": source.name,
                "source_sha256": hashlib.sha256(original).hexdigest(),
                "name": "QF-EX02 Extension Proposal",
                "version": "qf-ex02-v1",
                "changed_parts": ["word/document.xml"],
            },
            indent=2,
        )
        + "\n"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    prepare(parser.parse_args().source)
