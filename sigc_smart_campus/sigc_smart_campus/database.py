"""SQLite storage."""
import sqlite3
from datetime import datetime, timezone

from flask import g
from werkzeug.security import generate_password_hash

import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    login_id TEXT NOT NULL UNIQUE,          -- college email, or worker login ID
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('student','staff','worker','admin')),
    sector TEXT,                            -- workers only
    reg_no TEXT,
    department TEXT,
    phone TEXT,
    lang TEXT NOT NULL DEFAULT 'en',
    active INTEGER NOT NULL DEFAULT 1,
    must_change INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS otps (
    email TEXT NOT NULL,
    purpose TEXT NOT NULL,                  -- register | reset
    code_hash TEXT NOT NULL,
    payload TEXT NOT NULL,
    expires REAL NOT NULL,
    sent_at REAL NOT NULL,
    attempts INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (email, purpose)
);
CREATE TABLE IF NOT EXISTS issues (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    reporter_id INTEGER NOT NULL REFERENCES users(id),
    sector TEXT NOT NULL,
    issue_type TEXT NOT NULL,
    block TEXT NOT NULL,
    room TEXT NOT NULL,
    room_key TEXT NOT NULL,
    description TEXT NOT NULL,
    priority TEXT NOT NULL DEFAULT 'Normal',
    image TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'Submitted',
    assigned_to INTEGER REFERENCES users(id),
    dup_key TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
-- The database itself refuses two open complaints for the same problem.
CREATE UNIQUE INDEX IF NOT EXISTS one_open_complaint ON issues(dup_key)
    WHERE dup_key IS NOT NULL AND status NOT IN ('Resolved','Rejected');
CREATE TABLE IF NOT EXISTS supporters (
    issue_id INTEGER NOT NULL REFERENCES issues(id),
    user_id INTEGER NOT NULL REFERENCES users(id),
    PRIMARY KEY (issue_id, user_id)
);
CREATE TABLE IF NOT EXISTS history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    issue_id INTEGER NOT NULL REFERENCES issues(id),
    event TEXT NOT NULL,                    -- created | status | moved
    status TEXT NOT NULL,
    note TEXT NOT NULL DEFAULT '',
    actor TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""


def now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def connect():
    conn = sqlite3.connect(config.DB_PATH, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def db():
    if "db" not in g:
        g.db = connect()
    return g.db


def close_db(_error=None):
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


def init_db():
    config.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    conn = connect()
    with conn:
        conn.executescript(SCHEMA)
        if not conn.execute("SELECT 1 FROM users WHERE role='admin'").fetchone():
            conn.execute(
                "INSERT INTO users (name, login_id, password_hash, role, must_change, created_at)"
                " VALUES (?,?,?,?,1,?)",
                ("Administrator", config.ADMIN_EMAIL,
                 generate_password_hash(config.ADMIN_PASSWORD), "admin", now()),
            )
    conn.close()
