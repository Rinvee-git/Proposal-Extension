"""Consistent DB + filesystem backup/restore, using only the existing app/db services.

Local mode is for verification against dedicated test databases; URLs are environment variables.
"""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
from pathlib import Path

from sqlalchemy.engine import make_url


def sql_command(url: str, binary: str) -> tuple[list[str], dict[str, str]]:
    parsed = make_url(url)
    if parsed.drivername != "mysql+pymysql":
        raise ValueError("MySQL/PyMySQL URL required")
    arguments = [
        binary,
        "--protocol=TCP",
        f"--host={parsed.host or '127.0.0.1'}",
        f"--port={parsed.port or 3306}",
        f"--user={parsed.username}",
        "--default-character-set=utf8mb4",
    ]
    return arguments, {**os.environ, "MYSQL_PWD": parsed.password or ""}


def manifest(directory: Path) -> None:
    values = {
        str(file.relative_to(directory).as_posix()): hashlib.sha256(file.read_bytes()).hexdigest()
        for file in sorted(directory.rglob("*"))
        if file.is_file() and file.name != "manifest.json"
    }
    (directory / "manifest.json").write_text(json.dumps(values, indent=2), encoding="utf-8")


def verify(directory: Path) -> None:
    values = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    for name, checksum in values.items():
        path = (directory / name).resolve()
        if not path.is_relative_to(directory.resolve()) or not path.is_file() or path.is_symlink():
            raise ValueError("Unsafe or missing backup file")
        if hashlib.sha256(path.read_bytes()).hexdigest() != checksum:
            raise ValueError("Backup checksum mismatch")
    if "database.sql" not in values:
        raise ValueError("Backup has no database dump")


def backup_local(directory: Path, url: str, storage: Path, mysqldump: str = "mysqldump") -> None:
    parsed = make_url(url)
    if not (parsed.database or "").endswith("_test"):
        raise ValueError("Local backup verification requires a dedicated *_test database")
    if directory.resolve().is_relative_to(storage.resolve()):
        raise ValueError("Backup destination must be outside the source storage directory")
    directory.mkdir(parents=True, exist_ok=False)
    arguments, env = sql_command(url, mysqldump)
    with (directory / "database.sql").open("wb") as output:
        subprocess.run(
            [*arguments, "--single-transaction", "--no-tablespaces", parsed.database or ""],
            env=env,
            stdout=output,
            stderr=subprocess.PIPE,
            check=True,
            timeout=120,
        )
    shutil.copytree(storage, directory / "storage")
    manifest(directory)


def restore_local(directory: Path, url: str, storage: Path, mysql: str = "mysql") -> None:
    verify(directory)
    parsed = make_url(url)
    if not (parsed.database or "").endswith("_restore_test"):
        raise ValueError("Local restore verification requires a dedicated *_restore_test database")
    if storage.exists():
        raise ValueError("Restore storage directory must be new")
    arguments, env = sql_command(url, mysql)
    with (directory / "database.sql").open("rb") as source:
        subprocess.run(
            [*arguments, parsed.database or ""],
            env=env,
            stdin=source,
            capture_output=True,
            check=True,
            timeout=120,
        )
    shutil.copytree(directory / "storage", storage)


def compose(action: str, directory: Path) -> None:
    command = ["docker", "compose"]
    if action == "backup":
        directory.mkdir(parents=True, exist_ok=False)
    else:
        verify(directory)
    # Quiesce request/worker writes so the SQL snapshot and file copy agree.
    subprocess.run([*command, "stop", "app"], check=True)
    try:
        if action == "backup":
            with (directory / "database.sql").open("wb") as output:
                subprocess.run(
                    [
                        *command,
                        "exec",
                        "-T",
                        "db",
                        "sh",
                        "-c",
                        'MYSQL_PWD="$MYSQL_PASSWORD" exec mysqldump -u "$MYSQL_USER" --single-transaction --no-tablespaces "$MYSQL_DATABASE"',
                    ],
                    stdout=output,
                    check=True,
                )
            (directory / "storage").mkdir()
            subprocess.run(
                [*command, "cp", "app:/data/storage/.", str(directory / "storage")], check=True
            )
            manifest(directory)
        else:
            with (directory / "database.sql").open("rb") as source:
                subprocess.run(
                    [
                        *command,
                        "exec",
                        "-T",
                        "db",
                        "sh",
                        "-c",
                        'MYSQL_PWD="$MYSQL_PASSWORD" exec mysql -u "$MYSQL_USER" "$MYSQL_DATABASE"',
                    ],
                    stdin=source,
                    check=True,
                )
            subprocess.run(
                [*command, "cp", str(directory / "storage") + "/.", "app:/data/storage"], check=True
            )
    finally:
        subprocess.run([*command, "start", "app"], check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["backup", "restore", "verify"])
    parser.add_argument("directory", type=Path)
    parser.add_argument("--confirm-restore", action="store_true")
    arguments = parser.parse_args()
    if arguments.action == "verify":
        verify(arguments.directory)
    else:
        if arguments.action == "restore" and not arguments.confirm_restore:
            parser.error("Restore replaces the configured database; pass --confirm-restore")
        compose(arguments.action, arguments.directory.resolve())
