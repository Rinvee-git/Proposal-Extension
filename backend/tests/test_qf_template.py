import json
from pathlib import Path
from zipfile import ZipFile

import pytest
from docx import Document

from app.core.schemas import PlaceholderSchema
from app.modules.export.service import render_docx
from app.modules.proposals.content import content_from_paragraphs
from app.modules.templates.router import validate_placeholders, validate_schema
from app.modules.templates.service import table_defaults

TEMPLATE = Path(__file__).parents[1] / "templates/qf-ex02"


def table_content(columns, rows=3):
    return {
        "type": "table",
        "content": [
            {
                "type": "tableRow",
                "content": [
                    {
                        "type": "tableHeader" if row == 0 else "tableCell",
                        "content": content_from_paragraphs([f"Cell {row},{col}"])["content"],
                    }
                    for col in range(columns)
                ],
            }
            for row in range(rows)
        ],
    }


def test_official_form_preserves_package_and_fills_grids(tmp_path):
    schema = PlaceholderSchema.model_validate_json((TEMPLATE / "schema.json").read_text())
    validate_schema(schema)
    validate_placeholders(TEMPLATE / "template.docx", schema)
    with (
        ZipFile(TEMPLATE / "reference.docx") as source,
        ZipFile(TEMPLATE / "template.docx") as adapted,
    ):
        assert source.namelist() == adapted.namelist()
        for name in source.namelist():
            if name != "word/document.xml":
                assert source.read(name) == adapted.read(name), name
    sections = {
        section.key: content_from_paragraphs(["Reviewed & <safe>"]) for section in schema.sections
    }
    grids = [
        ("activity_design", 4),
        ("timetable", 14),
        ("management", 6),
        ("risks_benefits", 5),
        ("sustainability", 4),
        ("budget_requirements", 7),
    ]
    for key, columns in grids:
        sections[key]["content"].append(table_content(columns))
    snapshot = json.dumps(sections)
    output = tmp_path / "official.docx"
    render_docx(TEMPLATE / "template.docx", "A <safe> title & review", sections, output)
    assert json.dumps(sections) == snapshot
    document = Document(output)
    assert len(document.tables) == 6  # No nested or duplicate grids.
    assert "Title: A <safe> title & review" in [p.text for p in document.paragraphs]
    assert "Proponent(s): Reviewed & <safe>" in [p.text for p in document.paragraphs]
    for table in document.tables:
        assert any("Cell 1,0" in cell.text for row in table.rows for cell in row.cells)
        assert not any("Cell 0,0" in cell.text for row in table.rows for cell in row.cells)
        assert not table._tbl.xpath("./w:tblPr/w:tblpPr")
        assert table.rows[0]._tr.xpath("./w:trPr/w:tblHeader")
        data_row = next(row for row in table.rows if "Cell 1,0" in row.cells[0].text)
        assert data_row._tr.xpath("./w:trPr/w:cantSplit")
        assert all(cell.paragraphs[0].paragraph_format.right_indent == 0 for cell in data_row.cells)
    text = "\n".join(p.text for p in document.paragraphs)
    assert "University President/Campus Director" in text
    assert "{{" not in text
    sections["management"]["content"].append(table_content(3))
    sections["management"]["content"].pop(1)
    with pytest.raises(ValueError, match="6-column"):
        render_docx(TEMPLATE / "template.docx", "Title", sections, output)


def test_empty_official_draft_keeps_blank_institution_tables(tmp_path):
    schema = json.loads((TEMPLATE / "schema.json").read_text())
    output = tmp_path / "blank.docx"
    render_docx(
        TEMPLATE / "template.docx",
        "Title",
        {spec["key"]: content_from_paragraphs([""]) for spec in schema["sections"]},
        output,
    )
    assert [len(table.rows) for table in Document(output).tables] == [9, 4, 2, 2, 2, 9]


def test_editor_gets_matching_institution_grid_columns(tmp_path):
    defaults = table_defaults(TEMPLATE / "template.docx")
    assert {key: len(value["content"][0]["content"]) for key, value in defaults.items()} == {
        "activity_design": 4,
        "timetable": 14,
        "management": 6,
        "risks_benefits": 5,
        "sustainability": 4,
        "budget_requirements": 7,
    }
    schema = json.loads((TEMPLATE / "schema.json").read_text())
    sections = {spec["key"]: content_from_paragraphs([""]) for spec in schema["sections"]}
    for key, table in defaults.items():
        sections[key]["content"].append(table)
    render_docx(TEMPLATE / "template.docx", "Title", sections, tmp_path / "scaffold.docx")
    assert "Food Expenses" in "\n".join(
        cell.text
        for table in Document(tmp_path / "scaffold.docx").tables
        for row in table.rows
        for cell in row.cells
    )
