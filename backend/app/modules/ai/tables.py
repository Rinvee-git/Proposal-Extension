"""Validate the meaning of canonical QF-EX02 grid cells and calculate totals."""

import re
from decimal import ROUND_HALF_UP, Decimal

UNKNOWN = "For confirmation"
WIDTHS = {
    "activity_design": 4,
    "timetable": 14,
    "management": 6,
    "risks_benefits": 5,
    "sustainability": 4,
    "budget_requirements": 7,
}
ROW_FIELDS = {
    "activity_design": ("topic", "hours", "learning_outcome", "person_in_charge"),
    "timetable": ("activity", *(f"period_{i}" for i in range(1, 14))),
    "management": ("name", "male_count", "female_count", "role", "duties", "expertise"),
    "risks_benefits": ("deliverable", "risk", "contingency", "mitigation", "benefit"),
    "sustainability": ("objective", "expected_outcome", "after_six_months", "after_one_year"),
    "budget_requirements": (
        "item",
        "unit",
        "quantity",
        "unit_price",
        "slsu_share",
        "counterpart_share",
        "total",
    ),
}
MISSING = {"", "for confirmation", "to be confirmed", "tbd", "n/a", "-", "—"}


def _norm(value: str) -> str:
    return " ".join(re.sub(r"[^\w]+", " ", value.casefold()).split())


def _number(value: str) -> Decimal | None:
    value = re.sub(r"^(?:PHP|USD|P|₱|\$)\s*", "", value.strip(), flags=re.I)
    if not re.fullmatch(r"(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?", value):
        return None
    return Decimal(value.replace(",", ""))


def _money(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _currency(value: str) -> str:
    match = re.match(r"^(PHP|USD|₱|\$)\s*\d", value.strip(), re.I)
    return {"₱": "PHP", "$": "USD"}.get(match[1].upper(), match[1].upper()) if match else ""


def _source_supports(item: str, required: dict[int, Decimal], source: str) -> dict[int, str] | None:
    labels = {
        2: r"(?:quantity|qty)",
        3: r"(?:unit price|unit cost)",
        4: r"(?:SLSU(?: share| amount)?)",
        5: r"(?:counterpart(?: share| amount)?)",
        6: r"(?:total(?: cost)?)",
    }
    for line in source.splitlines():
        if "|" in line:
            cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
            if len(cells) == 7 and _norm(cells[0]) == _norm(item):
                if all(_number(cells[i]) == value for i, value in required.items()):
                    return {i: cells[i] for i in required}
        elif _norm(item) in _norm(line):
            found = {}
            for index, label in labels.items():
                match = re.search(
                    label + r"\s*[:=]\s*((?:(?:PHP|USD|₱|\$)\s*)?[\d,.]+)", line, re.I
                )
                if match:
                    found[index] = match[1]
            if required and all(
                _number(found.get(i, "")) == value for i, value in required.items()
            ):
                return found
    return None


def review_table_rows(
    section_key: str, rows: list[list[str]], headers: list[str], source_text: str
) -> list[list[str]]:
    width = WIDTHS.get(section_key)
    if width is None or len(headers) != width:
        return rows
    header_names = {_norm(header) for header in headers if _norm(header)}
    result: list[list[str]] = []
    currencies: set[str] = set()
    for original in rows:
        if len(original) != width:
            raise ValueError(f"Each table row must contain exactly {width} cells.")
        row = [str(cell).strip() for cell in original]
        if [_norm(cell) for cell in row] == [_norm(header) for header in headers]:
            continue  # The template already supplies this exact header row.
        if len({_norm(cell) for cell in row} & header_names) >= 2:
            raise ValueError("Data rows must not repeat or rearrange the table headers.")
        row = [
            ("" if section_key == "timetable" and i > 0 and not cell else UNKNOWN)
            if cell.casefold() in MISSING
            else cell
            for i, cell in enumerate(row)
        ]
        if section_key in {"activity_design", "risks_benefits", "sustainability"} and all(
            cell == UNKNOWN for cell in row
        ):
            raise ValueError(
                "Supply a relevant proposed activity or outcome with qualitative details; an entirely unknown row is not useful."
            )
        if section_key == "timetable":
            for i in range(1, width):
                if row[i].casefold() == "x":
                    # Existing headings do not identify real periods. Do not silently
                    # turn an unconfirmed phase sequence into an approved schedule.
                    if not re.search(
                        r"(?:project|extension|implementation)\s+(?:schedule|timetable)",
                        source_text,
                        re.I,
                    ):
                        raise ValueError(
                            "Period marks need an explicit project schedule; use For confirmation."
                        )
                    row[i] = "X"
                elif row[i] not in {"", UNKNOWN}:
                    raise ValueError(
                        "Timetable period cells must be X, blank, or For confirmation; never dates or prose."
                    )
        elif section_key == "activity_design":
            if row[1] != UNKNOWN and not re.fullmatch(
                r"\d+(?:\.\d+)?(?:\s*(?:hours?|hrs?))?", row[1], re.I
            ):
                raise ValueError("Activity hours must be a supported number or For confirmation.")
        elif section_key == "management":
            if any(value != UNKNOWN and not value.isdigit() for value in row[1:3]):
                raise ValueError(
                    "Management male/female cells require supported counts or For confirmation."
                )
        elif section_key == "budget_requirements":
            if _norm(row[0]) in {"total", "grand total", "subtotal"}:
                continue  # Rebuild totals deterministically below.
            if _number(row[1]) is not None:
                raise ValueError("Budget unit must name a unit; quantity belongs in column 3.")
            values = {i: _number(row[i]) for i in range(2, 7)}
            if any(values[i] is None and row[i] != UNKNOWN for i in values):
                raise ValueError(
                    "Budget columns 3-7 require numbers or For confirmation; check the column order."
                )
            quantity, price, own, counterpart = (values[i] for i in range(2, 6))
            product = (
                _money(quantity * price) if quantity is not None and price is not None else None
            )
            shares = (
                _money(own + counterpart) if own is not None and counterpart is not None else None
            )
            if product is not None and shares is not None and product != shares:
                raise ValueError(
                    "Budget quantity times unit price must equal the combined funding shares."
                )
            total = product if product is not None else shares
            if total is not None and any(
                value is not None and _money(value) > total for value in (own, counterpart)
            ):
                raise ValueError("A budget funding share cannot exceed the row total.")
            required = {
                i: value
                for i, value in values.items()
                if value is not None and (i < 6 or total is None)
            }
            supported = _source_supports(row[0], required, source_text) if required else {}
            if required and supported is None:
                raise ValueError(
                    "Budget numbers need labelled source evidence for the same expense item; use For confirmation for missing inputs."
                )
            supported = supported or {}
            for i in required:
                original_currency = _currency(supported[i])
                generated_currency = _currency(row[i])
                if generated_currency and generated_currency != original_currency:
                    raise ValueError(
                        "Budget currency must match the supporting source item; do not convert or invent currencies."
                    )
                if original_currency:
                    currencies.add(original_currency)
            if len(currencies) > 1:
                raise ValueError(
                    "Budget totals cannot combine different currencies. Supply consistent project budget values."
                )
            prefix = next(iter(currencies)) + " " if currencies else ""
            if total is not None:
                row[6] = prefix + f"{total:.2f}"
        if row not in result:
            result.append(row)
    if section_key == "budget_requirements" and result:
        prefix = next(iter(currencies)) + " " if currencies else ""
        totals = []
        for index in (4, 5, 6):
            amounts = [_number(row[index]) for row in result]
            totals.append(
                prefix + f"{sum((n for n in amounts if n is not None), Decimal(0)):.2f}"
                if all(n is not None for n in amounts)
                else UNKNOWN
            )
        result.append(["TOTAL", "", "", "", *totals])
    if not result:
        raise ValueError("Supply at least one meaningful data row, not only a header or total.")
    return result
