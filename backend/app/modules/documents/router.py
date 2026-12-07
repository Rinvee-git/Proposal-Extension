from fastapi import APIRouter, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.core.errors import fail
from app.core.repository import audit, by_uuid, project_access, project_by_id
from app.core.schemas import DocumentView
from app.models import Document
from app.modules.auth.service import DB, CurrentUser
from app.modules.documents.service import safe_path, store_upload

router = APIRouter(tags=["documents"])


@router.post("/projects/{uuid}/documents", response_model=DocumentView, status_code=201)
async def upload(uuid: str, file: UploadFile, user: CurrentUser, db: DB):
    project = project_access(db, user, uuid)
    document = await store_upload(file, "source", project.id)
    db.add(document)
    try:
        db.flush()
        audit(db, user, "source.upload", "document", document.uuid)
        db.commit()
    except IntegrityError:
        db.rollback()
        safe_path(document.storage_path).unlink(missing_ok=True)
        existing = db.scalar(
            select(Document).where(
                Document.project_id == project.id,
                Document.sha256 == document.sha256,
                Document.kind == "source",
            )
        )
        if existing:
            return existing
        raise
    except Exception:
        db.rollback()
        safe_path(document.storage_path).unlink(missing_ok=True)
        raise
    return document


@router.get("/documents/{uuid}/download")
def download(uuid: str, user: CurrentUser, db: DB):
    document = by_uuid(db, Document, uuid)
    if document.project_id is not None:
        project_by_id(db, user, document.project_id)
    elif user.role != "admin":
        fail("FORBIDDEN", "Administrator access required", 403)
    path = safe_path(document.storage_path)
    if not path.is_file():
        fail("FILE_MISSING", "Stored document is unavailable", 404)
    return FileResponse(path, filename=document.original_name, media_type=document.mime_type)
