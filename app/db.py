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
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'jeweller'
);
CREATE TABLE IF NOT EXISTS sessions (
    token TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id),
    created_at TEXT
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
    match_source TEXT NOT NULL DEFAULT 'reference',
    review_note TEXT NOT NULL DEFAULT ''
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
    created_at TEXT NOT NULL,
    reviewed_by TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS reviews (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    design_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    reviewer_id INTEGER NOT NULL,
    decision TEXT NOT NULL,
    note TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS downloads (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    record_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    user_id INTEGER NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS passports (
    public_id TEXT PRIMARY KEY,
    record_id TEXT NOT NULL UNIQUE,
    tenant_id TEXT NOT NULL,
    gold_carat INTEGER NOT NULL,
    gold_weight_g REAL NOT NULL,
    stones TEXT NOT NULL,
    maker TEXT NOT NULL,
    made_on TEXT NOT NULL,
    notes TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);
CREATE TRIGGER IF NOT EXISTS passports_no_update BEFORE UPDATE ON passports
BEGIN SELECT RAISE(ABORT, 'passports are append-only'); END;
CREATE TRIGGER IF NOT EXISTS passports_no_delete BEFORE DELETE ON passports
BEGIN SELECT RAISE(ABORT, 'passports are append-only'); END;
CREATE TRIGGER IF NOT EXISTS records_no_update BEFORE UPDATE ON records
BEGIN SELECT RAISE(ABORT, 'records are append-only'); END;
CREATE TRIGGER IF NOT EXISTS records_no_delete BEFORE DELETE ON records
BEGIN SELECT RAISE(ABORT, 'records are append-only'); END;
CREATE TRIGGER IF NOT EXISTS reviews_no_update BEFORE UPDATE ON reviews
BEGIN SELECT RAISE(ABORT, 'reviews are append-only'); END;
CREATE TRIGGER IF NOT EXISTS reviews_no_delete BEFORE DELETE ON reviews
BEGIN SELECT RAISE(ABORT, 'reviews are append-only'); END;
CREATE TRIGGER IF NOT EXISTS downloads_no_update BEFORE UPDATE ON downloads
BEGIN SELECT RAISE(ABORT, 'downloads are append-only'); END;
CREATE TRIGGER IF NOT EXISTS downloads_no_delete BEFORE DELETE ON downloads
BEGIN SELECT RAISE(ABORT, 'downloads are append-only'); END;
"""

DEMO_USERS = [
    ("A", "Jeweller A", "a@demo.test", "jeweller"),
    ("B", "Jeweller B", "b@demo.test", "jeweller"),
    ("C", "Jeweller C", "c@demo.test", "jeweller"),
    ("REVIEW", "Reviewer", "reviewer@demo.test", "reviewer"),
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


NEW_COLUMNS = {
    "users": {"role": "TEXT NOT NULL DEFAULT 'jeweller'"},
    "designs": {
        "attempts": "INTEGER NOT NULL DEFAULT 1",
        "match_source": "TEXT NOT NULL DEFAULT 'reference'",
        "review_note": "TEXT NOT NULL DEFAULT ''",
    },
    "records": {"reviewed_by": "TEXT NOT NULL DEFAULT ''"},
    "sessions": {"created_at": "TEXT"},
}


def _migrate(conn) -> None:
    """Add columns that older database files do not have yet."""
    for table, columns in NEW_COLUMNS.items():
        existing = {row["name"] for row in conn.execute(f"PRAGMA table_info({table})")}
        for column, ddl in columns.items():
            if column not in existing:
                conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}")


def init_db() -> None:
    with connect() as conn:
        conn.executescript(SCHEMA)
        _migrate(conn)
        for tenant, name, email, role in DEMO_USERS:
            if not conn.execute("SELECT 1 FROM users WHERE email = ?", (email,)).fetchone():
                conn.execute(
                    "INSERT INTO users (tenant_id, name, email, password_hash, role)"
                    " VALUES (?,?,?,?,?)",
                    (tenant, name, email, hash_password(DEMO_PASSWORD), role),
                )
