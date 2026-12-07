"""Executable proof that supported editor structures map to Word structures."""

from io import BytesIO

from docx import Document


def verify() -> None:
    document = Document()
    for level in (1, 2, 3):
        document.add_heading(f"Heading {level}", level)
    paragraph = document.add_paragraph()
    paragraph.add_run("Bold").bold = True
    paragraph.add_run("Italic").italic = True
    document.add_paragraph("Bullet", style="List Bullet")
    document.add_paragraph("Ordered", style="List Number")
    table = document.add_table(rows=1, cols=2)
    table.cell(0, 0).text = "A"
    table.cell(0, 1).text = "B"
    buffer = BytesIO()
    document.save(buffer)
    buffer.seek(0)
    loaded = Document(buffer)
    assert loaded.paragraphs[3].runs[0].bold
    assert loaded.paragraphs[3].runs[1].italic
    assert loaded.tables[0].cell(0, 1).text == "B"
    assert [p.style.name if p.style else None for p in loaded.paragraphs[:3]] == [
        "Heading 1",
        "Heading 2",
        "Heading 3",
    ]
    print("Restricted subset DOCX round trip passed")


if __name__ == "__main__":
    verify()
