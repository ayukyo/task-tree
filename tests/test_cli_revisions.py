from __future__ import annotations

import json

import pytest

from task_tree import TaskTree, __version__
from task_tree.cli import main
from task_tree.errors import ErrorCode, TaskTreeError


def _json(capsys) -> dict:
    return json.loads(capsys.readouterr().out)


def _seed_revision_workspace(workspace, db_path) -> tuple[TaskTree, dict]:
    initialized = TaskTree.initialize(workspace, actor="owner", project_name="CLI Revisions")
    root_id = initialized["project"]["root_node_id"]
    tree = TaskTree.open(db_path, actor="owner")
    branch = tree.branch_add(root_id, title="History branch")
    created = tree.doc_create(
        branch["id"],
        title="Team guide",
        content="BODY-ONE: original guidance",
        note="first note",
    )
    document_id = created["document"]["id"]
    rev2 = tree.doc_revise(
        document_id,
        base_revision=1,
        title="Team guide v2",
        content="BODY-TWO: clarified guidance",
        note="second note",
    )
    rev3 = tree.doc_revise(
        document_id,
        base_revision=2,
        title="Team guide v3",
        content="BODY-THREE: final guidance",
        note=None,
    )
    archived = tree.branch_add(root_id, title="Archived history branch")
    archived_doc = tree.doc_create(
        archived["id"],
        title="Archived guide",
        content="BODY-ARCHIVED: retained history",
    )
    tree.branch_archive(archived["id"])
    return tree, {
        "root_id": root_id,
        "branch": branch,
        "document_id": document_id,
        "revisions": [created["revision"], rev2["revision"], rev3["revision"]],
        "archived": archived,
        "archived_document_id": archived_doc["document"]["id"],
    }


def test_doc_revisions_lists_metadata_newest_first_and_paginates(workspace, db_path):
    tree, data = _seed_revision_workspace(workspace, db_path)
    try:
        before = tree.export_snapshot()["data"]
        document_id = data["document_id"]

        first = tree.doc_revisions(document_id, limit=2)
        assert first["document"]["id"] == document_id
        assert first["latest_revision"] == 3
        assert first["limit"] == 2
        assert first["next_before"] == 2
        assert [item["revision_no"] for item in first["revisions"]] == [3, 2]
        assert [item["id"] for item in first["revisions"]] == [
            data["revisions"][2]["id"],
            data["revisions"][1]["id"],
        ]
        assert all(
            set(item)
            == {"id", "revision_no", "title", "content_sha256", "note", "created_by", "created_at"}
            for item in first["revisions"]
        )
        assert first["revisions"][0]["title"] == "Team guide v3"
        assert first["revisions"][0]["note"] is None
        assert first["revisions"][1]["note"] == "second note"
        assert "BODY-" not in json.dumps(first)

        second = tree.doc_revisions(document_id, limit=2, before=first["next_before"])
        assert second["latest_revision"] == 3
        assert second["next_before"] is None
        assert [item["revision_no"] for item in second["revisions"]] == [1]
        assert second["revisions"][0]["id"] == data["revisions"][0]["id"]
        assert second["revisions"][0]["title"] == "Team guide"
        assert second["revisions"][0]["note"] == "first note"
        assert tree.doc_revisions(document_id, before=1)["revisions"] == []
        assert tree.export_snapshot()["data"] == before
    finally:
        tree.close()


def test_doc_revisions_archived_missing_and_invalid_arguments(workspace, db_path):
    tree, data = _seed_revision_workspace(workspace, db_path)
    try:
        with pytest.raises(TaskTreeError) as archived:
            tree.doc_revisions(data["archived_document_id"])
        assert archived.value.code == ErrorCode.ARCHIVED
        assert archived.value.details == {"node_id": data["archived"]["id"]}

        readable = tree.doc_revisions(data["archived_document_id"], include_archived=True)
        assert readable["document"]["id"] == data["archived_document_id"]
        assert readable["latest_revision"] == 1
        assert [item["revision_no"] for item in readable["revisions"]] == [1]
        assert "BODY-" not in json.dumps(readable)

        unknown = "00000000-0000-0000-0000-000000000000"
        with pytest.raises(TaskTreeError) as missing:
            tree.doc_revisions(unknown)
        assert missing.value.code == ErrorCode.NOT_FOUND
        assert missing.value.details == {"entity": "document", "id": unknown}

        for kwargs, field in (
            ({"limit": 0}, "limit"),
            ({"limit": 101}, "limit"),
            ({"before": 0}, "before"),
        ):
            with pytest.raises(TaskTreeError) as invalid:
                tree.doc_revisions(data["document_id"], **kwargs)
            assert invalid.value.code == ErrorCode.INVALID_ARGUMENT
            assert invalid.value.details == {"field": field}

        with pytest.raises(TaskTreeError) as bad_id:
            tree.doc_revisions("not-a-document")
        assert bad_id.value.code == ErrorCode.INVALID_ARGUMENT
        assert bad_id.value.details == {"field": "document_id"}
    finally:
        tree.close()


def test_revisions_cli_json_mirrors_page_and_exposes_no_content(workspace, db_path, capsys):
    tree, data = _seed_revision_workspace(workspace, db_path)
    try:
        before = tree.export_snapshot()["data"]
        document_id = data["document_id"]

        assert main(["revisions", document_id, str(workspace), "--limit", "2", "--json"]) == 0
        first = _json(capsys)
        assert first["command"] == "revisions"
        assert first["version"] == __version__
        assert first["workspace"] == str(workspace.resolve())
        assert first["document"] == tree.doc_revisions(document_id)["document"]
        assert first["latest_revision"] == 3
        assert first["limit"] == 2
        assert first["next_before"] == 2
        assert [item["revision_no"] for item in first["revisions"]] == [3, 2]
        assert all("content" not in item for item in first["revisions"])
        assert "BODY-" not in json.dumps(first)

        assert (
            main(
                [
                    "revisions",
                    document_id,
                    str(workspace),
                    "--limit",
                    "2",
                    "--before",
                    str(first["next_before"]),
                    "--json",
                ]
            )
            == 0
        )
        second = _json(capsys)
        assert second["latest_revision"] == 3
        assert second["next_before"] is None
        assert [item["revision_no"] for item in second["revisions"]] == [1]
        assert tree.export_snapshot()["data"] == before
    finally:
        tree.close()


def test_revisions_cli_human_output_errors_and_missing_workspace(
    workspace, db_path, monkeypatch, capsys
):
    tree, data = _seed_revision_workspace(workspace, db_path)
    tree.close()
    document_id = data["document_id"]
    monkeypatch.setenv("TASK_TREE_WORKSPACE", str(workspace))

    assert main(["revisions", document_id]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    output = captured.out
    assert output.splitlines()[0] == f"task-tree revisions {__version__}"
    assert f"Workspace: {workspace.resolve()}" in output
    assert f"Document: {document_id}" in output
    assert f"Node: {data['branch']['id']}" in output
    assert "Role: material" in output
    assert "Latest revision: 3" in output
    assert "Revisions: 3 shown (newest first, metadata only)" in output
    for item in data["revisions"]:
        assert f"Revision ID: {item['id']}" in output
        assert f"- r{item['revision_no']}: {item['title']}" in output
    assert "Content SHA-256:" in output
    assert "first note" in output
    assert "second note" in output
    assert "BODY-" not in output
    assert "Content:\n" not in output

    assert main(["revisions", document_id, "--limit", "2"]) == 0
    paged = capsys.readouterr().out
    assert "Revisions: 2 shown (newest first, metadata only)" in paged
    assert "Next page: --before 2" in paged
    assert "Next page: --before 2 (reuse the other options)" in paged
    assert "- r1: Team guide\n" not in paged

    assert main(["revisions", data["archived_document_id"], "--json"]) == 1
    archived = _json(capsys)
    assert archived["ok"] is False
    assert archived["error"]["code"] == "ARCHIVED"
    assert archived["error"]["details"] == {"node_id": data["archived"]["id"]}

    assert main(["revisions", data["archived_document_id"], "--include-archived"]) == 0
    assert "Latest revision: 1" in capsys.readouterr().out

    assert main(["revisions", "not-a-document"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "error [INVALID_ARGUMENT]" in captured.err

    empty = workspace.parent / "missing-revisions-workspace"
    assert main(["revisions", document_id, str(empty), "--json"]) == 1
    no_workspace = _json(capsys)
    assert no_workspace["ok"] is False
    assert no_workspace["error"]["code"] == "NOT_FOUND"
    assert not (empty / ".task-tree").exists()
    assert main(["revisions", document_id, str(empty)]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "error [NOT_FOUND]" in captured.err
    assert not (empty / ".task-tree").exists()
