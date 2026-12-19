from __future__ import annotations

import json

from task_tree import TaskTree, __version__
from task_tree.cli import main


def _json(capsys) -> dict:
    return json.loads(capsys.readouterr().out)


def _seed_doc_workspace(workspace, db_path) -> tuple[TaskTree, dict]:
    initialized = TaskTree.initialize(workspace, actor="owner", project_name="CLI Doc")
    root_id = initialized["project"]["root_node_id"]
    tree = TaskTree.open(db_path, actor="owner")
    branch = tree.branch_add(root_id, title="Reading branch")
    created = tree.doc_create(
        branch["id"],
        title="Working guide",
        content="first revision body\nsecond line of the first revision",
        note="initial note",
    )
    revised = tree.doc_revise(
        created["document"]["id"],
        base_revision=1,
        title="Working guide (revised)",
        content="最新正文：保留空白  \n- item one\n- item two\n",
        note="revised note",
    )
    archived = tree.branch_add(root_id, title="Archived reading branch")
    archived_doc = tree.doc_create(
        archived["id"],
        title="Archived guide",
        content="archived body",
    )
    tree.branch_archive(archived["id"])
    return tree, {
        "root_id": root_id,
        "branch": branch,
        "document": created["document"],
        "first_revision": created["revision"],
        "second_revision": revised["revision"],
        "archived": archived,
        "archived_document": archived_doc["document"],
        "archived_revision": archived_doc["revision"],
    }


def test_doc_json_mirrors_doc_get_revisions_and_is_read_only(workspace, db_path, capsys):
    tree, data = _seed_doc_workspace(workspace, db_path)
    try:
        before = tree.export_snapshot()["data"]
        document_id = data["document"]["id"]

        assert main(["doc", document_id, str(workspace), "--json"]) == 0
        latest = _json(capsys)
        assert latest["command"] == "doc"
        assert latest["version"] == __version__
        assert latest["workspace"] == str(workspace.resolve())
        assert latest["document"] == data["document"]
        assert latest["revision"] == {
            **data["second_revision"],
            "content": "最新正文：保留空白  \n- item one\n- item two\n",
        }
        assert latest["latest_revision"] == 2
        assert latest["is_latest"] is True
        assert "first revision body" not in latest["revision"]["content"]

        assert main(["doc", document_id, str(workspace), "--revision", "1", "--json"]) == 0
        earlier = _json(capsys)
        assert earlier["document"] == data["document"]
        assert earlier["revision"] == {
            **data["first_revision"],
            "content": "first revision body\nsecond line of the first revision",
        }
        assert earlier["latest_revision"] == 2
        assert earlier["is_latest"] is False
        assert "最新正文" not in earlier["revision"]["content"]

        assert tree.export_snapshot()["data"] == before
    finally:
        tree.close()


def test_doc_reports_archives_missing_revisions_and_workspace(workspace, db_path, capsys):
    tree, data = _seed_doc_workspace(workspace, db_path)
    tree.close()
    document_id = data["document"]["id"]

    assert main(["doc", data["archived_document"]["id"], str(workspace), "--json"]) == 1
    archived_error = _json(capsys)
    assert archived_error["ok"] is False
    assert archived_error["error"]["code"] == "ARCHIVED"
    assert archived_error["error"]["details"] == {"node_id": data["archived"]["id"]}

    assert (
        main(
            [
                "doc",
                data["archived_document"]["id"],
                str(workspace),
                "--include-archived",
                "--json",
            ]
        )
        == 0
    )
    archived = _json(capsys)
    assert archived["document"]["id"] == data["archived_document"]["id"]
    assert archived["revision"]["content"] == "archived body"
    assert archived["is_latest"] is True

    unknown_id = "00000000-0000-0000-0000-000000000000"
    assert main(["doc", unknown_id, str(workspace), "--json"]) == 1
    missing = _json(capsys)
    assert missing["ok"] is False
    assert missing["error"]["code"] == "NOT_FOUND"
    assert missing["error"]["details"] == {"entity": "document", "id": unknown_id}

    assert main(["doc", "not-a-document", str(workspace), "--json"]) == 1
    invalid = _json(capsys)
    assert invalid["ok"] is False
    assert invalid["error"]["code"] == "INVALID_ARGUMENT"
    assert invalid["error"]["details"]["field"] == "document_id"

    assert main(["doc", document_id, str(workspace), "--revision", "99", "--json"]) == 1
    missing_revision = _json(capsys)
    assert missing_revision["ok"] is False
    assert missing_revision["error"]["code"] == "NOT_FOUND"
    assert missing_revision["error"]["details"] == {
        "entity": "document_revision",
        "document_id": document_id,
        "revision_no": 99,
    }

    assert main(["doc", document_id, str(workspace), "--revision", "0", "--json"]) == 1
    invalid_revision = _json(capsys)
    assert invalid_revision["ok"] is False
    assert invalid_revision["error"]["code"] == "INVALID_ARGUMENT"
    assert invalid_revision["error"]["details"]["field"] == "revision_no"

    empty = workspace.parent / "missing-doc-workspace"
    assert main(["doc", unknown_id, str(empty), "--json"]) == 1
    no_workspace = _json(capsys)
    assert no_workspace["ok"] is False
    assert no_workspace["error"]["code"] == "NOT_FOUND"
    assert not (empty / ".task-tree").exists()

    assert main(["doc", unknown_id, str(empty)]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "error [NOT_FOUND]" in captured.err
    assert not (empty / ".task-tree").exists()


def test_doc_human_output_and_workspace_environment(workspace, db_path, monkeypatch, capsys):
    tree, data = _seed_doc_workspace(workspace, db_path)
    tree.close()
    monkeypatch.setenv("TASK_TREE_WORKSPACE", str(workspace))
    document_id = data["document"]["id"]

    assert main(["doc", document_id]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    output = captured.out
    assert output.splitlines()[0] == f"task-tree doc {__version__}"
    assert f"Workspace: {workspace.resolve()}" in output
    assert f"Document: {document_id}" in output
    assert f"Node: {data['branch']['id']}" in output
    assert "Role: material" in output
    assert "Revision: 2 of 2 (latest)" in output
    assert f"Revision ID: {data['second_revision']['id']}" in output
    assert "Title: Working guide (revised)" in output
    assert f"Content SHA-256: {data['second_revision']['content_sha256']}" in output
    assert "Note:\n  revised note" in output
    content = output.split("Content:\n", 1)[1]
    assert content == "最新正文：保留空白  \n- item one\n- item two\n\n"
    assert "first revision body" not in output

    assert main(["doc", document_id, "--revision", "1"]) == 0
    earlier_output = capsys.readouterr().out
    assert "Revision: 1 of 2 (not latest)" in earlier_output
    assert "Title: Working guide" in earlier_output
    assert "Note:\n  initial note" in earlier_output
    assert earlier_output.endswith(
        "Content:\nfirst revision body\nsecond line of the first revision\n"
    )
    assert "最新正文" not in earlier_output


def test_revision_reads_by_immutable_id_in_json_and_human_output(
    workspace, db_path, monkeypatch, capsys
):
    tree, data = _seed_doc_workspace(workspace, db_path)
    before = tree.export_snapshot()["data"]
    tree.close()
    revision_id = data["first_revision"]["id"]

    assert main(["revision", revision_id, str(workspace), "--json"]) == 0
    payload = _json(capsys)
    assert payload["command"] == "revision"
    assert payload["version"] == __version__
    assert payload["workspace"] == str(workspace.resolve())
    assert payload["document"] == data["document"]
    assert payload["revision"] == {
        **data["first_revision"],
        "content": "first revision body\nsecond line of the first revision",
    }
    assert payload["latest_revision"] == 2
    assert payload["is_latest"] is False

    monkeypatch.setenv("TASK_TREE_WORKSPACE", str(workspace))
    assert main(["revision", revision_id]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    output = captured.out
    assert output.splitlines()[0] == f"task-tree revision {__version__}"
    assert f"Workspace: {workspace.resolve()}" in output
    assert f"Document: {data['document']['id']}" in output
    assert f"Node: {data['branch']['id']}" in output
    assert "Role: material" in output
    assert "Revision: 1 of 2 (not latest)" in output
    assert f"Revision ID: {revision_id}" in output
    assert "Title: Working guide" in output
    assert "Note:\n  initial note" in output
    assert output.endswith("Content:\nfirst revision body\nsecond line of the first revision\n")
    assert "最新正文" not in output

    reopened = TaskTree.open(db_path, actor="owner")
    try:
        assert reopened.export_snapshot()["data"] == before
    finally:
        reopened.close()


def test_revision_reports_archives_missing_ids_and_workspace(workspace, db_path, capsys):
    tree, data = _seed_doc_workspace(workspace, db_path)
    tree.close()
    archived = data["archived_revision"]["id"]

    assert main(["revision", archived, str(workspace), "--json"]) == 1
    archived_error = _json(capsys)
    assert archived_error["ok"] is False
    assert archived_error["error"]["code"] == "ARCHIVED"
    assert archived_error["error"]["details"] == {"node_id": data["archived"]["id"]}

    assert main(["revision", archived, str(workspace), "--include-archived", "--json"]) == 0
    included = _json(capsys)
    assert included["command"] == "revision"
    assert included["revision"]["content"] == "archived body"
    assert included["is_latest"] is True

    unknown = "00000000-0000-0000-0000-000000000000"
    assert main(["revision", unknown, str(workspace), "--json"]) == 1
    missing = _json(capsys)
    assert missing["ok"] is False
    assert missing["error"]["code"] == "NOT_FOUND"
    assert missing["error"]["details"] == {"entity": "document_revision", "id": unknown}

    assert main(["revision", "not-a-revision", str(workspace), "--json"]) == 1
    invalid = _json(capsys)
    assert invalid["ok"] is False
    assert invalid["error"]["code"] == "INVALID_ARGUMENT"
    assert invalid["error"]["details"]["field"] == "revision_id"

    empty = workspace.parent / "missing-revision-workspace"
    assert main(["revision", unknown, str(empty), "--json"]) == 1
    no_workspace = _json(capsys)
    assert no_workspace["ok"] is False
    assert no_workspace["error"]["code"] == "NOT_FOUND"
    assert not (empty / ".task-tree").exists()
