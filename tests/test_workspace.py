from __future__ import annotations

import sqlite3

import pytest

from task_tree import ErrorCode, TaskTree, TaskTreeError
from task_tree.store import Database, workspace_db_path


def test_initialize_creates_database_trunk_and_event(workspace, clock):
    result = TaskTree.initialize(workspace, actor="alice", project_name="Alpha", clock=clock)

    assert result["already_initialized"] is False
    assert result["schema_version"] == 3
    assert result["project"]["name"] == "Alpha"
    db_path = workspace_db_path(workspace)
    assert db_path == workspace / ".task-tree" / "tree.db"
    assert db_path.is_file()
    assert sorted(p.name for p in workspace.iterdir()) == [".task-tree"]

    with TaskTree.open(db_path, actor="alice", clock=clock) as tree:
        overview = tree.tree_overview()
        assert overview["project"]["id"] == result["project"]["id"]
        assert overview["schema_version"] == 3
        assert len(overview["nodes"]) == 1
        trunk = overview["nodes"][0]
        assert trunk["id"] == result["project"]["root_node_id"]
        assert trunk["kind"] == "branch"
        assert trunk["parent_id"] is None
        assert trunk["depth"] == 0
        assert trunk["title"] == "Alpha"
        assert trunk["effective_status"] is None
        assert trunk["child_count"] == 0
        assert overview["leaf_status_counts"] == {
            "open": 0,
            "in_progress": 0,
            "blocked": 0,
            "done": 0,
            "dropped": 0,
        }

    with sqlite3.connect(db_path) as conn:
        event = conn.execute("SELECT type, actor, entity_type, entity_id FROM events").fetchone()
        assert event == (
            "project.initialized",
            "alice",
            "project",
            result["project"]["id"],
        )
        root = conn.execute(
            "SELECT project_id, parent_id, kind, title, brief, status, origin, promoted_at FROM nodes"
        ).fetchone()
        assert root == (
            result["project"]["id"],
            None,
            "branch",
            "Alpha",
            "",
            None,
            None,
            None,
        )


def test_initialize_is_idempotent_and_does_not_reset_data(workspace, clock):
    first = TaskTree.initialize(workspace, actor="alice", project_name="Alpha", clock=clock)
    with TaskTree.open(workspace_db_path(workspace), actor="alice", clock=clock) as tree:
        branch = tree.branch_add(first["project"]["root_node_id"], title="Kept")
        clock.advance(minutes=5)
        second = TaskTree.initialize(workspace, actor="bob", project_name="Different", clock=clock)

    assert second["already_initialized"] is True
    assert second["project"] == first["project"]
    assert second["schema_version"] == 3
    with sqlite3.connect(workspace_db_path(workspace)) as conn:
        assert conn.execute("SELECT COUNT(*) FROM projects").fetchone()[0] == 1
        assert conn.execute("SELECT COUNT(*) FROM nodes").fetchone()[0] == 2
        assert (
            conn.execute(
                "SELECT COUNT(*) FROM events WHERE type = 'project.initialized'"
            ).fetchone()[0]
            == 1
        )
        assert (
            conn.execute("SELECT title FROM nodes WHERE id = ?", (branch["id"],)).fetchone()[0]
            == "Kept"
        )


def test_initialize_closes_its_database_connection(workspace, clock):
    TaskTree.initialize(workspace, actor="alice", project_name="Alpha", clock=clock)
    db_path = workspace_db_path(workspace)
    renamed = db_path.with_name("renamed.db")

    # On Windows an open sqlite connection keeps the database file locked, so a
    # successful rename proves initialize released the connection before returning.
    db_path.replace(renamed)

    assert renamed.is_file()
    assert not db_path.exists()


def test_initialize_derives_project_name_and_resolves_relative_path(tmp_path, monkeypatch, clock):
    target = tmp_path / "My Project"
    target.mkdir()
    monkeypatch.chdir(target)
    result = TaskTree.initialize(".", actor="owner", clock=clock)
    assert result["project"]["name"] == "My Project"
    assert (target / ".task-tree" / "tree.db").is_file()


def test_open_uninitialized_database_is_not_found(tmp_path, clock):
    db_path = tmp_path / "empty.db"
    with pytest.raises(TaskTreeError) as caught:
        TaskTree.open(db_path, actor="owner", clock=clock)
    assert caught.value.code == ErrorCode.NOT_FOUND
    # Opening a brand-new database may migrate it, but must not invent a project.
    with sqlite3.connect(db_path) as conn:
        assert conn.execute("SELECT COUNT(*) FROM projects").fetchone()[0] == 0


def test_open_existing_workspace_survives_new_process_style_reopen(workspace, clock):
    init = TaskTree.initialize(workspace, actor="alice", project_name="Alpha", clock=clock)
    db_path = workspace_db_path(workspace)
    writer = TaskTree.open(db_path, actor="alice", clock=clock)
    branch = writer.branch_add(init["project"]["root_node_id"], title="Persisted")
    writer.close()

    reader = TaskTree.open(db_path, actor="bob", clock=clock)
    try:
        node = reader.node_get(branch["id"])["node"]
        assert node["title"] == "Persisted"
        assert node["created_by"] == "alice"
        assert reader.tree_overview()["total_visible_nodes"] == 2
    finally:
        reader.close()


def test_refuses_schema_newer_than_binary(db_path, tree, workspace, clock):
    tree.close()
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            "INSERT INTO schema_migrations(version, name, applied_at) VALUES (999, 'future', '2026-01-01T00:00:00.000Z')"
        )
    with pytest.raises(TaskTreeError) as caught:
        TaskTree.open(db_path, actor="owner", clock=clock)
    assert caught.value.code == ErrorCode.SCHEMA_TOO_NEW
    assert caught.value.details == {"database_version": 999, "supported_version": 3}


def test_database_migration_from_v1_to_current(tmp_path):
    db_dir = tmp_path / "legacy" / ".task-tree"
    db_dir.mkdir(parents=True)
    path = db_dir / "tree.db"
    db = Database(path)
    try:
        assert db.migrate(target_version=1) == 1
        assert db.schema_version() == 1
        trigger_count = db.conn.execute(
            "SELECT COUNT(*) FROM sqlite_master WHERE type = 'trigger'"
        ).fetchone()[0]
        assert trigger_count == 0
    finally:
        db.close()

    reopened = Database.open(path, now="2026-01-01T00:00:00.000Z")
    try:
        assert reopened.schema_version() == 3
        triggers = reopened.conn.execute(
            "SELECT COUNT(*) FROM sqlite_master WHERE type = 'trigger'"
        ).fetchone()[0]
        assert triggers == 30
        versions = [
            row[0]
            for row in reopened.conn.execute(
                "SELECT version FROM schema_migrations ORDER BY version"
            )
        ]
        assert versions == [1, 2, 3]
    finally:
        reopened.close()


def test_initialize_upgrades_v1_workspace_and_creates_project(tmp_path, clock):
    workspace = tmp_path / "legacy-workspace"
    db_dir = workspace / ".task-tree"
    db_dir.mkdir(parents=True)
    path = db_dir / "tree.db"
    legacy = Database(path)
    legacy.migrate(target_version=1)
    legacy.close()

    result = TaskTree.initialize(workspace, actor="owner", project_name="Upgraded", clock=clock)
    assert result["schema_version"] == 3
    assert result["already_initialized"] is False
    with TaskTree.open(path, actor="owner", clock=clock) as tree:
        assert tree.tree_overview()["project"]["name"] == "Upgraded"


@pytest.mark.parametrize(
    ("kwargs", "field"),
    [
        ({"actor": ""}, "actor"),
        ({"actor": "   "}, "actor"),
        ({"actor": "a" * 129}, "actor"),
        ({"project_name": ""}, "project_name"),
        ({"project_name": "x" * 201}, "project_name"),
        ({"busy_timeout_ms": True}, "busy_timeout_ms"),
        ({"busy_timeout_ms": -1}, "busy_timeout_ms"),
    ],
)
def test_initialize_validates_arguments_before_touching_workspace(workspace, kwargs, field, clock):
    params = {"actor": "owner", "clock": clock}
    params.update(kwargs)
    with pytest.raises(TaskTreeError) as caught:
        TaskTree.initialize(workspace, **params)
    assert caught.value.code == ErrorCode.INVALID_ARGUMENT
    assert caught.value.details["field"] == field
    assert not workspace.exists()


def test_initialize_rejects_file_as_workspace(tmp_path, clock):
    target = tmp_path / "not-a-directory"
    target.write_text("x", encoding="utf-8")
    with pytest.raises(TaskTreeError) as caught:
        TaskTree.initialize(target, actor="owner", clock=clock)
    assert caught.value.code == ErrorCode.INVALID_ARGUMENT
    assert caught.value.details["field"] == "workspace"


def test_mapping_cursor_edge_cases_invalid(tree):
    for bad in ("", "not-base64!!!", "e30", "eyJvZmZzZXQiOiAtMX0=", "W117XQ=="):
        with pytest.raises(TaskTreeError) as caught:
            tree.tree_overview(cursor=bad)
        assert caught.value.code == ErrorCode.INVALID_ARGUMENT
        assert caught.value.details["field"] == "cursor"
