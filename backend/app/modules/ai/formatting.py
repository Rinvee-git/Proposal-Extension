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

SECTION_GUIDANCE = {
    "rationale": "Explain the source-supported problem, relevant findings, practical gap and why the proposed intervention addresses it in 2-4 focused paragraphs. Keep research limitations and synthetic examples explicit. No generic community-development introduction or fabricated citations.",
    "general_objective": "State one overall intended change for the supported target group in one sentence. Do not describe a training schedule or repeat the rationale.",
    "specific_objectives": "Give 3-6 distinct numbered objectives, exactly ONE short sentence per paragraph (at most 40 words), starting with observable verbs. Do not include the section title or explanations after each objective. Cover learning, practical application and assessment appropriate to the evidence. Do not invent percentages, headcounts or deadlines.",
    "objectives": "Give one overall objective and distinct numbered specific objectives using observable verbs. Targets and deadlines need project evidence.",
    "impact_pathways": "Explain the proposed causal chain: supported need -> activity -> tangible output -> participant outcome -> longer-term contribution. State assumptions. Do not repeat the rationale or claim impacts already occurred.",
    "implementation_strategies": "Describe distinct proposed stages: needs validation and preparation; practical delivery; supported application; follow-up. State what each stage does, how participants are selected fairly and what it produces. One focused paragraph per stage.",
    "activity_design": "Provide distinct practical session topics aligned to objectives. Each row: topic; supported hours or For confirmation; an observable learning outcome; supported person's name or a proposed functional role. Do not put topic descriptions in the hours column.",
    "timetable": "Provide preparation, delivery, application and follow-up work items. The 13 period columns are UNCONFIRMED periods, not calendar dates. Until an explicit project schedule is supplied, put For confirmation in period cells. Never put dates or narrative in period cells. Explain that periods require review.",
    "roles_responsibilities": "Describe proposed responsibilities of implementers, partners and beneficiaries separately. Use functional roles and mark appointments as For confirmation. Do not repeat session descriptions or imply unconfirmed partner commitments.",
    "management": "Use one row per proposed management role. Cells: supported person name or For confirmation; supported male count or For confirmation; supported female count or For confirmation; proposed role; concrete duties; required expertise (proposed). Never infer sex or demographic counts from names.",
    "organizational_structure": "Describe proposed reporting and coordination relationships among project lead, activity facilitators, monitoring role and beneficiaries. Distinguish roles from confirmed appointments. Do not invent named officers.",
    "monitoring_evaluation": "Give distinct assessment points in separate paragraphs. For each, state an observable indicator, evidence collection method, proposed assessment phase and responsible role. Include how results guide adjustments. Numerical targets and demographic facts need evidence.",
    "risks_benefits": "Each row concerns a specific proposed deliverable. Cells: deliverable; plausible risk; practical contingency; recovery/mitigation action; plausible benefit. Treat risks as possibilities. Do not copy labels as data.",
    "sustainability": "Each row links an objective to expected outcomes and concrete proposed continuation arrangements at six months and one year. Describe ownership, ongoing practice and support; do not claim funding or partnerships are committed.",
    "expected_outcomes": "Describe distinct intended changes in skills, practice or access and how each could be observed. Where relevant, identify proposed 6P outputs (publication, intellectual property, products, people services, places/partnerships, policy) without promising unsupported outputs. Activities are not outcomes.",
    "budget_requirements": "List relevant proposed expense items. EXACT cells: item; unit; quantity; unit price; SLSU share; counterpart share; total. Numeric cells contain source-supported amounts or For confirmation. Never put unit labels in quantity/price cells. Do not invent costs, quantities, currency or funding commitments. Omit summary/total rows: the application calculates totals from complete supported inputs.",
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
            "Return up to 6 useful distinct data rows with short cells. Do not repeat these headers: "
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
        if key == "target_beneficiaries":
            text += "A target group explicitly named in the recommendations is supported: use its name, without inventing a participant count. Do not discard an explicitly named group merely because the source uses a different field label.\n"
    else:
        text += f"TASK: Draft ONLY '{label}' for the extension proposal, using the research above. "
        text += (
            "Write a community extension intervention, not another research study. "
            "Follow the section-specific guidance below; use complete, concise sentences without repeating openings across sections. "
            "Use findings to justify proposed training, demonstrations or other supported extension actions. "
            "Do not turn the study's methods or duration into an approved implementation plan. "
            "State proposed activities as proposals, never completed results. "
            "Do not expand acronyms or claim institutional alignment or proponent capability without evidence; "
            "mark those missing details For confirmation.\n"
        )
        text += (
            "SECTION PURPOSE: "
            + SECTION_GUIDANCE.get(
                key,
                "Write focused content specific to this section, grounded in the supplied evidence.",
            )
            + "\n"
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
