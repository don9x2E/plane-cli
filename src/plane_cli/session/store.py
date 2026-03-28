from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from threading import Lock
from typing import Any

DB_PATH = Path.home() / ".local" / "share" / "plane-cli" / "sessions.db"


@dataclass(slots=True)
class Session:
    id: str
    workspace: str | None = None
    project: str | None = None
    last_focus_id: str | None = None
    last_focus_sequence_id: str | None = None
    last_created_id: str | None = None
    last_list: list[dict[str, Any]] = field(default_factory=list)
    created_at: datetime | None = None
    updated_at: datetime | None = None


@dataclass(slots=True)
class Message:
    id: int
    session_id: str
    role: str
    content: str
    intent: str | None
    created_at: datetime | None = None


_DB_LOCK = Lock()


def _ensure_database() -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS sessions (
                id TEXT PRIMARY KEY,
                workspace TEXT,
                project TEXT,
                last_focus_id TEXT,
                last_focus_sequence_id TEXT,
                last_created_id TEXT,
                last_list JSON,
                created_at TIMESTAMP,
                updated_at TIMESTAMP
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS conversation_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT,
                role TEXT,
                content TEXT,
                intent TEXT,
                created_at TIMESTAMP,
                FOREIGN KEY (session_id) REFERENCES sessions(id)
            )
            """
        )
        conn.commit()


def _connect() -> sqlite3.Connection:
    _ensure_database()
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def _parse_dt(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None


def _row_to_session(row: sqlite3.Row) -> Session:
    raw_list = row["last_list"]
    parsed_list = json.loads(raw_list) if raw_list else []
    if not isinstance(parsed_list, list):
        parsed_list = []
    return Session(
        id=row["id"],
        workspace=row["workspace"],
        project=row["project"],
        last_focus_id=row["last_focus_id"],
        last_focus_sequence_id=row["last_focus_sequence_id"],
        last_created_id=row["last_created_id"],
        last_list=parsed_list,
        created_at=_parse_dt(row["created_at"]),
        updated_at=_parse_dt(row["updated_at"]),
    )


def create_session() -> Session:
    now = datetime.now()
    session_id = f"sess-{now.strftime('%Y%m%d%H%M%S%f')}"
    session = Session(id=session_id, created_at=now, updated_at=now)
    with _DB_LOCK, _connect() as conn:
        conn.execute(
            """
            INSERT INTO sessions (
                id, workspace, project, last_focus_id, last_focus_sequence_id,
                last_created_id, last_list, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                session.id,
                session.workspace,
                session.project,
                session.last_focus_id,
                session.last_focus_sequence_id,
                session.last_created_id,
                json.dumps(session.last_list, ensure_ascii=False),
                now.isoformat(),
                now.isoformat(),
            ),
        )
        conn.commit()
    return session


def get_session(id: str) -> Session | None:
    with _DB_LOCK, _connect() as conn:
        row = conn.execute("SELECT * FROM sessions WHERE id = ?", (id,)).fetchone()
    if row is None:
        return None
    return _row_to_session(row)


def update_session(session: Session) -> None:
    now = datetime.now().isoformat()
    with _DB_LOCK, _connect() as conn:
        conn.execute(
            """
            UPDATE sessions
            SET workspace = ?,
                project = ?,
                last_focus_id = ?,
                last_focus_sequence_id = ?,
                last_created_id = ?,
                last_list = ?,
                updated_at = ?
            WHERE id = ?
            """,
            (
                session.workspace,
                session.project,
                session.last_focus_id,
                session.last_focus_sequence_id,
                session.last_created_id,
                json.dumps(session.last_list, ensure_ascii=False),
                now,
                session.id,
            ),
        )
        if conn.total_changes == 0:
            conn.execute(
                """
                INSERT INTO sessions (
                    id, workspace, project, last_focus_id, last_focus_sequence_id,
                    last_created_id, last_list, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    session.id,
                    session.workspace,
                    session.project,
                    session.last_focus_id,
                    session.last_focus_sequence_id,
                    session.last_created_id,
                    json.dumps(session.last_list, ensure_ascii=False),
                    session.created_at.isoformat() if session.created_at else now,
                    now,
                ),
            )
        conn.commit()


def add_message(session_id: str, role: str, content: str, intent: str | None) -> None:
    created_at = datetime.now().isoformat()
    with _DB_LOCK, _connect() as conn:
        conn.execute(
            """
            INSERT INTO conversation_history (session_id, role, content, intent, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (session_id, role, content, intent, created_at),
        )
        conn.commit()


def get_history(session_id: str, limit: int) -> list[Message]:
    with _DB_LOCK, _connect() as conn:
        rows = conn.execute(
            """
            SELECT id, session_id, role, content, intent, created_at
            FROM conversation_history
            WHERE session_id = ?
            ORDER BY id DESC
            LIMIT ?
            """,
            (session_id, limit),
        ).fetchall()

    messages = [
        Message(
            id=row["id"],
            session_id=row["session_id"],
            role=row["role"],
            content=row["content"],
            intent=row["intent"],
            created_at=_parse_dt(row["created_at"]),
        )
        for row in rows
    ]
    messages.reverse()
    return messages
