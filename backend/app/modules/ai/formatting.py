"""Map structured AI rows into the institution's existing editable grids."""

import json
from copy import deepcopy

from app.modules.proposals.content import content_from_paragraphs, validated

BASIC_FIELDS = {
    "proposal_number",
    "extension_type",
    "proponents",
    "department",
    "priority_program",
    "implementing_agencies",
    "collaborating_agencies",
    "project_sites",
    "project_duration",
    "target_beneficiaries",
    "proposed_budget",
    "agenda",
    "sdg",
}


def section_instructions(key: str, label: str, grid: dict | None) -> str:
    text = f"Section: {label}\nSection key: {key}\n"
    if grid:
        headers = [
            " ".join(
                node.get("text", "")
                for block in cell["content"]
                for node in block.get("content", [])
            )
            for cell in grid["content"][0]["content"]
        ]
        text += (
            f"TABLE CONTRACT: Return table_rows with exactly {len(headers)} cells per row. "
            "Return 1 to 3 concise data rows, with short cells. Do not repeat these headers: "
            + json.dumps(headers)
            + "\n"
        )
    elif key not in BASIC_FIELDS:
        text += "TABLE CONTRACT: No table in this section; return table_rows: [].\n"
    if key in BASIC_FIELDS:
        text += (
            f"TASK: Extract ONLY the extension proposal field '{label}' from the research above. "
            "Return JSON with a single value string, at most 180 characters. Do not summarize the study. "
            "If that exact field is not provided, the value MUST be For confirmation. "
            "A research study's duration is not the proposed extension duration. "
            "Do not invent a proposal number, person, office, institution, agency, location, date or budget.\n"
        )
    else:
        text += f"TASK: Draft ONLY '{label}' for the extension proposal, using the research above. "
        text += (
            "Write a community extension intervention, not another research study. "
            "Use 1 or 2 short paragraphs, at most 60 words each, without repeating sentences. "
            "Use findings to justify proposed training, demonstrations or other supported extension actions. "
            "Do not turn the study's methods or duration into an approved implementation plan. "
            "State proposed activities as proposals, never completed results. "
            "Do not expand acronyms or claim institutional alignment or proponent capability without evidence; "
            "mark those missing details For confirmation.\n"
        )
    return text


def draft_content(paragraphs: list[str], rows: list[list[str]], grid: dict | None) -> dict:
    content = content_from_paragraphs(paragraphs)
    if grid and rows:
        table = deepcopy(grid)
        columns = len(table["content"][0]["content"])
        if any(len(row) != columns for row in rows):
            raise ValueError("AI table width does not match the institution template")
        table["content"] = [table["content"][0]] + [
            {
                "type": "tableRow",
                "content": [
                    {"type": "tableCell", "content": content_from_paragraphs([cell])["content"]}
                    for cell in row
                ],
            }
            for row in rows
        ]
        content["content"].append(table)
    return validated(content)
