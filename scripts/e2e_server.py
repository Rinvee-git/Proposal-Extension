"""Start a real backend against the explicitly supplied, isolated test database."""
import os
from pathlib import Path

import uvicorn
from alembic import command
from alembic.config import Config
from sqlalchemy.engine import make_url

url = os.environ["TEST_DATABASE_URL"]
if not (make_url(url).database or "").endswith("_test") or not url.startswith("mysql+pymysql://"):
    raise RuntimeError("E2E requires a dedicated MySQL *_test database")
os.environ.update(DATABASE_URL=url, JOB_WORKERS="1", ENABLE_STUB_PROVIDER="true",
                  BOOTSTRAP_EMAIL="admin@example.org", BOOTSTRAP_PASSWORD="testing-password-123",
                  ENVIRONMENT="test", STORAGE_ROOT=str(Path(".local/e2e-storage").resolve()))
port = int(os.environ.get("E2E_PORT", "8107"))
os.environ["ALLOWED_ORIGINS"] = f"http://127.0.0.1:{port}"
command.upgrade(Config(str(Path(__file__).resolve().parents[1] / "backend/alembic.ini")), "head")
uvicorn.run("app.main:app", host="127.0.0.1", port=port, log_level="warning")
