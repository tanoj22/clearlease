"""SQLite storage for ClearLease. Plain sqlite3, one file in data/.

Dates are stored as ISO text (YYYY-MM-DD). Status changes go through lifecycle.py,
never through raw UPDATEs from the API or UI.
"""
import re
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DB_PATH = ROOT / "data" / "clearlease.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS companies (
    id              TEXT PRIMARY KEY,
    name            TEXT NOT NULL,
    manager_name    TEXT NOT NULL,
    emergency_phone TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS units (
    id          TEXT PRIMARY KEY,
    address     TEXT NOT NULL,
    tenant_name TEXT NOT NULL,
    company_id  TEXT REFERENCES companies(id)
);
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    email         TEXT NOT NULL UNIQUE COLLATE NOCASE,
    password_hash TEXT NOT NULL,
    name          TEXT NOT NULL,
    role          TEXT NOT NULL CHECK (role IN ('tenant', 'manager')),
    company_id    TEXT NOT NULL REFERENCES companies(id),
    unit_id       TEXT REFERENCES units(id),
    CHECK ((role = 'tenant') = (unit_id IS NOT NULL))
);
CREATE TABLE IF NOT EXISTS session_meta (
    key   TEXT PRIMARY KEY,
    value TEXT
);
CREATE TABLE IF NOT EXISTS settings (   -- manager overrides of rules.yaml for this demo copy
    key   TEXT PRIMARY KEY,
    value INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS requests (
    id                TEXT PRIMARY KEY,
    unit_id           TEXT NOT NULL REFERENCES units(id),
    title             TEXT NOT NULL,
    description       TEXT NOT NULL,
    room              TEXT,
    category          TEXT,
    urgency           TEXT NOT NULL CHECK (urgency IN ('emergency', 'urgent', 'routine')),
    status            TEXT NOT NULL CHECK (status IN ('submitted', 'in_progress', 'awaiting_confirmation',
                                                      'completed', 'partially_completed', 'disputed')),
    created_at        TEXT NOT NULL,
    linked_request_id TEXT REFERENCES requests(id)
);
CREATE TABLE IF NOT EXISTS events (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    request_id TEXT NOT NULL REFERENCES requests(id),
    date       TEXT NOT NULL,
    actor      TEXT NOT NULL CHECK (actor IN ('tenant', 'manager', 'system')),
    type       TEXT NOT NULL,
    text       TEXT,
    photo_file TEXT
);
CREATE TABLE IF NOT EXISTS lease_clauses (
    id       INTEGER PRIMARY KEY,
    number   INTEGER NOT NULL UNIQUE,
    title    TEXT NOT NULL,
    text     TEXT NOT NULL,
    max_fine INTEGER
);
CREATE TABLE IF NOT EXISTS fines (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    unit_id      TEXT NOT NULL REFERENCES units(id),
    amount       INTEGER NOT NULL,
    reason       TEXT NOT NULL,
    date         TEXT NOT NULL,
    status       TEXT NOT NULL CHECK (status IN ('issued', 'questioned', 'blocked')),
    outcome      TEXT CHECK (outcome IN ('supported', 'exceeds_max', 'no_clause', 'vague')),
    clause_id    INTEGER REFERENCES lease_clauses(id),
    clause_quote TEXT,
    verified     INTEGER NOT NULL DEFAULT 0,
    explanation  TEXT,
    tenant_note  TEXT
);
"""


def connect(path: Path | str | None = None) -> sqlite3.Connection:
    """Open (and create if needed) the database. Rows come back as sqlite3.Row."""
    path = Path(path) if path else DB_PATH
    if str(path) != ":memory:":
        path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(SCHEMA)
    return conn


# --- settings ------------------------------------------------------------------
def setting_overrides(conn: sqlite3.Connection) -> dict[str, int]:
    return {r["key"]: r["value"] for r in conn.execute("SELECT key, value FROM settings")}


def save_settings(conn: sqlite3.Connection, values: dict[str, int]) -> None:
    conn.executemany("INSERT INTO settings (key, value) VALUES (?, ?) "
                     "ON CONFLICT(key) DO UPDATE SET value = excluded.value", values.items())


def clear_settings(conn: sqlite3.Connection) -> None:
    conn.execute("DELETE FROM settings")


# --- lease ---------------------------------------------------------------------
_CLAUSE = re.compile(r"^## (\d+)\. (.+?)\n(.*?)(?=^## |\Z)", re.M | re.S)
_MAX_FINE = re.compile(r"fine of up to \$([\d,]+)")


def parse_lease(text: str) -> list[dict]:
    """Numbered '## N. Title' sections -> clauses. max_fine comes from 'fine of up to $X'."""
    clauses = []
    for num, title, body in _CLAUSE.findall(text):
        body = " ".join(body.split())
        m = _MAX_FINE.search(body)
        clauses.append({"number": int(num), "title": title.strip(), "text": body,
                        "max_fine": int(m.group(1).replace(",", "")) if m else None})
    if not clauses:
        raise ValueError("No numbered clauses ('## 1. Title') found in the lease.")
    return clauses


def load_lease(conn: sqlite3.Connection, text: str) -> None:
    conn.executemany("INSERT INTO lease_clauses (number, title, text, max_fine) VALUES (?, ?, ?, ?)",
                     [(c["number"], c["title"], c["text"], c["max_fine"]) for c in parse_lease(text)])


def clauses(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    return conn.execute("SELECT * FROM lease_clauses ORDER BY number").fetchall()


# --- reads ---------------------------------------------------------------------
def get_request(conn: sqlite3.Connection, request_id: str) -> sqlite3.Row | None:
    return conn.execute("SELECT * FROM requests WHERE id = ?", (request_id,)).fetchone()


def _units_clause(unit_ids) -> tuple[str, list]:
    """unit_ids: None for every unit, a single id, or a list of ids (an empty list matches nothing)."""
    if unit_ids is None:
        return "", []
    ids = [unit_ids] if isinstance(unit_ids, str) else list(unit_ids)
    return f" WHERE unit_id IN ({','.join('?' * len(ids)) or 'NULL'})", ids


def list_requests(conn: sqlite3.Connection, unit_id: str | list[str] | None = None) -> list[sqlite3.Row]:
    where, args = _units_clause(unit_id)
    return conn.execute(f"SELECT * FROM requests{where} ORDER BY created_at, id", args).fetchall()


def events(conn: sqlite3.Connection, request_id: str) -> list[sqlite3.Row]:
    return conn.execute("SELECT * FROM events WHERE request_id = ? ORDER BY date, id", (request_id,)).fetchall()


def fines(conn: sqlite3.Connection, unit_id: str | list[str] | None = None) -> list[sqlite3.Row]:
    where, args = _units_clause(unit_id)
    return conn.execute(f"SELECT * FROM fines{where} ORDER BY date, id", args).fetchall()


# --- accounts ------------------------------------------------------------------
def company_units(conn: sqlite3.Connection, company_id: str) -> list[sqlite3.Row]:
    return conn.execute("SELECT * FROM units WHERE company_id = ? ORDER BY id", (company_id,)).fetchall()


def get_user(conn: sqlite3.Connection, user_id: int | str | None) -> sqlite3.Row | None:
    if user_id is None:
        return None
    return conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()


def user_by_email(conn: sqlite3.Connection, email: str) -> sqlite3.Row | None:
    return conn.execute("SELECT * FROM users WHERE email = ?", (email.strip(),)).fetchone()


def get_meta(conn: sqlite3.Connection, key: str) -> str | None:
    row = conn.execute("SELECT value FROM session_meta WHERE key = ?", (key,)).fetchone()
    return row["value"] if row else None


def set_meta(conn: sqlite3.Connection, key: str, value: str | None) -> None:
    conn.execute("INSERT INTO session_meta (key, value) VALUES (?, ?) "
                 "ON CONFLICT(key) DO UPDATE SET value = excluded.value", (key, value))


def next_request_id(conn: sqlite3.Connection) -> str:
    """Portal-style id: MR-<one more than the highest number>-1."""
    nums = [int(m.group(1)) for (rid,) in conn.execute("SELECT id FROM requests")
            if (m := re.match(r"MR-(\d+)-\d+$", rid))]
    return f"MR-{(max(nums) + 1) if nums else 10001}-1"
