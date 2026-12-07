"""Bound multipart bodies before Starlette spools uploads to temporary disk."""

from fastapi import HTTPException
from starlette.responses import JSONResponse

from app.core.config import settings


class UploadLimitMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        path = scope.get("path", "")
        upload = (
            scope.get("type") == "http"
            and scope.get("method") == "POST"
            and (
                path == "/api/v1/templates"
                or (path.startswith("/api/v1/projects/") and path.endswith("/documents"))
            )
        )
        if not upload:
            return await self.app(scope, receive, send)
        limit = settings.max_upload_mb * 1024**2 + 64 * 1024
        error = {
            "code": "UPLOAD_TOO_LARGE",
            "message": "Upload body exceeds the configured file limit and form overhead",
        }
        length = dict(scope.get("headers", [])).get(b"content-length")
        if length and int(length) > limit:
            return await JSONResponse({"error": error}, status_code=413)(scope, receive, send)
        consumed = 0

        async def limited_receive():
            nonlocal consumed
            message = await receive()
            consumed += len(message.get("body", b""))
            if consumed > limit:
                raise HTTPException(413, detail=error)
            return message

        await self.app(scope, limited_receive, send)
