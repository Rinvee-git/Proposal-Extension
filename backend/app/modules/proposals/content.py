from app.modules.jobs.service import JobFailure


def validate_content(value: dict) -> dict:
    count = 0
    chars = 0

    def walk(node: dict, parent: str | None, depth: int):
        nonlocal count, chars
        count += 1
        if count > 20000 or depth > 15 or not isinstance(node, dict):
            raise ValueError("Document structure exceeds supported limits")
        kind = node.get("type")
        allowed_children = {
            None: {"doc"},
            "doc": {"paragraph", "heading", "bulletList", "orderedList", "table"},
            "paragraph": {"text"},
            "heading": {"text"},
            "bulletList": {"listItem"},
            "orderedList": {"listItem"},
            "listItem": {"paragraph", "bulletList", "orderedList"},
            "table": {"tableRow"},
            "tableRow": {"tableCell", "tableHeader"},
            "tableCell": {"paragraph"},
            "tableHeader": {"paragraph"},
            "text": set(),
        }
        if kind not in allowed_children.get(parent, set()):
            raise ValueError("Unsupported editor node or nesting")
        if set(node) - {"type", "content", "attrs", "text", "marks"}:
            raise ValueError("Unsupported editor properties")
        attrs = node.get("attrs", {}) or {}
        if kind == "heading":
            if set(attrs) != {"level"} or attrs["level"] not in {1, 2, 3}:
                raise ValueError("Only heading levels 1–3 are supported")
        elif kind == "orderedList":
            if set(attrs) - {"start"} or attrs.get("start", 1) != 1:
                raise ValueError("Ordered lists start at 1")
        elif kind in {"tableCell", "tableHeader"}:
            if (
                set(attrs) - {"colspan", "rowspan", "colwidth"}
                or attrs.get("colspan", 1) != 1
                or attrs.get("rowspan", 1) != 1
                or attrs.get("colwidth") is not None
            ):
                raise ValueError("Merged or sized table cells are unsupported")
        elif attrs:
            raise ValueError("Unsupported node attributes")
        if kind == "text":
            text = node.get("text")
            if not isinstance(text, str) or not text or node.get("content"):
                raise ValueError("Invalid text node")
            chars += len(text)
            if chars > 100000:
                raise ValueError("Section exceeds the text limit")
            for mark in node.get("marks", []):
                if set(mark) != {"type"} or mark["type"] not in {"bold", "italic"}:
                    raise ValueError("Only bold and italic marks are supported")
        elif "text" in node or node.get("marks"):
            raise ValueError("Text and marks belong to text nodes")
        children = node.get("content", [])
        if not isinstance(children, list):
            raise ValueError("Invalid content list")
        if (
            kind
            in {
                "table",
                "tableRow",
                "bulletList",
                "orderedList",
                "listItem",
                "tableCell",
                "tableHeader",
            }
            and not children
        ):
            raise ValueError("Empty structural node")
        if kind == "listItem" and children[0].get("type") != "paragraph":
            raise ValueError("List items must start with a paragraph")
        if kind == "table":
            widths = {len(row.get("content", [])) for row in children}
            if len(widths) != 1 or len(children) > 100 or next(iter(widths)) > 20:
                raise ValueError("Only simple rectangular tables are supported")
        for child in children:
            walk(child, kind, depth + 1)

    walk(value, None, 0)
    return value


def content_from_paragraphs(paragraphs: list[str]) -> dict:
    return {
        "type": "doc",
        "content": [
            {"type": "paragraph", **({"content": [{"type": "text", "text": text}]} if text else {})}
            for text in paragraphs
        ],
    }


def validated(value: dict) -> dict:
    try:
        return validate_content(value)
    except (ValueError, TypeError, KeyError, AttributeError):
        raise JobFailure(
            "UNSUPPORTED_CONTENT", "Editor content is outside the supported document subset"
        ) from None
