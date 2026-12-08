import json
from pathlib import Path

import pytest
from docx import Document
from pydantic import ValidationError

from app.modules.ai.formatting import draft_content, section_instructions
from app.modules.ai.service import (
    BasicFieldDraft,
    Draft,
    StubProvider,
    basic_field_content,
    section_schema,
    structured_schema,
)
from app.modules.export.service import render_docx
from app.modules.proposals.content import content_from_paragraphs
from app.modules.templates.service import table_defaults

TEMPLATE = Path(__file__).parents[1] / "templates/qf-ex02"


def test_strict_table_contract_rejects_wrong_width_and_accepts_missing_facts():
    schema = section_schema(4)
    value = {
        "paragraphs": ["Proposed activities require review."],
        "table_rows": [["Training", "For confirmation", "Proposed skills", "For confirmation"]],
    }
    assert schema.model_validate(value).model_dump()["table_rows"] == value["table_rows"]
    value["table_rows"][0].pop()
    with pytest.raises(ValidationError):
        schema.model_validate(value)
    with pytest.raises(ValidationError):
        section_schema(None).model_validate(
            {"paragraphs": ["Narrative"], "table_rows": [["Wrong"]]}
        )
    assert set(structured_schema(Draft)["required"]) == {"paragraphs", "table_rows"}


def test_generated_rows_fill_all_six_institution_grids(tmp_path):
    defaults = table_defaults(TEMPLATE / "template.docx")
    schema = json.loads((TEMPLATE / "schema.json").read_text())
    sections = {
        spec["key"]: content_from_paragraphs(["For confirmation"]) for spec in schema["sections"]
    }
    for key, grid in defaults.items():
        prompt = section_instructions(key, key, grid)
        columns = len(grid["content"][0]["content"])
        assert f"exactly {columns} cells" in prompt
        result = StubProvider().generate_structured(
            system="Test fixture",
            prompt=prompt,
            schema=section_schema(columns),
            timeout_s=10,
        )
        value = Draft.model_validate(result)
        sections[key] = draft_content(value.paragraphs, value.table_rows, grid)
    output = tmp_path / "ai-structured.docx"
    render_docx(TEMPLATE / "template.docx", "Structured AI contract test", sections, output)
    document = Document(output)
    assert len(document.tables) == 6
    for table in document.tables:
        assert any(
            "For confirmation (test)" in cell.text for row in table.rows for cell in row.cells
        )


def test_ai_cells_are_bounded_and_header_scaffold_is_not_mutated():
    grid = table_defaults(TEMPLATE / "template.docx")["management"]
    before = json.dumps(grid)
    content = draft_content(["Proposed management"], [["For confirmation"] * 6], grid)
    assert content["content"][1]["content"][0] == grid["content"][0]
    assert json.dumps(grid) == before
    with pytest.raises(ValueError, match="width"):
        draft_content(["Invalid"], [["Wrong width"]], grid)
    with pytest.raises(ValidationError):
        Draft.model_validate({"paragraphs": ["Valid"], "table_rows": [["x" * 1001]]})


def test_basic_field_contract_is_a_short_value_not_a_research_summary():
    assert BasicFieldDraft.model_validate({"value": "For confirmation"}).value == "For confirmation"
    with pytest.raises(ValidationError):
        BasicFieldDraft.model_validate({"paragraphs": ["A research summary"]})
    with pytest.raises(ValidationError):
        BasicFieldDraft.model_validate({"value": "x" * 181})
    prompt = section_instructions("proponents", "Proponent(s)", None)
    assert "Do not summarize the study" in prompt
    assert "MUST be For confirmation" in prompt
    assert "table_rows" not in prompt
    assert basic_field_content(BasicFieldDraft(value="Proponent(s)"), prompt).paragraphs == [
        "For confirmation"
    ]
    assert basic_field_content(BasicFieldDraft(value="For confirmation"), prompt).paragraphs == [
        "For confirmation"
    ]
