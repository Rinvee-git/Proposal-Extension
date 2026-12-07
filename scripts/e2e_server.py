"""Start a real backend against the explicitly supplied, isolated test database."""

import os
from pathlib import Path

import uvicorn
from alembic import command
from alembic.config import Config
from sqlalchemy import text
from sqlalchemy.engine import make_url

url = os.environ["TEST_DATABASE_URL"]
if not (make_url(url).database or "").endswith("_test") or not url.startswith("mysql+pymysql://"):
    raise RuntimeError("E2E requires a dedicated MySQL *_test database")
os.environ.update(
    DATABASE_URL=url,
    JOB_WORKERS="1",
    ENABLE_STUB_PROVIDER="true",
    BOOTSTRAP_EMAIL="admin@example.org",
    BOOTSTRAP_PASSWORD="testing-password-123",
    ENVIRONMENT="test",
    STORAGE_ROOT=str(Path(".local/e2e-storage").resolve()),
)
port = int(os.environ.get("E2E_PORT", "8107"))
os.environ["ALLOWED_ORIGINS"] = f"http://127.0.0.1:{port}"
from app.core.db import engine  # noqa: E402
from app.models import Base  # noqa: E402

# Every browser run starts from migrated, clean test data and matching storage.
with engine.begin() as connection:
    connection.execute(text("SET FOREIGN_KEY_CHECKS=0"))
    for table in reversed(Base.metadata.sorted_tables):
        connection.execute(text(f"DROP TABLE IF EXISTS `{table.name}`"))
    connection.execute(text("DROP TABLE IF EXISTS alembic_version"))
    connection.execute(text("SET FOREIGN_KEY_CHECKS=1"))
command.upgrade(Config(str(Path(__file__).resolve().parents[1] / "backend/alembic.ini")), "head")
uvicorn.run("app.main:app", host="127.0.0.1", port=port, log_level="warning")
