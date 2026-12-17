from __future__ import annotations

import hashlib
import json
import sqlite3

from task_tree import TaskTree, __version__
from task_tree.cli import main
from task_tree.diagnostics import diagnose_workspace


def _check(report, check_id):
    matches = [item for item in report["checks"] if item["id"] == check_id]
    assert len(matches) == 1, report["checks"]
    return matches[0]


def _digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_doctor_human_healthy_workspace_is_read_only(initialized, workspace, db_path, capsys):
    before = _digest(db_path)
    entries = sorted(path.name for path in db_path.parent.iterdir())

    code = main(["doctor", str(workspace)])

    assert code == 0
    out = capsys.readouterr().out
    assert f"task-tree doctor {__version__}" in out
    assert "[ OK ] workspace:" in out
    assert "[ OK ] schema:" in out
    assert "[ OK ] project:" in out
    assert "Result: healthy (6 passed, 0 warnings, 0 errors)" in out
    assert _digest(db_path) == before
    assert sorted(path.name for path in db_path.parent.iterdir()) == entries


def test_doctor_json_reports_real_tree(initialized, workspace, db_path, tree, capsys):
    branch = tree.branch_add(initialized["project"]["root_node_id"], title="Guide")
    tree.leaf_add(branch["id"], title="Read the docs")

    assert main(["doctor", str(workspace), "--json"]) == 0
    report = json.loads(capsys.readouterr().out)

    assert report["command"] == "doctor"
    assert report["version"] == __version__
    assert report["ok"] is True
    assert report["status"] == "healthy"
    assert report["read_only"] is True
    assert report["schema_version"] == 3
    assert report["counts"] == {"branches": 2, "leaves": 1, "archived": 0}
    assert [item["id"] for item in report["checks"]] == [
        "workspace",
        "database",
        "schema",
        "integrity",
        "foreign_keys",
        "project",
    ]
    assert report["summary"] == {"passed": 6, "warnings": 0, "errors": 0}
    assert _check(report, "project")["details"]["name"] == "Test project"


def test_doctor_reports_missing_workspace_without_creating_it(tmp_path, capsys):
    missing = tmp_path / "missing"

    assert main(["doctor", str(missing), "--json"]) == 1
    report = json.loads(capsys.readouterr().out)

    assert report["ok"] is False
    assert report["status"] == "unhealthy"
    assert report["version"] == __version__
    assert report["checks"] == [report["checks"][0]]
    error = report["checks"][0]
    assert error["id"] == "workspace"
    assert error["status"] == "error"
    assert "init" in error["hint"]
    assert report["summary"] == {"passed": 0, "warnings": 0, "errors": 1}
    assert not missing.exists()


def test_doctor_does_not_initialize_an_empty_directory(tmp_path, capsys):
    empty = tmp_path / "empty"
    empty.mkdir()

    assert main(["doctor", str(empty)]) == 1
    out = capsys.readouterr().out

    assert "[ OK ] workspace:" in out
    assert "[ERR ] database: No task-tree database exists" in out
    assert "hint: Run `task-tree init <workspace>`" in out
    assert "Result: unhealthy (1 passed, 0 warnings, 1 errors)" in out
    assert list(empty.iterdir()) == []


def test_doctor_uses_environment_workspace_and_rejects_a_file(
    monkeypatch, initialized, workspace, tmp_path, capsys
):
    monkeypatch.setenv("TASK_TREE_WORKSPACE", str(workspace))
    assert main(["doctor", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["ok"] is True

    file_target = tmp_path / "not-a-directory"
    file_target.write_text("x", encoding="utf-8")
    report = diagnose_workspace(file_target)
    assert report["ok"] is False
    assert _check(report, "workspace")["status"] == "error"
    assert "not a directory" in _check(report, "workspace")["message"]


def test_doctor_warns_about_older_schema_without_migrating(initialized, workspace, db_path):
    with sqlite3.connect(db_path) as conn:
        conn.execute("DROP TRIGGER schema_migrations_no_delete")
        conn.execute("DELETE FROM schema_migrations WHERE version = 3")
    before = _digest(db_path)

    report = diagnose_workspace(workspace)

    assert report["ok"] is True
    assert report["status"] == "warning"
    assert report["schema_version"] == 2
    schema = _check(report, "schema")
    assert schema["status"] == "warning"
    assert schema["details"] == {"database_version": 2, "supported_version": 3}
    assert "left it unchanged" in schema["hint"]
    assert report["summary"] == {"passed": 5, "warnings": 1, "errors": 0}
    assert _digest(db_path) == before
    with sqlite3.connect(db_path) as conn:
        assert conn.execute("SELECT MAX(version) FROM schema_migrations").fetchone()[0] == 2


def test_doctor_reports_newer_schema_as_error(initialized, workspace, db_path):
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            "INSERT INTO schema_migrations(version, name, applied_at) "
            "VALUES (999, 'future', '2026-01-01T00:00:00.000Z')"
        )

    report = diagnose_workspace(workspace)

    assert report["ok"] is False
    assert report["status"] == "unhealthy"
    assert report["schema_version"] == 999
    schema = _check(report, "schema")
    assert schema["status"] == "error"
    assert schema["details"] == {"database_version": 999, "supported_version": 3}
    assert "Upgrade task-tree" in schema["hint"]
    with sqlite3.connect(db_path) as conn:
        assert conn.execute("SELECT MAX(version) FROM schema_migrations").fetchone()[0] == 999


def test_doctor_reports_corrupt_database_without_changing_it(tmp_path):
    workspace = tmp_path / "corrupt"
    db_path = workspace / ".task-tree" / "tree.db"
    db_path.parent.mkdir(parents=True)
    db_path.write_bytes(b"this is not a sqlite database")
    before = _digest(db_path)

    report = diagnose_workspace(workspace)

    assert report["ok"] is False
    assert report["status"] == "unhealthy"
    assert report["read_only"] is True
    assert [item["id"] for item in report["checks"]] == ["workspace", "database"]
    database = _check(report, "database")
    assert database["status"] == "error"
    assert "not a readable task-tree SQLite database" in database["message"]
    assert _digest(db_path) == before


def test_doctor_reports_valid_sqlite_without_task_tree_schema(tmp_path):
    workspace = tmp_path / "unrelated"
    db_path = workspace / ".task-tree" / "tree.db"
    db_path.parent.mkdir(parents=True)
    with sqlite3.connect(db_path) as conn:
        conn.execute("CREATE TABLE unrelated(value TEXT)")
    before = _digest(db_path)

    report = diagnose_workspace(workspace)

    assert report["ok"] is False
    assert report["status"] == "unhealthy"
    assert report["schema_version"] == 0
    schema = _check(report, "schema")
    assert schema["status"] == "error"
    assert "no task-tree schema" in schema["message"]
    assert [item["id"] for item in report["checks"]] == [
        "workspace",
        "database",
        "schema",
        "integrity",
    ]
    assert _check(report, "integrity")["status"] == "ok"
    assert _digest(db_path) == before


def test_doctor_reports_foreign_key_and_missing_trunk(initialized, workspace, db_path):
    with sqlite3.connect(db_path) as conn:
        conn.execute("PRAGMA foreign_keys = OFF")
        conn.execute("DROP TRIGGER nodes_no_delete")
        conn.execute("DELETE FROM nodes WHERE id = ?", (initialized["project"]["root_node_id"],))

    report = diagnose_workspace(workspace)

    assert report["ok"] is False
    assert report["status"] == "unhealthy"
    foreign_keys = _check(report, "foreign_keys")
    assert foreign_keys["status"] == "error"
    assert foreign_keys["details"]["violations"]
    assert _check(report, "project")["status"] == "error"
    assert "trunk row is missing" in _check(report, "project")["message"]


def test_doctor_reads_latest_committed_wal_data_without_writing(workspace, clock, db_path):
    initialized = TaskTree.initialize(workspace, actor="owner", project_name="Live", clock=clock)
    with TaskTree.open(db_path, actor="owner", clock=clock) as writer:
        writer.branch_add(initialized["project"]["root_node_id"], title="Not checkpointed")
        assert db_path.with_name("tree.db-wal").exists()
        before = _digest(db_path)

        report = diagnose_workspace(workspace)

        assert report["ok"] is True
        assert report["status"] == "healthy"
        assert report["counts"] == {"branches": 2, "leaves": 0, "archived": 0}
        assert _digest(db_path) == before
