import json
from decimal import Decimal

import httpx
import pytest

from app.modules.ai.evidence import evidence_context
from app.modules.ai.grounding import grounded_field, review_draft
from app.modules.ai.service import Draft, HTTPProvider, section_schema
from app.modules.ai.tables import UNKNOWN, review_table_rows

HEADERS = ["Item", "Unit", "Quantity", "Unit price", "SLSU share", "Counterpart share", "Total"]


def test_reviewed_corrections_survive_long_sources_without_old_values():
    structure = {
        "title": "Garden water conservation",
        "objectives": "Teach gardeners to monitor water use.",
        "findings": "Mulching retained soil moisture.",
        "recommendations": "Demonstrations for community gardeners.",
        "blocks": [
            {"type": "heading", "text": "Objectives"},
            {"type": "paragraph", "text": "OLD INCORRECT OBJECTIVE " * 600},
            {"type": "heading", "text": "Project information"},
            {"type": "paragraph", "text": "Project duration: For confirmation"},
        ],
    }
    context = evidence_context(structure, "specific_objectives", 1200)
    assert len(context) <= 1200
    assert "Teach gardeners to monitor water use." in context
    assert "OLD INCORRECT" not in context
    assert "Project duration: For confirmation" in context


@pytest.mark.parametrize(
    "claim,section",
    [
        ("The project will start on April 1, 2023.", "timetable"),
        ("The project budget is $5,000.", "rationale"),
        ("The proposed training will reach 120 participants.", "specific_objectives"),
    ],
)
def test_research_values_cannot_become_project_facts(claim, section):
    source = (
        "The study surveyed 120 participants in 2023. No project schedule or budget was provided."
    )
    with pytest.raises(ValueError):
        review_draft([claim], [], source, section)


def test_missing_values_and_observable_objectives_are_valid():
    review_draft(["For confirmation"], [], "Study duration: 12 weeks", "project_duration")
    review_draft(
        ["1. Demonstrate safe mulching practices."],
        [],
        "Recommend mulching demonstrations.",
        "specific_objectives",
    )
    review_draft(
        ["Community gardeners"],
        [],
        "Recommend practical demonstrations for community gardeners.",
        "target_beneficiaries",
    )
    assert grounded_field("project_duration", "Study duration: 12 weeks") is None
    assert grounded_field("project_duration", "Project duration: 6 months") == "6 months"


def test_numeric_units_cannot_be_swapped_or_written_as_words_to_bypass_checks():
    source = "Project schedule: training for 40 participants lasting 2 hours."
    for text in ["Training will last 40 hours.", "Training will last six months."]:
        with pytest.raises(ValueError):
            review_draft([text], [], source, "activity_design")
    review_draft(["Training will last 2 hours."], [], source, "activity_design")


def test_explicit_project_dates_and_currency_are_retained():
    source = "Project schedule: April 1, 2027\nProject budget: PHP 50,000"
    review_draft(
        ["Implementation will start on April 1, 2027."], [], source, "implementation_strategies"
    )
    review_draft(["The project budget is ₱50,000.00."], [], source, "rationale")
    with pytest.raises(ValueError, match="currency"):
        review_draft(["The project budget is $50,000."], [], source, "rationale")


def test_budget_arithmetic_and_unknown_shares():
    rows = review_table_rows(
        "budget_requirements",
        [
            ["Kits", "kit", "3", "0.10", UNKNOWN, UNKNOWN, "999"],
            ["Handouts", "copy", "2", "1.00", UNKNOWN, UNKNOWN, UNKNOWN],
        ],
        HEADERS,
        "Kits | kit | 3 | 0.10 | For confirmation | For confirmation | 0.30\nHandouts | copy | 2 | 1.00 | For confirmation | For confirmation | 2.00",
    )
    assert rows[0][6] == "0.30"
    assert rows[-1] == ["TOTAL", "", "", "", UNKNOWN, UNKNOWN, "2.30"]
    assert Decimal(rows[-1][6]) == sum(Decimal(r[6]) for r in rows[:-1])


@pytest.mark.parametrize(
    "row,source",
    [
        (["Unit price", "Item", "Quantity", "Unit", UNKNOWN, UNKNOWN, UNKNOWN], ""),
        (
            ["Kits", "kit", "3", "5000", UNKNOWN, UNKNOWN, UNKNOWN],
            "Research included 5000 respondents.",
        ),
        (["Kits", "3", "kit", "20", UNKNOWN, UNKNOWN, UNKNOWN], ""),
        (["Kits", "kit", "2", "10", "15", "10", "25"], "Kits | kit | 2 | 10 | 15 | 10 | 25"),
    ],
)
def test_invalid_budget_rows_require_regeneration(row, source):
    with pytest.raises(ValueError):
        review_table_rows("budget_requirements", [row], HEADERS, source)


def test_unknown_budget_is_never_zero_and_custom_tables_are_preserved():
    rows = review_table_rows("budget_requirements", [[UNKNOWN] * 7], HEADERS, "")
    assert rows[-1][-3:] == [UNKNOWN] * 3
    custom = [["anything"]]
    assert review_table_rows("custom", custom, ["Column"], "") is custom


def test_timetable_rejects_invented_dates_and_phase_marks():
    headers = ["Activity"] + ["Dates"] * 13
    for value in ["2023-04-01", "X"]:
        with pytest.raises(ValueError):
            review_table_rows("timetable", [["Training", value] + [UNKNOWN] * 12], headers, "")
    rows = review_table_rows("timetable", [["Training"] + [UNKNOWN] * 13], headers, "")
    assert rows[0][1:] == [UNKNOWN] * 13


def test_section_contract_allows_distinct_objectives_and_useful_rows():
    section_schema(None, "specific_objectives").model_validate(
        {"paragraphs": [f"Objective {i}" for i in range(5)], "table_rows": []}
    )
    section_schema(4, "activity_design").model_validate(
        {
            "paragraphs": ["Proposed activities"],
            "table_rows": [[str(i), UNKNOWN, "Observed skill", UNKNOWN] for i in range(5)],
        }
    )


def test_provider_rejects_truncated_json_even_if_parseable(monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, "ollama_base_url", "http://localhost:11434")
    adapter = HTTPProvider(
        "ollama",
        httpx.MockTransport(
            lambda request: httpx.Response(
                200,
                json={
                    "message": {"content": json.dumps({"paragraphs": ["A sentence cut"]})},
                    "done_reason": "length",
                },
            )
        ),
    )
    with pytest.raises(ValueError, match="output limit"):
        adapter.generate_structured(system="Test", prompt="Test", schema=Draft, timeout_s=1)


def test_budget_currencies_are_not_changed_or_added_together():
    with pytest.raises(ValueError, match="currency"):
        review_table_rows(
            "budget_requirements",
            [["Kits", "kit", "2", "$10", UNKNOWN, UNKNOWN, UNKNOWN]],
            HEADERS,
            "Kits | kit | 2 | PHP 10 | For confirmation | For confirmation | PHP 20",
        )
    with pytest.raises(ValueError, match="different currencies"):
        review_table_rows(
            "budget_requirements",
            [
                ["Kits", "kit", "2", "10", UNKNOWN, UNKNOWN, UNKNOWN],
                ["Handouts", "copy", "2", "10", UNKNOWN, UNKNOWN, UNKNOWN],
            ],
            HEADERS,
            "Kits | kit | 2 | PHP 10 | For confirmation | For confirmation | PHP 20\nHandouts | copy | 2 | USD 10 | For confirmation | For confirmation | USD 20",
        )


@pytest.mark.mysql
def test_quality_guard_retries_before_persisting(mysql, monkeypatch):
    from sqlalchemy import select
    from test_conversion import run_job, setup_conversion

    from app.core.config import settings
    from app.core.db import SessionLocal
    from app.models import AIRun
    from app.modules.ai import pipeline

    calls = []

    class Respond:
        def generate_structured(self, *, prompt, schema, **kwargs):
            calls.append(prompt)
            if len(calls) == 1:
                return schema.model_validate(
                    {"paragraphs": ["The project budget is $5,000."], "table_rows": []}
                )
            if "value" in schema.model_fields:
                return schema.model_validate({"value": "For confirmation"})
            return schema.model_validate(
                {
                    "paragraphs": [
                        "Proposed practical demonstrations will help gardeners assess local water use."
                    ],
                    "table_rows": [],
                }
            )

    monkeypatch.setattr(settings, "ollama_base_url", "http://127.0.0.1:11434")
    monkeypatch.setattr(pipeline, "provider", lambda kind, *, model=None: Respond())
    _, job = setup_conversion(mysql, "ollama")
    completed = run_job(mysql, job)
    proposal = mysql.get(f"/api/v1/proposals/{completed['result']['proposal_uuid']}").json()
    assert "$5,000" not in json.dumps(proposal)
    assert len(calls) == 7  # Six sections; one factual correction, not one draft per source chunk.
    assert "Unsupported project amount" in calls[1]
    assert all("Corrected objective for local use" in prompt for prompt in calls)
    with SessionLocal() as db:
        states = db.scalars(select(AIRun.validation_status)).all()
        assert states.count("invalid") == 1
        assert states.count("valid") == 6
