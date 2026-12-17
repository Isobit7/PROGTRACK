"""SQLite persistence for HR intervention workflows, manager notes, and saved views."""

from __future__ import annotations

import json
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

DEFAULT_DB_PATH = Path(__file__).resolve().parent.parent / "data" / "progtrack.db"

VALID_ACTION_STATUSES = (
    "Needs Review",
    "Scheduled",
    "In Progress",
    "Completed",
)


def get_db_path() -> Path:
    """Resolve active SQLite database path (supports PROGTRACK_DB_PATH override for tests)."""
    env_override = os.environ.get("PROGTRACK_DB_PATH")
    return Path(env_override) if env_override else DEFAULT_DB_PATH


def _connect(db_path: Path | None = None) -> sqlite3.Connection:
    target = db_path or get_db_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(target), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db(db_path: Path | None = None) -> None:
    """Create SQLite schema if missing."""
    with _connect(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS employee_actions (
                dataset_name TEXT NOT NULL,
                employee_id TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'Needs Review',
                owner TEXT NOT NULL DEFAULT '',
                notes TEXT NOT NULL DEFAULT '',
                updated_at TEXT NOT NULL,
                PRIMARY KEY (dataset_name, employee_id)
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS saved_views (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                page TEXT NOT NULL,
                filters_json TEXT NOT NULL,
                role_scope TEXT NOT NULL DEFAULT 'hr_leadership',
                created_at TEXT NOT NULL
            )
            """
        )
        conn.commit()


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def get_actions_map(dataset_name: str, db_path: Path | None = None) -> dict[str, dict[str, str]]:
    """Return persisted action workflow map keyed by string employee_id."""
    init_db(db_path)
    with _connect(db_path) as conn:
        rows = conn.execute(
            """
            SELECT employee_id, status, owner, notes, updated_at
            FROM employee_actions
            WHERE dataset_name = ?
            """,
            (dataset_name,),
        ).fetchall()
    return {
        str(r["employee_id"]): {
            "status": str(r["status"]),
            "owner": str(r["owner"]),
            "notes": str(r["notes"]),
            "updated_at": str(r["updated_at"]),
        }
        for r in rows
    }


def upsert_employee_action(
    dataset_name: str,
    employee_id: str | int,
    status: str,
    owner: str = "",
    notes: str = "",
    db_path: Path | None = None,
) -> dict[str, str]:
    """Insert or update an employee's intervention status, owner, and manager notes."""
    if status not in VALID_ACTION_STATUSES:
        raise ValueError(f"Unsupported status '{status}'. Expected one of {VALID_ACTION_STATUSES}.")
    init_db(db_path)
    now = _utc_now()
    emp_key = str(employee_id)
    with _connect(db_path) as conn:
        conn.execute(
            """
            INSERT INTO employee_actions (dataset_name, employee_id, status, owner, notes, updated_at)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(dataset_name, employee_id) DO UPDATE SET
                status = excluded.status,
                owner = excluded.owner,
                notes = excluded.notes,
                updated_at = excluded.updated_at
            """,
            (dataset_name, emp_key, status, owner.strip(), notes.strip(), now),
        )
        conn.commit()
    return {
        "dataset_name": dataset_name,
        "employee_id": emp_key,
        "status": status,
        "owner": owner.strip(),
        "notes": notes.strip(),
        "updated_at": now,
    }


def list_saved_views(db_path: Path | None = None) -> list[dict[str, Any]]:
    """Return all saved filter presets ordered newest first."""
    init_db(db_path)
    with _connect(db_path) as conn:
        rows = conn.execute(
            "SELECT id, name, page, filters_json, role_scope, created_at FROM saved_views ORDER BY id DESC"
        ).fetchall()
    result: list[dict[str, Any]] = []
    for r in rows:
        result.append(
            {
                "id": int(r["id"]),
                "name": str(r["name"]),
                "page": str(r["page"]),
                "filters": json.loads(r["filters_json"]),
                "role_scope": str(r["role_scope"]),
                "created_at": str(r["created_at"]),
            }
        )
    return result


def create_saved_view(
    name: str,
    page: str,
    filters: dict[str, Any],
    role_scope: str = "hr_leadership",
    db_path: Path | None = None,
) -> dict[str, Any]:
    """Persist a named filter view."""
    clean_name = name.strip()
    if not clean_name:
        raise ValueError("Saved view name cannot be empty.")
    init_db(db_path)
    now = _utc_now()
    with _connect(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO saved_views (name, page, filters_json, role_scope, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (clean_name, page, json.dumps(filters), role_scope, now),
        )
        conn.commit()
        view_id = int(cur.lastrowid)
    return {
        "id": view_id,
        "name": clean_name,
        "page": page,
        "filters": filters,
        "role_scope": role_scope,
        "created_at": now,
    }


def delete_saved_view(view_id: int, db_path: Path | None = None) -> bool:
    """Delete a saved view by ID."""
    init_db(db_path)
    with _connect(db_path) as conn:
        cur = conn.execute("DELETE FROM saved_views WHERE id = ?", (view_id,))
        conn.commit()
        return cur.rowcount > 0
