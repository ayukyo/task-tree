"""Read-only workspace diagnostics for humans and automation.

The doctor deliberately does not open the workspace through ``TaskTree`` or
``Database``: both auto-migrate older schemas and create a missing database.
It opens the existing SQLite file with ``mode=ro`` and ``query_only`` instead,
so a diagnostic never initializes, migrates, repairs or changes task state.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

from .limits import DEFAULT_BUSY_TIMEOUT_MS
from .store import SUPPORTED_SCHEMA_VERSION, workspace_db_path

STATUS_OK = "ok"
STATUS_WARNING = "warning"
STATUS_ERROR = "error"


def _check(
    checks: list[dict[str, Any]],
    check_id: str,
    status: str,
    message: str,
    *,
    details: dict[str, Any] | None = None,
    hint: str | None = None,
) -> None:
    item: dict[str, Any] = {"id": check_id, "status": status, "message": message}
    if details:
        item["details"] = details
    if hint:
        item["hint"] = hint
    checks.append(item)


def _finish(report: dict[str, Any], checks: list[dict[str, Any]]) -> dict[str, Any]:
    errors = sum(item["status"] == STATUS_ERROR for item in checks)
    warnings = sum(item["status"] == STATUS_WARNING for item in checks)
    passed = sum(item["status"] == STATUS_OK for item in checks)
    if errors:
        status = "unhealthy"
    elif warnings:
        status = "warning"
    else:
        status = "healthy"
    report.update(
        {
            "ok": errors == 0,
            "status": status,
            "checks": checks,
            "summary": {
                "passed": passed,
                "warnings": warnings,
                "errors": errors,
            },
        }
    )
    return report


def _schema_version(conn: sqlite3.Connection) -> int:
    has_table = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'schema_migrations'"
    ).fetchone()
    if has_table is None:
        return 0
    return int(
        conn.execute("SELECT COALESCE(MAX(version), 0) FROM schema_migrations").fetchone()[0]
    )


def _project_check(conn: sqlite3.Connection, checks: list[dict[str, Any]]) -> None:
    projects = conn.execute(
        "SELECT id, name, root_node_id, created_at FROM projects ORDER BY created_at, id"
    ).fetchall()
    if not projects:
        _check(
            checks,
            "project",
            STATUS_ERROR,
            "No task-tree project is initialized in this database.",
            hint="Run `task-tree init <workspace>` to initialize this directory.",
        )
        return
    if len(projects) != 1:
        _check(
            checks,
            "project",
            STATUS_ERROR,
            "The database contains more than one project row.",
            details={"project_count": len(projects)},
            hint="Preserve a copy with `task-tree export` and inspect it before repair.",
        )
        return
    project = projects[0]
    root = conn.execute(
        "SELECT id, parent_id, kind FROM nodes WHERE id = ?", (project["root_node_id"],)
    ).fetchone()
    if root is None:
        _check(
            checks,
            "project",
            STATUS_ERROR,
            "The project's trunk row is missing.",
            details={"project_id": project["id"], "root_node_id": project["root_node_id"]},
            hint="Preserve a copy with `task-tree export` and inspect it before repair.",
        )
        return
    if root["parent_id"] is not None or root["kind"] != "branch":
        _check(
            checks,
            "project",
            STATUS_ERROR,
            "The project's trunk is not a root branch.",
            details={
                "project_id": project["id"],
                "root_node_id": project["root_node_id"],
                "kind": root["kind"],
            },
            hint="Preserve a copy with `task-tree export` and inspect it before repair.",
        )
        return
    _check(
        checks,
        "project",
        STATUS_OK,
        f"Project '{project['name']}' has a valid root branch.",
        details={
            "project_id": project["id"],
            "name": project["name"],
            "root_node_id": project["root_node_id"],
        },
    )


def diagnose_workspace(
    workspace: str | Path, *, busy_timeout_ms: int = DEFAULT_BUSY_TIMEOUT_MS
) -> dict[str, Any]:
    """Inspect an existing workspace without initializing, migrating or writing it."""

    ws = Path(workspace).expanduser().resolve()
    db_path = workspace_db_path(ws).resolve()
    checks: list[dict[str, Any]] = []
    report: dict[str, Any] = {
        "workspace": str(ws),
        "database": str(db_path),
        "read_only": True,
        "supported_schema_version": SUPPORTED_SCHEMA_VERSION,
    }
    if not ws.exists():
        _check(
            checks,
            "workspace",
            STATUS_ERROR,
            "Workspace directory does not exist.",
            hint="Check the path, or run `task-tree init <workspace>` to create it.",
        )
        return _finish(report, checks)
    if not ws.is_dir():
        _check(checks, "workspace", STATUS_ERROR, "Workspace path is not a directory.")
        return _finish(report, checks)
    _check(checks, "workspace", STATUS_OK, "Workspace directory is accessible.")

    if not db_path.exists():
        _check(
            checks,
            "database",
            STATUS_ERROR,
            "No task-tree database exists in this workspace.",
            hint="Run `task-tree init <workspace>` to initialize this directory.",
        )
        return _finish(report, checks)
    if not db_path.is_file():
        _check(checks, "database", STATUS_ERROR, "The task-tree database path is not a file.")
        return _finish(report, checks)

    timeout_ms = int(busy_timeout_ms)
    conn: sqlite3.Connection | None = None
    try:
        sidecars = [
            db_path.with_name(f"{db_path.name}{suffix}") for suffix in ("-wal", "-shm", "-journal")
        ]
        # A normal read-only connection to a clean WAL-mode database creates
        # empty -wal/-shm files. Immutable mode avoids that filesystem side
        # effect for a quiescent workspace; an active WAL must be read through
        # SQLite's normal read-only path so its latest committed frames are used.
        mode = "mode=ro" if any(path.exists() for path in sidecars) else "mode=ro&immutable=1"
        conn = sqlite3.connect(
            f"{db_path.as_uri()}?{mode}",
            uri=True,
            timeout=max(timeout_ms, 0) / 1000.0,
            isolation_level=None,
        )
        conn.row_factory = sqlite3.Row
        conn.execute(f"PRAGMA busy_timeout = {max(timeout_ms, 0)}")
        conn.execute("PRAGMA query_only = ON")
        conn.execute("BEGIN")
    except sqlite3.Error as exc:
        if conn is not None:
            conn.close()
        message = str(exc).lower()
        if "locked" in message or "busy" in message:
            reason = "The task-tree database is busy or locked."
            hint = "Retry when another long-running write has finished."
        else:
            reason = "The task-tree database cannot be opened as a read-only SQLite file."
            hint = "Verify that the file is readable and is a task-tree database."
        _check(
            checks,
            "database",
            STATUS_ERROR,
            reason,
            details={"reason": message},
            hint=hint,
        )
        return _finish(report, checks)

    try:
        try:
            version = _schema_version(conn)
        except sqlite3.Error as exc:
            _check(
                checks,
                "database",
                STATUS_ERROR,
                "The file is not a readable task-tree SQLite database.",
                details={"reason": str(exc).lower()},
            )
            return _finish(report, checks)
        _check(checks, "database", STATUS_OK, "SQLite database is readable and opened read-only.")
        report["schema_version"] = version
        if version == 0:
            _check(
                checks,
                "schema",
                STATUS_ERROR,
                "The database has no task-tree schema.",
                details={
                    "database_version": version,
                    "supported_version": SUPPORTED_SCHEMA_VERSION,
                },
                hint="Point the doctor at the workspace containing `.task-tree/tree.db`, or initialize it.",
            )
        elif version < SUPPORTED_SCHEMA_VERSION:
            _check(
                checks,
                "schema",
                STATUS_WARNING,
                f"Database schema v{version} is older than supported v{SUPPORTED_SCHEMA_VERSION}.",
                details={
                    "database_version": version,
                    "supported_version": SUPPORTED_SCHEMA_VERSION,
                },
                hint="The next normal task-tree open will migrate it; doctor left it unchanged.",
            )
        elif version == SUPPORTED_SCHEMA_VERSION:
            _check(
                checks,
                "schema",
                STATUS_OK,
                f"Database schema v{version} matches this task-tree version.",
                details={
                    "database_version": version,
                    "supported_version": SUPPORTED_SCHEMA_VERSION,
                },
            )
        else:
            _check(
                checks,
                "schema",
                STATUS_ERROR,
                f"Database schema v{version} is newer than supported v{SUPPORTED_SCHEMA_VERSION}.",
                details={
                    "database_version": version,
                    "supported_version": SUPPORTED_SCHEMA_VERSION,
                },
                hint="Upgrade task-tree before opening this workspace; do not downgrade the database.",
            )

        try:
            integrity_rows = [row[0] for row in conn.execute("PRAGMA integrity_check").fetchall()]
            if integrity_rows == ["ok"]:
                _check(checks, "integrity", STATUS_OK, "SQLite integrity check passed.")
            else:
                _check(
                    checks,
                    "integrity",
                    STATUS_ERROR,
                    f"SQLite integrity check reported {len(integrity_rows)} problem(s).",
                    details={"problems": [str(item) for item in integrity_rows[:20]]},
                    hint="Preserve a copy with `task-tree export` before any repair and inspect the database.",
                )
        except sqlite3.Error as exc:
            _check(
                checks,
                "integrity",
                STATUS_ERROR,
                "SQLite integrity check could not complete.",
                details={"reason": str(exc).lower()},
                hint="Retry when the database is not locked; preserve a copy before repair.",
            )

        if version >= 1:
            try:
                violations = conn.execute("PRAGMA foreign_key_check").fetchall()
                if not violations:
                    _check(
                        checks, "foreign_keys", STATUS_OK, "No foreign key violations were found."
                    )
                else:
                    _check(
                        checks,
                        "foreign_keys",
                        STATUS_ERROR,
                        f"Foreign key check reported {len(violations)} violation(s).",
                        details={
                            "violations": [
                                {
                                    "table": row[0],
                                    "rowid": row[1],
                                    "parent": row[2],
                                    "foreign_key": row[3],
                                }
                                for row in violations[:20]
                            ]
                        },
                        hint="Preserve a copy with `task-tree export` and inspect it before repair.",
                    )
            except sqlite3.Error as exc:
                _check(
                    checks,
                    "foreign_keys",
                    STATUS_ERROR,
                    "Foreign key check could not complete.",
                    details={"reason": str(exc).lower()},
                )
            try:
                _project_check(conn, checks)
            except sqlite3.Error as exc:
                _check(
                    checks,
                    "project",
                    STATUS_ERROR,
                    "Project metadata could not be read.",
                    details={"reason": str(exc).lower()},
                )
            try:
                kind_rows = conn.execute(
                    "SELECT kind, COUNT(*) AS amount FROM nodes GROUP BY kind"
                ).fetchall()
                archived = conn.execute(
                    "SELECT COUNT(*) FROM nodes WHERE archived_at IS NOT NULL"
                ).fetchone()[0]
                report["counts"] = {
                    "branches": sum(row["amount"] for row in kind_rows if row["kind"] == "branch"),
                    "leaves": sum(row["amount"] for row in kind_rows if row["kind"] == "leaf"),
                    "archived": int(archived),
                }
            except sqlite3.Error:
                pass
        return _finish(report, checks)
    finally:
        if conn is not None:
            try:
                if conn.in_transaction:
                    conn.execute("ROLLBACK")
            except sqlite3.Error:
                pass
            conn.close()
