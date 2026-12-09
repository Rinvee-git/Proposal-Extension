import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.config import settings
from app.core.db import SessionLocal, engine
from app.core.upload_limit import UploadLimitMiddleware
from app.modules.ai.conversion_router import router as conversion_router
from app.modules.ai.pipeline import conversion
from app.modules.ai.router import router as settings_router
from app.modules.auth.oauth import OAuthAccessLogFilter, callback_path
from app.modules.auth.router import google_callback
from app.modules.auth.router import router as auth_router
from app.modules.auth.service import bootstrap
from app.modules.auth.users_router import router as users_router
from app.modules.documents.extraction_router import router as extraction_router
from app.modules.documents.router import router as documents_router
from app.modules.export.router import router as export_router
from app.modules.export.service import export_job
from app.modules.jobs.router import router as jobs_router
from app.modules.jobs.service import JobFailure, WorkerPool
from app.modules.projects.router import router as projects_router
from app.modules.proposals.router import router as proposals_router
from app.modules.templates.router import router as templates_router
from app.modules.templates.service import seed_template


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings.storage_root.mkdir(parents=True, exist_ok=True)
    with SessionLocal() as db:
        bootstrap(db)
        seed_template(db)
    workers = WorkerPool(
        {"convert": conversion, "export_docx": export_job, "export_pdf": export_job}
    )
    workers.start()
    try:
        yield
    finally:
        workers.shutdown()
        engine.dispose()


app = FastAPI(title="Research-to-Extension Proposal Converter", version="0.1.0", lifespan=lifespan)
app.add_middleware(UploadLimitMiddleware)
logging.getLogger("uvicorn.access").addFilter(OAuthAccessLogFilter())
app.include_router(auth_router, prefix="/api/v1")
app.include_router(users_router, prefix="/api/v1")
# Preserve the conventional callback used by the owner's Google configuration.
app.add_api_route(
    "/auth/google/callback", google_callback, methods=["GET"], include_in_schema=False
)
if callback_path() not in {"/auth/google/callback", "/api/v1/auth/google/callback"}:
    raise ValueError(
        "GOOGLE_CALLBACK_URL must end in /auth/google/callback or /api/v1/auth/google/callback"
    )
app.include_router(projects_router, prefix="/api/v1")
app.include_router(documents_router, prefix="/api/v1")
app.include_router(templates_router, prefix="/api/v1")
app.include_router(jobs_router, prefix="/api/v1")
app.include_router(extraction_router, prefix="/api/v1")
app.include_router(conversion_router, prefix="/api/v1")
app.include_router(proposals_router, prefix="/api/v1")
app.include_router(settings_router, prefix="/api/v1")
app.include_router(export_router, prefix="/api/v1")


@app.exception_handler(JobFailure)
async def processing_error(request: Request, exc: JobFailure):
    return JSONResponse({"error": {"code": exc.code, "message": exc.message}}, status_code=400)


@app.exception_handler(StarletteHTTPException)
async def http_error(request: Request, exc: StarletteHTTPException):
    detail = (
        exc.detail
        if isinstance(exc.detail, dict)
        else {"code": "HTTP_ERROR", "message": str(exc.detail)}
    )
    return JSONResponse({"error": detail}, status_code=exc.status_code, headers=exc.headers)


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    return JSONResponse(
        {"error": {"code": "VALIDATION_ERROR", "message": "Invalid request fields"}},
        status_code=422,
    )


@app.exception_handler(SQLAlchemyError)
async def database_error(request: Request, exc: SQLAlchemyError):
    return JSONResponse(
        {"error": {"code": "DATABASE_ERROR", "message": "Database operation unavailable"}},
        status_code=503,
    )


@app.exception_handler(Exception)
async def unexpected_error(request: Request, exc: Exception):
    # Do not echo exceptions: parsers/providers can include sensitive input in messages.
    return JSONResponse(
        {"error": {"code": "INTERNAL_ERROR", "message": "Request could not be completed"}},
        status_code=500,
    )


@app.middleware("http")
async def security_headers(request: Request, call_next):
    origin = request.headers.get("origin")
    if request.method not in {"GET", "HEAD", "OPTIONS"} and origin:
        if origin not in settings.allowed_origins.split(","):
            return JSONResponse(
                {"error": {"code": "ORIGIN_DENIED", "message": "Origin not allowed"}},
                status_code=403,
            )
    try:
        response = await call_next(request)
    except Exception:
        # Consume unexpected parser/dependency failures here so ASGI servers do
        # not log exception messages that may embed document text or credentials.
        response = JSONResponse(
            {"error": {"code": "INTERNAL_ERROR", "message": "Request could not be completed"}},
            status_code=500,
        )
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers.setdefault("Referrer-Policy", "same-origin")
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; style-src 'self' 'unsafe-inline'; font-src 'self'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'self'"
    )
    if request.url.path.startswith("/api"):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.get("/api/v1/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/v1/health/ready")
def ready() -> dict[str, str]:
    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))
    return {"status": "ready"}


@app.get("/{path:path}", include_in_schema=False)
def static(path: str):
    if path == "api" or path.startswith("api/"):
        raise HTTPException(404, detail={"code": "NOT_FOUND", "message": "API route not found"})
    root = settings.static_dir.resolve()
    file = (root / path).resolve()
    if file.is_relative_to(root) and file.is_file():
        return FileResponse(file)
    if "." in path.rsplit("/", 1)[-1]:
        raise HTTPException(404, "Asset not found")
    if (root / "index.html").is_file():
        return FileResponse(root / "index.html")
    return JSONResponse(
        {"message": "Build the frontend with npm ci && npm run build"}, status_code=503
    )
