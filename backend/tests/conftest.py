import os

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

# Set before importing the app; test operations are confined to an explicitly named test DB.
TEST_URL = os.environ.get("TEST_DATABASE_URL")
if TEST_URL:
    parsed = make_url(TEST_URL)
    if parsed.drivername != "mysql+pymysql" or not (parsed.database or "").endswith("_test"):
        raise RuntimeError("TEST_DATABASE_URL must point to a dedicated MySQL *_test database")
    os.environ["DATABASE_URL"] = TEST_URL
    os.environ["JOB_WORKERS"] = "0"
    os.environ["ENABLE_STUB_PROVIDER"] = "true"
    os.environ["ENVIRONMENT"] = "test"
    os.environ["COOKIE_SECURE"] = "false"


@pytest.fixture
def mysql(tmp_path):
    if not TEST_URL:
        pytest.skip("Set TEST_DATABASE_URL to run real MySQL integration tests")
    from app.core.config import settings
    from app.core.db import SessionLocal
    from app.main import app
    from app.models import Base, User
    from app.modules.auth.router import attempts
    from app.modules.auth.service import hasher

    engine = create_engine(TEST_URL)
    with engine.begin() as connection:
        connection.execute(text("SET FOREIGN_KEY_CHECKS=0"))
        for table in reversed(Base.metadata.sorted_tables):
            connection.execute(text(f"DROP TABLE IF EXISTS `{table.name}`"))
        connection.execute(text("DROP TABLE IF EXISTS alembic_version"))
        connection.execute(text("SET FOREIGN_KEY_CHECKS=1"))
    command.upgrade(
        Config(str(__import__("pathlib").Path(__file__).parents[1] / "alembic.ini")), "head"
    )
    settings.storage_root = tmp_path
    attempts.clear()
    with SessionLocal() as db:
        for role in ["admin", "author", "reviewer"]:
            db.add(
                User(
                    email=f"{role}@example.org",
                    password_hash=hasher.hash("testing-password-123"),
                    role=role,
                )
            )
        db.commit()
    with TestClient(app) as client:
        assert (
            client.post(
                "/api/v1/auth/login",
                json={"email": "admin@example.org", "password": "testing-password-123"},
            ).status_code
            == 200
        )
        yield client
    engine.dispose()
