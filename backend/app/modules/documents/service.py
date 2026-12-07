import hashlib
import uuid
import zipfile
from pathlib import Path

from fastapi import UploadFile

from app.core.config import settings
from app.core.errors import fail
from app.models import Document

MIME = {
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".pdf": "application/pdf",
}


def safe_path(relative: str) -> Path:
    root = settings.storage_root.resolve()
    path = (root / relative).resolve()
    if not path.is_relative_to(root):
        fail("INVALID_PATH", "Invalid storage path")
    return path


def validate_file(path: Path, suffix: str) -> None:
    with path.open("rb") as source:
        magic = source.read(8)
    if suffix == ".pdf":
        if not magic.startswith(b"%PDF-"):
            fail("INVALID_SIGNATURE", "File does not contain a PDF")
        return
    if suffix != ".docx" or not magic.startswith(b"PK"):
        fail("INVALID_SIGNATURE", "File does not contain a DOCX archive")
    try:
        with zipfile.ZipFile(path) as archive:
            entries = archive.infolist()
            if (
                len(entries) > 10000
                or sum(item.file_size for item in entries) > settings.max_archive_mb * 1024**2
            ):
                fail("ARCHIVE_TOO_LARGE", "Expanded document exceeds the safety limit", 413)
            if (
                "word/document.xml" not in archive.namelist()
                or "[Content_Types].xml" not in archive.namelist()
            ):
                fail("INVALID_DOCX", "Missing Word document content")
            for entry in entries:
                if entry.flag_bits & 1 or "vbaProject" in entry.filename:
                    fail(
                        "UNSUPPORTED_DOCX", "Encrypted or macro-enabled documents are not supported"
                    )
                if entry.filename.endswith((".xml", ".rels")):
                    xml = archive.read(entry)
                    if b"<!DOCTYPE" in xml or b"<!ENTITY" in xml:
                        fail("INVALID_XML", "Document XML entities are not permitted")
    except (zipfile.BadZipFile, RuntimeError):
        fail("INVALID_DOCX", "Invalid or encrypted DOCX archive")


async def store_upload(upload: UploadFile, kind: str, project_id: int | None) -> Document:
    name = (upload.filename or "document").replace("\\", "/").rsplit("/", 1)[-1][:255]
    suffix = Path(name).suffix.lower()
    if suffix not in MIME or (kind == "template_input" and suffix != ".docx"):
        fail("UNSUPPORTED_FILE", "Choose a .docx or .pdf document")
    relative = f"{uuid.uuid4().hex}{suffix}"
    path = safe_path(relative)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(suffix + ".part")
    size = 0
    checksum = hashlib.sha256()
    try:
        with temporary.open("xb") as output:
            while data := await upload.read(1024 * 1024):
                size += len(data)
                if size > settings.max_upload_mb * 1024**2:
                    fail("UPLOAD_TOO_LARGE", "Document exceeds the configured size limit", 413)
                checksum.update(data)
                output.write(data)
        if size == 0:
            fail("EMPTY_FILE", "Document is empty")
        validate_file(temporary, suffix)
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)
        await upload.close()
    return Document(
        project_id=project_id,
        kind=kind,
        original_name=name,
        storage_path=relative,
        mime_type=MIME[suffix],
        size_bytes=size,
        sha256=checksum.hexdigest(),
    )
