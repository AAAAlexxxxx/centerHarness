"""SQLite session inventory for the single-node Python control plane."""

from __future__ import annotations

import json
import sqlite3
import threading
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class SessionRecord:
    id: str
    repository: str
    revision: str
    resolved_commit: str
    mode: str
    environment: str
    status: str
    container: str
    url: str
    workspace: str
    mcp_servers: tuple[str, ...]
    skills: tuple[str, ...]
    created_at: str
    error: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class SessionStore:
    """Thread-safe persistent inventory; Docker remains authoritative for process state."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._connection = sqlite3.connect(self.path, check_same_thread=False)
        self._connection.row_factory = sqlite3.Row
        with self._connection:
            self._connection.execute(
                """
                CREATE TABLE IF NOT EXISTS sessions (
                    id TEXT PRIMARY KEY,
                    repository TEXT NOT NULL,
                    revision TEXT NOT NULL,
                    resolved_commit TEXT NOT NULL,
                    mode TEXT NOT NULL,
                    environment TEXT NOT NULL,
                    status TEXT NOT NULL,
                    container TEXT NOT NULL,
                    url TEXT NOT NULL,
                    workspace TEXT NOT NULL,
                    mcp_servers TEXT NOT NULL,
                    skills TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    error TEXT NOT NULL
                )
                """
            )

    @staticmethod
    def _record(row: sqlite3.Row) -> SessionRecord:
        values = dict(row)
        values["mcp_servers"] = tuple(json.loads(values["mcp_servers"]))
        values["skills"] = tuple(json.loads(values["skills"]))
        return SessionRecord(**values)

    def insert(self, record: SessionRecord) -> None:
        values = record.to_dict()
        values["mcp_servers"] = json.dumps(values["mcp_servers"])
        values["skills"] = json.dumps(values["skills"])
        with self._lock, self._connection:
            self._connection.execute(
                """
                INSERT INTO sessions (
                    id, repository, revision, resolved_commit, mode, environment,
                    status, container, url, workspace, mcp_servers, skills, created_at, error
                ) VALUES (
                    :id, :repository, :revision, :resolved_commit, :mode, :environment,
                    :status, :container, :url, :workspace, :mcp_servers, :skills, :created_at, :error
                )
                """,
                values,
            )

    def update(self, session_id: str, **changes: str) -> None:
        allowed = {"resolved_commit", "status", "url", "error"}
        if not changes or not set(changes).issubset(allowed):
            raise ValueError("unsupported session update")
        assignments = ", ".join(f"{key} = ?" for key in changes)
        with self._lock, self._connection:
            cursor = self._connection.execute(
                f"UPDATE sessions SET {assignments} WHERE id = ?",  # noqa: S608 - keys are allowlisted above.
                [*changes.values(), session_id],
            )
            if cursor.rowcount != 1:
                raise KeyError(session_id)

    def get(self, session_id: str) -> SessionRecord | None:
        with self._lock:
            row = self._connection.execute("SELECT * FROM sessions WHERE id = ?", (session_id,)).fetchone()
        return None if row is None else self._record(row)

    def list(self) -> list[SessionRecord]:
        with self._lock:
            rows = self._connection.execute("SELECT * FROM sessions ORDER BY created_at DESC").fetchall()
        return [self._record(row) for row in rows]

    def close(self) -> None:
        """Close the underlying SQLite connection."""
        with self._lock:
            self._connection.close()
