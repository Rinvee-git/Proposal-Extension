import hashlib
import importlib.util
import os
import shutil
from pathlib import Path

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from test_storage import FIXTURES

from app.core.config import settings


@pytest.mark.mysql
def test_actual_mysql_dump_restore_and_storage(mysql, tmp_path):
    binary = Path("C:/Program Files/MySQL/MySQL Server 8.0/bin")
    dump = shutil.which("mysqldump") or str(binary / "mysqldump.exe")
    restore = shutil.which("mysql") or str(binary / "mysql.exe")
    if not Path(dump).exists() or not Path(restore).exists():
        pytest.skip("Install MySQL client tools for backup verification")
    spec = importlib.util.spec_from_file_location(
        "backup", Path(__file__).parents[2] / "scripts/backup.py"
    )
    assert spec and spec.loader
    backup = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(backup)
    project = mysql.post("/api/v1/projects", json={"title": "Backup verification"}).json()
    document = mysql.post(
        f"/api/v1/projects/{project['uuid']}/documents",
        files={"file": ("research.docx", (FIXTURES / "research.docx").read_bytes())},
    ).json()
    destination = tmp_path.parent / (tmp_path.name + "-snapshot")
    backup.backup_local(destination, os.environ["TEST_DATABASE_URL"], settings.storage_root, dump)
    backup.verify(destination)
    source_url = make_url(os.environ["TEST_DATABASE_URL"])
    target_url = source_url.set(database="proposal_restore_test")
    admin_engine = create_engine(source_url.set(database=None))
    with admin_engine.begin() as connection:
        connection.execute(
            text(
                "CREATE DATABASE IF NOT EXISTS proposal_restore_test CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci"
            )
        )
    restored_storage = tmp_path / "restored"
    backup.restore_local(
        destination, target_url.render_as_string(hide_password=False), restored_storage, restore
    )
    target = create_engine(target_url)
    try:
        with target.connect() as connection:
            assert (
                connection.scalar(
                    text("SELECT title FROM research_projects WHERE uuid=:uuid"),
                    {"uuid": project["uuid"]},
                )
                == "Backup verification"
            )
            row = connection.execute(
                text("SELECT storage_path, sha256 FROM documents WHERE uuid=:uuid"),
                {"uuid": document["uuid"]},
            ).one()
            assert hashlib.sha256((restored_storage / row[0]).read_bytes()).hexdigest() == row[1]
    finally:
        target.dispose()
        with admin_engine.begin() as connection:
            connection.execute(text("DROP DATABASE proposal_restore_test"))
        admin_engine.dispose()
