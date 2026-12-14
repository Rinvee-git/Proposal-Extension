"""Conservative checks for concrete claims; qualitative proposals still need review."""

import re
from decimal import Decimal

UNKNOWN = "For confirmation"
NUMBER = re.compile(r"(?<![\w.])\d+(?:,\d{3})*(?:\.\d+)?(?![\w.])")
MONEY = re.compile(r"(USD|US\$|PHP|₱|\$|EUR|€|GBP|£)\s*(\d+(?:,\d{3})*(?:\.\d+)?)", re.I)
DATES = re.compile(
    r"\b(?:19|20)\d{2}\b|\b\d{1,4}[-/]\d{1,2}[-/]\d{1,4}\b|\b(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d+(?:,\s*\d{4})?",
    re.I,
)
LABELS = {
    "proposal_number": r"(?:extension )?proposal (?:number|no)",
    "extension_type": r"extension type",
    "proponents": r"(?:extension |project )?proponents?",
    "department": r"(?:department|unit|office|department / unit / office)",
    "priority_program": r"priority program",
    "implementing_agencies": r"implementing agenc(?:y|ies)",
    "collaborating_agencies": r"collaborating agenc(?:y|ies)",
    "project_sites": r"(?:extension |project )sites?",
    "project_duration": r"(?:extension |project |implementation )(?:duration|period|dates?|schedule)",
    "target_beneficiaries": r"(?:(?:target |extension |project |target extension ))?(?:beneficiaries|target participants)",
    "proposed_budget": r"(?:extension |project |proposed |total project )(?:budget|cost)",
    "agenda": r"(?:extension services )?agenda",
    "sdg": r"(?:sdgs?|sustainable development goals)",
}
STOP = set(
    "the and for from with will proposed project extension this that into their they are was were have has not provided confirmation a an to of in on at be is it as by or".split()
)
UNITS = r"(?:hours?|hrs?|days?|weeks?|months?|years?|participants?|beneficiaries|trainees?|teachers?|gardeners?|sessions?|percent|%)"
SMALL_NUMBERS = dict(
    zip(
        "one two three four five six seven eight nine ten eleven twelve".split(),
        range(1, 13),
        strict=True,
    )
)


def _quantities(text: str) -> str:
    return re.sub(
        r"\b(" + "|".join(SMALL_NUMBERS) + r")\s+(?=" + UNITS + r"\b)",
        lambda m: str(SMALL_NUMBERS[m[1].casefold()]) + " ",
        text,
        flags=re.I,
    )


def _unit(value: str) -> str:
    value = value.casefold().rstrip("s")
    return {"hr": "hour", "%": "percent", "beneficiarie": "beneficiary"}.get(value, value)


def _norm(text: str) -> str:
    return " ".join(re.findall(r"\w+", text.casefold()))


def _unknown(text: str) -> bool:
    return bool(
        re.fullmatch(r"(?:For confirmation|to be confirmed|TBD|N/A)[.!]?", text.strip(), re.I)
    )


def _sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"\n+|(?<=[.!?])\s+(?=[A-Z])", text) if s.strip()]


def _facts(source: str, kind: str) -> list[str]:
    cues = {
        "schedule": r"(?:project|extension|implementation)\s+(?:duration|schedule|period|dates?|implementation)|implementation (?:start|end)",
        "budget": r"(?:project|extension|activity|proposed)\s+(?:budget|cost|funding)|budget(?:ary)? requirements|unit price|counterpart share",
        "beneficiaries": r"(?:target|extension)\s+(?:beneficiaries|participants|trainees)|beneficiaries\s*:",
    }
    return [s for s in _sentences(source) if re.search(cues[kind], s, re.I)]


def grounded_field(section_key: str, source_text: str) -> str | None:
    pattern = LABELS.get(section_key)
    if not pattern:
        return None
    values = []
    for line in source_text.splitlines():
        match = re.match(r"^\s*(?:[-*]\s*)?(?:" + pattern + r")\s*[:=]\s*(.+)$", line, re.I)
        if match and 0 < len(match[1].strip()) <= 180:
            values.append(match[1].strip())
    distinct = list(dict.fromkeys(values))
    return distinct[0] if len(distinct) == 1 else None


def extracted_basic_field(section_key: str, source_text: str) -> str | None:
    """Copy explicit administrative fields without asking a model to invent them.

    Beneficiaries can also be named in recommendations, so leave that extraction
    to the model when there is no explicit field. None means drafting is needed.
    """
    if section_key not in LABELS:
        return None
    known = grounded_field(section_key, source_text)
    if known:
        return known
    return None if section_key == "target_beneficiaries" else UNKNOWN


def _money(text: str) -> set[tuple[str, Decimal]]:
    aliases = {"₱": "PHP", "$": "USD", "US$": "USD", "€": "EUR", "£": "GBP"}
    return {
        (aliases.get(m[1].upper(), m[1].upper()), Decimal(m[2].replace(",", "")))
        for m in MONEY.finditer(text)
    }


def _numbers(text: str) -> set[Decimal]:
    return {Decimal(m[0].replace(",", "")) for m in NUMBER.finditer(text)}


def _compatible(claim: str, evidence: str) -> bool:
    words = set(_norm(claim).split()) - STOP
    other = set(_norm(evidence).split()) - STOP
    meaningful = {word for word in words if not word.isdigit()}
    return bool(meaningful & other)


def review_draft(
    paragraphs: list[str], table_rows: list[list[str]], source_text: str, section_key: str
) -> None:
    """Reject unsupported concrete values, without logging private source text.

    This catches concrete-value errors, not every possible unsupported qualitative
    claim. Budget row arithmetic/column grounding is handled by tables.py.
    """
    source_text = _quantities(source_text)
    sources = _sentences(source_text)
    if section_key in LABELS:
        for value in paragraphs:
            if _unknown(value):
                continue
            known = grounded_field(section_key, source_text)
            candidate = _quantities(
                re.sub(r"^proposed(?: beneficiaries)?\s*:\s*", "", value, flags=re.I)
            )
            if section_key == "target_beneficiaries":
                supported = _norm(candidate) in _norm(source_text)
            elif section_key in {"agenda", "sdg"}:
                supported = known is not None and _norm(candidate) == _norm(known)
            else:
                supported = known is not None and _norm(candidate) == _norm(known)
            if not supported:
                raise ValueError(
                    "This basic field requires explicit project source evidence; use For confirmation for absent information. A group named in the recommendations may be used as beneficiaries."
                )
    # Tables have dedicated semantic checks. Check their qualitative descriptions
    # here as well, but validate budget numbers only in their exact source columns.
    pieces = list(paragraphs)
    for row in table_rows:
        pieces.append(" | ".join(row[:2] if section_key == "budget_requirements" else row))
    for piece in pieces:
        piece = _quantities(piece)
        text = re.sub(r"^\s*(?:Objective\s+)?\d+[.):]\s*", "", piece, flags=re.I)
        text = re.sub(
            r"\b(?:SDGs?\s*(?:No\.?\s*)?\d+(?:\s*[,/&]\s*\d+)*|6\s*P['’]?s?)\b",
            "",
            text,
            flags=re.I,
        )
        if _unknown(text):
            continue
        monies = _money(text)
        if monies and not monies <= set().union(
            *(_money(s) for s in _facts(source_text, "budget"))
        ):
            raise ValueError(
                "Unsupported project amount or currency. Replace missing costs with For confirmation."
            )
        dates = DATES.findall(text)
        is_plan = section_key in {"project_duration", "timetable", "activity_design"} or bool(
            re.search(r"\b(?:will|scheduled|implementation|proposed)\b", text, re.I)
        )
        date_sources = _facts(source_text, "schedule") if is_plan else sources
        if dates and not all(any(_norm(d) in _norm(s) for s in date_sources) for d in dates):
            raise ValueError(
                "Implementation dates require explicit project schedule evidence. Study dates do not establish a project schedule; use For confirmation."
            )
        numeric_text = MONEY.sub("", DATES.sub("", text))
        # Six-month/year follow-up is a fixed institution column, not a commitment.
        if section_key == "sustainability":
            numeric_text = re.sub(
                r"\b(?:6|12)\s*months?\b|\b1\s*year\b", "", numeric_text, flags=re.I
            )
        for number in _numbers(numeric_text):
            candidates = sources
            if section_key in {"project_duration", "timetable", "activity_design"}:
                candidates = _facts(source_text, "schedule")
            elif section_key == "target_beneficiaries" or re.search(
                r"\b(?:will|proposed)\b.*\b(?:participants|beneficiaries|trainees)\b", text, re.I
            ):
                candidates = _facts(source_text, "beneficiaries")
            claimed_units = {
                _unit(m[2])
                for m in re.finditer(
                    r"(\d+(?:,\d{3})*(?:\.\d+)?)\s*(" + UNITS + r")", numeric_text, re.I
                )
                if Decimal(m[1].replace(",", "")) == number
            }

            def supports_quantity(evidence: str) -> bool:
                evidence_units = {
                    _unit(m[2])
                    for m in re.finditer(
                        r"(\d+(?:,\d{3})*(?:\.\d+)?)\s*(" + UNITS + r")", evidence, re.I
                    )
                    if Decimal(m[1].replace(",", "")) == number
                }
                return (
                    number in _numbers(evidence)
                    and _compatible(text, evidence)
                    and claimed_units <= evidence_units
                )

            if not any(supports_quantity(s) for s in candidates):
                raise ValueError(
                    "A numerical target, duration or quantity has no matching source context. Use qualitative proposed actions and For confirmation for missing quantities."
                )
