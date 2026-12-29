"""SQLite database `REPORTS_DIR/reports.db`: report records (PRD 005d) and saved output schemas (PRD 011b).

Every function opens its own connection, because FastAPI runs the endpoints in several threads.
The journal mode stays SQLite's default: WAL is not dependable on Docker's shared folders.
"""

import os
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

from app.storage import FILE_MODE, reports_dir

DATABASE_NAME = "reports.db"

# `success` is a boolean (SQLite has no such type); the CHECK keeps it consistent with `status`.
CREATE_TABLE = """
CREATE TABLE IF NOT EXISTS reports (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    exa_request_id TEXT,
    title          TEXT NOT NULL,
    status         TEXT NOT NULL CHECK (status IN ('pending', 'done', 'failed')),
    success        INTEGER NOT NULL DEFAULT 0 CHECK (success = (status = 'done')),
    failure_reason TEXT,
    pdf_path       TEXT,
    request_json   TEXT NOT NULL,
    response_json  TEXT NOT NULL,
    created_at     TEXT NOT NULL
)
"""
# A deleted schema keeps its row, with `deleted_at` set. AUTOINCREMENT: an id is never used twice.
CREATE_SCHEMAS_TABLE = """
CREATE TABLE IF NOT EXISTS output_schemas (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    name             TEXT NOT NULL,
    description      TEXT NOT NULL,
    recommended_mode TEXT NOT NULL,
    schema_json      TEXT NOT NULL,
    created_at       TEXT NOT NULL,
    updated_at       TEXT,
    deleted_at       TEXT
)
"""
CREATE_INDEX = "CREATE INDEX IF NOT EXISTS idx_reports_exa_request_id ON reports (exa_request_id)"


def database_path() -> Path:
    return reports_dir() / DATABASE_NAME


@contextmanager
def _connect() -> Iterator[sqlite3.Connection]:
    """A connection that commits on success, rolls back on error, and is always closed."""
    connection = sqlite3.connect(database_path())
    connection.row_factory = sqlite3.Row
    try:
        with connection:
            yield connection
    finally:
        connection.close()


def _timestamp(moment: datetime) -> str:
    """ISO 8601 text of a time in UTC."""
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


def create_database() -> None:
    """Create the database, tables and index if missing. Existing records are kept.

    :raises RuntimeError: if the report repository or the database cannot be written.
    """
    path = database_path()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        if not path.exists():
            path.touch()
            path.chmod(FILE_MODE)
        # Checked explicitly: SQLite opens a read-only database without complaint until the first insert.
        for target in (path.parent, path):
            if not os.access(target, os.W_OK):
                raise PermissionError(f"no write access to {target}")
        with _connect() as connection:
            connection.execute(CREATE_TABLE)
            connection.execute(CREATE_INDEX)
            connection.execute(CREATE_SCHEMAS_TABLE)
    except (OSError, sqlite3.Error) as error:
        raise RuntimeError(
            f"cannot create or open {path}: {error}. Check REPORTS_DIR and its permissions (docker/README.md)"
        ) from error


def insert_report(
    exa_request_id: str | None, title: str, request_json: str, response_json: str, created_at: datetime
) -> int:
    """Add a `pending` record and return its id, the `report_id`.

    :param created_at: in UTC.
    """
    with _connect() as connection:
        cursor = connection.execute(
            "INSERT INTO reports (exa_request_id, title, status, request_json, response_json, created_at)"
            " VALUES (?, ?, 'pending', ?, ?, ?)",
            (exa_request_id, title, request_json, response_json, _timestamp(created_at)),
        )
        return cursor.lastrowid


def insert_failed_search(title: str, request_json: str, reason: str, created_at: datetime) -> int:
    """Add a `failed` record for a search that failed at Exa (PRD 007) and return its id.

    There is no response, so `response_json` is the JSON value `null`: this is how such records are told
    apart from failed reports.
    """
    with _connect() as connection:
        cursor = connection.execute(
            "INSERT INTO reports (title, status, failure_reason, request_json, response_json, created_at)"
            " VALUES (?, 'failed', ?, ?, 'null', ?)",
            (title, reason, request_json, _timestamp(created_at)),
        )
        return cursor.lastrowid


def mark_done(report_id: int, pdf_path: str) -> None:
    with _connect() as connection:
        connection.execute(
            "UPDATE reports SET status = 'done', success = 1, pdf_path = ? WHERE id = ?", (pdf_path, report_id)
        )


def mark_failed(report_id: int, reason: str) -> None:
    with _connect() as connection:
        connection.execute(
            "UPDATE reports SET status = 'failed', success = 0, failure_reason = ? WHERE id = ?",
            (reason, report_id),
        )


def get_report(report_id: int) -> sqlite3.Row | None:
    """The full record, or None if the id is unknown."""
    with _connect() as connection:
        return connection.execute("SELECT * FROM reports WHERE id = ?", (report_id,)).fetchone()


def find_reports(exa_request_id: str | None = None, limit: int | None = None) -> list[sqlite3.Row]:
    """Records newest first, with the query but without the large JSON columns.

    :param exa_request_id: only the reports of this search; None for all.
    :param limit: at most this many records; None for all.
    """
    where, values = ("", ()) if exa_request_id is None else (" WHERE exa_request_id = ?", (exa_request_id,))
    with _connect() as connection:
        return connection.execute(
            "SELECT id, exa_request_id, title, json_extract(request_json, '$.query') AS query,"
            " status, success, failure_reason, created_at"
            f" FROM reports{where} ORDER BY created_at DESC, id DESC LIMIT ?",
            (*values, -1 if limit is None else limit),  # SQLite: a negative limit means no limit
        ).fetchall()


# ---- output schemas (PRD 011b) ---------------------------------------------------------------
# A deleted schema is treated like an unknown one by every function here.


def insert_schema(
    name: str, description: str, recommended_mode: str, schema_json: str, created_at: datetime
) -> int:
    """Save an output schema and return its id."""
    with _connect() as connection:
        cursor = connection.execute(
            "INSERT INTO output_schemas (name, description, recommended_mode, schema_json, created_at)"
            " VALUES (?, ?, ?, ?, ?)",
            (name, description, recommended_mode, schema_json, _timestamp(created_at)),
        )
        return cursor.lastrowid


def find_schemas() -> list[sqlite3.Row]:
    """All saved schemas, newest first."""
    with _connect() as connection:
        return connection.execute(
            "SELECT * FROM output_schemas WHERE deleted_at IS NULL ORDER BY id DESC"
        ).fetchall()


def get_schema(schema_id: int) -> sqlite3.Row | None:
    """The saved schema, or None if the id is unknown."""
    with _connect() as connection:
        return connection.execute(
            "SELECT * FROM output_schemas WHERE id = ? AND deleted_at IS NULL", (schema_id,)
        ).fetchone()


def update_schema(
    schema_id: int, name: str, description: str, recommended_mode: str, schema_json: str, updated_at: datetime
) -> bool:
    """Replace the content of a saved schema; False if the id is unknown."""
    with _connect() as connection:
        cursor = connection.execute(
            "UPDATE output_schemas SET name = ?, description = ?, recommended_mode = ?, schema_json = ?,"
            " updated_at = ? WHERE id = ? AND deleted_at IS NULL",
            (name, description, recommended_mode, schema_json, _timestamp(updated_at), schema_id),
        )
        return cursor.rowcount == 1


def delete_schema(schema_id: int, deleted_at: datetime) -> bool:
    """Hide a saved schema but keep its row; False if the id is unknown."""
    with _connect() as connection:
        cursor = connection.execute(
            "UPDATE output_schemas SET deleted_at = ? WHERE id = ? AND deleted_at IS NULL",
            (_timestamp(deleted_at), schema_id),
        )
        return cursor.rowcount == 1
