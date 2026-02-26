from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Optional

from flask import current_app, g


def get_db() -> sqlite3.Connection:
    if "db" not in g:
        db_path = current_app.config["DATABASE"]
        connection = sqlite3.connect(db_path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        g.db = connection
    return g.db


def close_db(_: Optional[BaseException] = None) -> None:
    connection = g.pop("db", None)
    if connection is not None:
        connection.close()


def _apply_sql_folder(connection: sqlite3.Connection, folder: Path) -> None:
    if not folder.exists():
        return

    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS schema_migrations (
            filename TEXT PRIMARY KEY,
            applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
        """
    )

    applied = {
        row["filename"]
        for row in connection.execute("SELECT filename FROM schema_migrations").fetchall()
    }

    for sql_file in sorted(folder.glob("*.sql")):
        if sql_file.name in applied:
            continue

        script = sql_file.read_text(encoding="utf-8")
        connection.executescript(script)
        connection.execute(
            "INSERT INTO schema_migrations (filename) VALUES (?)", (sql_file.name,)
        )
        connection.commit()


def init_database(db_path: str) -> None:
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")

    root = Path(__file__).resolve().parent.parent
    _apply_sql_folder(connection, root / "migrations")

    should_seed = connection.execute("SELECT COUNT(*) as c FROM users").fetchone()["c"] == 0
    if should_seed:
        seed_script_path = root / "seeds" / "001_seed.sql"
        if seed_script_path.exists():
            connection.executescript(seed_script_path.read_text(encoding="utf-8"))
            connection.commit()

    connection.close()
