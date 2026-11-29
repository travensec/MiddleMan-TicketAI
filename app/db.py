"""SQLite connection handling, schema creation and lightweight migrations."""
import sqlite3
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta

from app import config

MESSAGES_TABLE = """
CREATE TABLE IF NOT EXISTS messages (
    id                 INTEGER PRIMARY KEY AUTOINCREMENT,
    ticket_id          INTEGER NOT NULL REFERENCES tickets(id),
    sender_type        TEXT NOT NULL CHECK (sender_type IN ('requester','ai','technician','system')),
    sender_name        TEXT NOT NULL,
    content            TEXT NOT NULL,
    sources            TEXT NOT NULL DEFAULT '[]',
    suggested_replies  TEXT NOT NULL DEFAULT '[]',
    simulated          INTEGER NOT NULL DEFAULT 0,
    created_at         TEXT NOT NULL
);
"""

SCHEMA = f"""
CREATE TABLE IF NOT EXISTS employees (
    id          INTEGER PRIMARY KEY,
    name        TEXT NOT NULL,
    department  TEXT NOT NULL,
    email       TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS technicians (
    id              INTEGER PRIMARY KEY,
    name            TEXT NOT NULL,
    specialization  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS tickets (
    id                    INTEGER PRIMARY KEY AUTOINCREMENT,
    visitor_id            TEXT NOT NULL,
    employee_id           INTEGER NOT NULL REFERENCES employees(id),
    technician_id         INTEGER REFERENCES technicians(id),
    category              TEXT NOT NULL DEFAULT 'general'
                          CHECK (category IN ('networking','software','hardware','security','general')),
    assigned_agent        TEXT,
    priority              TEXT NOT NULL DEFAULT 'P4' CHECK (priority IN ('P1','P2','P3','P4')),
    status                TEXT NOT NULL DEFAULT 'Open'
                          CHECK (status IN ('Open','AI Troubleshooting','Escalated','In Progress','Resolved','Closed')),
    summary               TEXT NOT NULL,
    original_description  TEXT NOT NULL,
    diagnostic_summary    TEXT,
    routing_explanation   TEXT,
    device_info           TEXT,
    operating_system      TEXT,
    business_impact       TEXT,
    symptoms              TEXT NOT NULL DEFAULT '[]',   -- JSON list
    error_messages        TEXT NOT NULL DEFAULT '[]',   -- JSON list
    potential_causes      TEXT NOT NULL DEFAULT '[]',   -- JSON list (AI hypotheses)
    missing_information   TEXT NOT NULL DEFAULT '[]',   -- JSON list
    recommended_next_steps TEXT NOT NULL DEFAULT '[]',  -- JSON list
    sources               TEXT NOT NULL DEFAULT '[]',   -- JSON list of {{title, url}}
    reroute_count         INTEGER NOT NULL DEFAULT 0,
    early_warning         INTEGER NOT NULL DEFAULT 0,
    early_warning_reason  TEXT,
    early_warning_at      TEXT,
    early_warning_acknowledged INTEGER NOT NULL DEFAULT 0,
    escalation_reason     TEXT,
    resolution_summary    TEXT,
    auto_close_at         TEXT,                         -- set when the requester confirms a fix
    details_locked        INTEGER NOT NULL DEFAULT 0,   -- 1 once a technician edits the details
    created_at            TEXT NOT NULL,
    updated_at            TEXT NOT NULL,
    escalated_at          TEXT,
    resolved_at           TEXT,
    closed_at             TEXT
);

{MESSAGES_TABLE}

CREATE TABLE IF NOT EXISTS troubleshooting_steps (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    ticket_id        INTEGER NOT NULL REFERENCES tickets(id),
    description      TEXT NOT NULL,
    agent            TEXT NOT NULL,
    requester_result TEXT,
    outcome          TEXT NOT NULL DEFAULT 'not_attempted'
                     CHECK (outcome IN ('resolved','not_resolved','partially_helped','not_attempted','unknown')),
    created_at       TEXT NOT NULL,
    updated_at       TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS ticket_events (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    ticket_id    INTEGER NOT NULL REFERENCES tickets(id),
    event_type   TEXT NOT NULL,
    description  TEXT NOT NULL,
    actor        TEXT,                                  -- who did it, when a person did
    old_value    TEXT,
    new_value    TEXT,
    created_at   TEXT NOT NULL
);

-- One row per AI reply: used for cost limits and token accounting.
CREATE TABLE IF NOT EXISTS ai_usage (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    ip_hash       TEXT NOT NULL,
    live          INTEGER NOT NULL,
    input_tokens  INTEGER NOT NULL DEFAULT 0,
    output_tokens INTEGER NOT NULL DEFAULT 0,
    created_at    TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_messages_ticket ON messages(ticket_id);
CREATE INDEX IF NOT EXISTS idx_steps_ticket ON troubleshooting_steps(ticket_id);
CREATE INDEX IF NOT EXISTS idx_events_ticket ON ticket_events(ticket_id);
CREATE INDEX IF NOT EXISTS idx_tickets_visitor ON tickets(visitor_id);
CREATE INDEX IF NOT EXISTS idx_usage_ip ON ai_usage(ip_hash, created_at);
"""

# Columns added after the first release. Older databases get them on startup,
# so existing tickets are never lost when the schema grows.
MIGRATIONS = {
    "tickets": {"auto_close_at": "TEXT", "details_locked": "INTEGER NOT NULL DEFAULT 0"},
    "ticket_events": {"actor": "TEXT"},
    "messages": {"suggested_replies": "TEXT NOT NULL DEFAULT '[]'"},
}

EMPLOYEES = [
    (1, "Jordan Reyes", "Finance", "jordan.reyes@contoso-demo.com"),
    (2, "Priya Shah", "Marketing", "priya.shah@contoso-demo.com"),
    (3, "Marcus Lee", "Sales", "marcus.lee@contoso-demo.com"),
    (4, "Elena Novak", "Human Resources", "elena.novak@contoso-demo.com"),
]

TECHNICIANS = [
    (1, "Alex Carter", "Networking"),
    (2, "Sam Okafor", "Desktop Support"),
    (3, "Riley Chen", "Security Operations"),
]


def now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def hours_ago(hours: float) -> str:
    return (datetime.now(UTC) - timedelta(hours=hours)).isoformat(timespec="seconds")


def seconds_from_now(seconds: float) -> str:
    return (datetime.now(UTC) + timedelta(seconds=seconds)).isoformat(timespec="seconds")


@contextmanager
def connect():
    """One transaction: commit on success, roll back on any error."""
    conn = sqlite3.connect(config.DATABASE_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


@contextmanager
def immediate_transaction():
    """A write-locked transaction, for check-then-insert logic that must be atomic."""
    conn = sqlite3.connect(config.DATABASE_PATH, timeout=10, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("BEGIN IMMEDIATE")
    try:
        yield conn
        conn.execute("COMMIT")
    except Exception:
        conn.execute("ROLLBACK")
        raise
    finally:
        conn.close()


def _columns(conn, table: str) -> set[str]:
    return {row["name"] for row in conn.execute(f"PRAGMA table_info({table})")}


def _upgrade(conn) -> None:
    """Bring a database created by an older version up to the current schema.

    Runs inside one transaction (see init_db), so a failure leaves the old schema intact.
    """
    for table, columns in MIGRATIONS.items():
        for column, definition in columns.items():
            if column not in _columns(conn, table):
                conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")
    if "employee_result" in _columns(conn, "troubleshooting_steps"):
        conn.execute("ALTER TABLE troubleshooting_steps RENAME COLUMN employee_result TO requester_result")

    messages_sql = conn.execute("SELECT sql FROM sqlite_master WHERE name = 'messages'").fetchone()["sql"]
    if "'employee'" in messages_sql:
        # v1 called requesters 'employee'. SQLite can't alter a CHECK constraint, so rebuild the table.
        conn.execute("ALTER TABLE messages RENAME TO messages_v1")
        conn.execute(MESSAGES_TABLE)
    if conn.execute("SELECT 1 FROM sqlite_master WHERE name = 'messages_v1'").fetchone():
        columns = sorted(_columns(conn, "messages_v1") & _columns(conn, "messages"))
        selected = ["CASE sender_type WHEN 'employee' THEN 'requester' ELSE sender_type END"
                    if c == "sender_type" else c for c in columns]
        conn.execute(f"INSERT OR IGNORE INTO messages ({', '.join(columns)}) "
                     f"SELECT {', '.join(selected)} FROM messages_v1")
        conn.execute("DROP TABLE messages_v1")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_messages_ticket ON messages(ticket_id)")


def init_db() -> None:
    """Create or upgrade the schema and insert the fictional staff. Never deletes data."""
    with connect() as conn:
        conn.execute("PRAGMA journal_mode = WAL")  # readers don't block the writer
        conn.executescript(SCHEMA)
    with immediate_transaction() as conn:
        _upgrade(conn)
        conn.executemany("INSERT OR IGNORE INTO employees VALUES (?, ?, ?, ?)", EMPLOYEES)
        conn.executemany("INSERT OR IGNORE INTO technicians VALUES (?, ?, ?)", TECHNICIANS)
