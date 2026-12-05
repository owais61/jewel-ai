"""SQLite storage. Tenant (jeweller) data is separated by tenant_id on every row."""
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from .security import hash_password

DEMO_PASSWORD = os.environ.get("JEWELAI_DEMO_PASSWORD", "jewelai123")

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tenant_id TEXT NOT NULL,
    name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
    token TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id)
);
CREATE TABLE IF NOT EXISTS designs (
    id TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    user_id INTEGER NOT NULL,
    prompt TEXT NOT NULL,
    image_path TEXT NOT NULL,
    similarity REAL NOT NULL,
    similarity_level TEXT NOT NULL,
    quality TEXT NOT NULL,
    scan_complete INTEGER NOT NULL DEFAULT 1,
    status TEXT NOT NULL DEFAULT 'Draft',
    created_at TEXT NOT NULL,
    attempts INTEGER NOT NULL DEFAULT 1,
    match_source TEXT NOT NULL DEFAULT 'reference'
);
CREATE TABLE IF NOT EXISTS records (
    record_id TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    user_id INTEGER NOT NULL,
    design_id TEXT NOT NULL,
    prompt TEXT NOT NULL,
    fingerprint TEXT NOT NULL,
    similarity REAL NOT NULL,
    quality TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS downloads (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    record_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    user_id INTEGER NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TRIGGER IF NOT EXISTS records_no_update BEFORE UPDATE ON records
BEGIN SELECT RAISE(ABORT, 'records are append-only'); END;
CREATE TRIGGER IF NOT EXISTS records_no_delete BEFORE DELETE ON records
BEGIN SELECT RAISE(ABORT, 'records are append-only'); END;
CREATE TRIGGER IF NOT EXISTS downloads_no_update BEFORE UPDATE ON downloads
BEGIN SELECT RAISE(ABORT, 'downloads are append-only'); END;
CREATE TRIGGER IF NOT EXISTS downloads_no_delete BEFORE DELETE ON downloads
BEGIN SELECT RAISE(ABORT, 'downloads are append-only'); END;
"""

DEMO_USERS = [
    ("A", "Jeweller A", "a@demo.test"),
    ("B", "Jeweller B", "b@demo.test"),
    ("C", "Jeweller C", "c@demo.test"),
]


def data_dir() -> Path:
    path = Path(os.environ.get("JEWELAI_DATA", "data"))
    path.mkdir(parents=True, exist_ok=True)
    return path


@contextmanager
def connect():
    conn = sqlite3.connect(data_dir() / "jewelai.db")
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


NEW_DESIGN_COLUMNS = {
    "attempts": "INTEGER NOT NULL DEFAULT 1",
    "match_source": "TEXT NOT NULL DEFAULT 'reference'",
}


def _migrate(conn) -> None:
    """Add columns that older database files do not have yet."""
    existing = {row["name"] for row in conn.execute("PRAGMA table_info(designs)")}
    for column, ddl in NEW_DESIGN_COLUMNS.items():
        if column not in existing:
            conn.execute(f"ALTER TABLE designs ADD COLUMN {column} {ddl}")


def init_db() -> None:
    with connect() as conn:
        conn.executescript(SCHEMA)
        _migrate(conn)
        if conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
            for tenant, name, email in DEMO_USERS:
                conn.execute(
                    "INSERT INTO users (tenant_id, name, email, password_hash) VALUES (?,?,?,?)",
                    (tenant, name, email, hash_password(DEMO_PASSWORD)),
                )
