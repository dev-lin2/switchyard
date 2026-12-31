"""Other tests create tables directly, so this is what proves the migrations work."""

import os
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parents[1]


def alembic(database: Path, *args: str) -> None:
    env = os.environ | {"DATABASE_URL": f"sqlite+aiosqlite:///{database.as_posix()}"}
    result = subprocess.run(
        [sys.executable, "-m", "alembic", *args], cwd=BACKEND, env=env, capture_output=True, text=True
    )
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize("existing", [True, False])
def test_migrations_match_the_models(tmp_path, existing):
    database = tmp_path / "test.db"
    alembic(database, "upgrade", "0001")
    if existing:
        with sqlite3.connect(database) as db:
            db.execute("INSERT INTO endpoints (task, prompt, enabled) VALUES ('chat', '', 1)")
        db.close()
    alembic(database, "upgrade", "head")
    alembic(database, "check")
    with sqlite3.connect(database) as db:
        tasks = [row[0] for row in db.execute("SELECT task FROM endpoints ORDER BY task")]
    db.close()
    # A new database stays empty, because seed.py only fills it when there are no endpoints.
    assert tasks == (["chat", "coding"] if existing else [])
