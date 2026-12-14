"""Build one bounded evidence packet per section, preserving reviewed corrections."""

import re

FIELDS = ("title", "objectives", "methods", "findings", "recommendations")
ALIASES = {
    "objective": "objectives",
    "objectives": "objectives",
    "aims": "objectives",
    "methods": "methods",
    "methodology": "methods",
    "findings": "findings",
    "results": "findings",
    "recommendations": "recommendations",
    "conclusions": "recommendations",
}
TERMS = {
    "proponents": "proponent project leader investigator author",
    "department": "department unit office faculty",
    "implementing_agencies": "implementing agency institution partner",
    "collaborating_agencies": "collaborating agency partner",
    "project_sites": "project site location community",
    "project_duration": "extension project duration implementation schedule",
    "target_beneficiaries": "beneficiaries target participants community",
    "proposed_budget": "extension project budget funding counterpart cost",
    "budget_requirements": "budget item quantity unit price cost funding counterpart",
    "timetable": "extension implementation schedule date timeline phase",
    "management": "proponent responsibility role expertise personnel",
    "rationale": "findings evidence needs gap limitations",
}


def _units(text: str) -> list[str]:
    return [part.strip() for part in re.split(r"\n+|(?<=[.!?])\s+(?=[A-Z])", text) if part.strip()]


def _fit(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    parts: list[str] = []
    used = 0
    for part in _units(text):
        if used + len(part) + 1 > limit:
            break
        parts.append(part)
        used += len(part) + 1
    if parts:
        return "\n".join(parts)
    # A single long paragraph/table row is bounded at a word boundary, visibly marked.
    return text[: max(0, limit - 15)].rsplit(" ", 1)[0] + " [excerpt]"


def evidence_context(structure: dict, section_key: str, limit: int = 6000) -> str:
    """Use reviewed fields once and retrieve relevant additional source passages.

    Original passages under a reviewed heading are excluded, so a correction cannot
    be undone by a later source chunk. Long inputs are selected, never drafted as
    disconnected chunks and concatenated into repeated full proposals.
    """
    limit = max(500, limit)
    priorities = ["recommendations", "findings", "objectives", "methods", "title"]
    if section_key == "rationale":
        priorities = ["findings", "recommendations", "objectives", "methods", "title"]
    elif section_key in {"general_objective", "specific_objectives", "objectives"}:
        priorities = ["objectives", "recommendations", "findings", "methods", "title"]
    sections = [(key, str(structure.get(key, "")).strip()) for key in priorities]
    sections = [(key, value) for key, value in sections if value]
    extra: list[str] = []
    active = None
    for block in structure.get("blocks", []):
        text = str(block.get("text", "")).strip()
        normalized = text.casefold().strip(":. ")
        if normalized in ALIASES:
            active = ALIASES[normalized]
            continue
        if block.get("type") == "heading":
            active = None
        if not text or (active and structure.get(active)):
            continue
        if any(text == value for _, value in sections):
            continue
        extra.extend(_units(text))
    terms = set(TERMS.get(section_key, section_key.replace("_", " ")).split())

    # Missing-information statements and matching field labels should not be lost.
    def score(value: str) -> int:
        words = set(re.findall(r"\w+", value.casefold()))
        return len(words & terms) * 3 + 2 * bool(words & {"missing", "unavailable", "confirmation"})

    extra = sorted(dict.fromkeys(extra), key=score, reverse=True)
    extra_budget = min(limit // 3, sum(len(v) + 1 for v in extra))
    reviewed_budget = limit - extra_budget - 220
    parts = ["REVIEWED EVIDENCE (takes priority over original wording):"]
    remaining = max(150, reviewed_budget)
    for index, (key, value) in enumerate(sections):
        allowance = max(50, remaining // (len(sections) - index))
        excerpt = _fit(value, max(30, allowance - len(key) - 3))
        parts.append(f"{key}: {excerpt}")
        remaining -= len(parts[-1]) + 1
    if extra:
        parts.append("ADDITIONAL SOURCE PASSAGES (evidence only):")
        budget = limit - len("\n".join(parts)) - 2
        for value in extra:
            if budget < 50:
                break
            excerpt = _fit(value, budget)
            parts.append(excerpt)
            budget -= len(excerpt) + 1
    return "\n".join(parts)[:limit]
