from __future__ import annotations

import json
import sys

from task_tree import TaskTree, __version__
from task_tree.cli import main


def _seed(workspace, db_path):
    initialized = TaskTree.initialize(workspace, actor="owner", project_name="CLI Excerpt")
    root_id = initialized["project"]["root_node_id"]
    with TaskTree.open(db_path, actor="owner") as tree:
        created = tree.doc_create(
            root_id,
            title="Release notes",
            content="title\nkeep\nold\nkeep again\nfooter\n",
        )
        document_id = created["document"]["id"]
        tree.doc_revise(
            document_id,
            base_revision=1,
            title="Release notes updated",
            content="title\nkeep\nnew\nkeep again\nfooter\n",
        )
        archived = tree.branch_add(root_id, title="Archived notes")
        archived_doc = tree.doc_create(archived["id"], title="Old", content="old\n")
        tree.branch_archive(archived["id"])
    return document_id, archived_doc["document"]["id"]


def test_cli_excerpt_json_and_human_output_share_the_bounded_domain_result(
    workspace, db_path, capsys, monkeypatch
):
    document_id, archived_document_id = _seed(workspace, db_path)
    monkeypatch.setenv("TASK_TREE_ACTOR", "cli-reader")
    args = [
        "excerpt",
        document_id,
        str(workspace),
        "--revision",
        "1",
        "--start-line",
        "2",
        "--max-lines",
        "2",
    ]
    assert main([*args, "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["command"] == "excerpt"
    assert payload["version"] == __version__
    assert payload["workspace"] == str(workspace.resolve())
    assert payload["document"]["id"] == document_id
    assert payload["revision"]["revision_no"] == 1
    assert "content" not in payload["revision"]
    assert payload["latest_revision"] == 2
    assert payload["is_latest"] is False
    assert payload["start_line"] == 2
    assert payload["end_line"] == 3
    assert payload["max_lines"] == 2
    assert payload["content"] == "keep\nold"
    assert payload["returned_lines"] == 2
    assert payload["total_lines"] == 5
    assert payload["omitted_lines"] == 3
    assert payload["has_more"] is True
    assert payload["next_start_line"] == 4

    assert main(args) == 0
    output = capsys.readouterr().out
    assert output.startswith(f"task-tree excerpt {__version__}\n")
    assert f"Workspace: {workspace.resolve()}" in output
    assert f"Document: {document_id}" in output
    assert "Latest revision: 2" in output
    assert "Revision: 1 of 2 (not latest)" in output
    assert "Lines: 2-3 shown of 5 (limit 2; 3 not in this window)" in output
    assert "Next window: --start-line 4" in output
    assert payload["content"] in output

    assert main([*args[:-1], "1", "--json"]) == 0
    tail = json.loads(capsys.readouterr().out)
    assert tail["start_line"] == 2
    assert tail["end_line"] == 2
    assert tail["content"] == "keep"
    assert tail["returned_lines"] == 1
    assert tail["omitted_lines"] == 4
    assert tail["has_more"] is True
    assert tail["next_start_line"] == 3

    assert (
        main(
            [
                "excerpt",
                document_id,
                str(workspace),
                "--start-line",
                "4",
                "--json",
            ]
        )
        == 0
    )
    end = json.loads(capsys.readouterr().out)
    assert end["revision"]["revision_no"] == 2
    assert end["is_latest"] is True
    assert end["content"] == "keep again\nfooter"
    assert end["has_more"] is False
    assert end["next_start_line"] is None
    assert end["max_lines"] == 80
    assert (
        main(
            [
                "excerpt",
                document_id,
                str(workspace),
                "--start-line",
                "4",
                "--max-lines",
                "2",
            ]
        )
        == 0
    )
    output = capsys.readouterr().out
    assert "Next window:" not in output

    archived_args = ["excerpt", archived_document_id, str(workspace), "--json"]
    assert main(archived_args) == 1
    error = json.loads(capsys.readouterr().out)
    assert error["error"]["code"] == "ARCHIVED"
    assert main([*archived_args, "--include-archived"]) == 0
    restored = json.loads(capsys.readouterr().out)
    assert restored["content"] == "old"
    assert restored["document"]["id"] == archived_document_id


def test_cli_excerpt_validation_errors_are_machine_readable(
    workspace, db_path, capsys, monkeypatch
):
    document_id, _ = _seed(workspace, db_path)
    monkeypatch.setenv("TASK_TREE_ACTOR", "cli-reader")
    with TaskTree.open(db_path, actor="owner") as owner:
        before = owner.export_snapshot()["data"]
    args = [
        "excerpt",
        document_id,
        str(workspace),
        "--start-line",
        "99",
        "--json",
    ]
    assert main(args) == 1
    error = json.loads(capsys.readouterr().out)
    assert error["ok"] is False
    assert error["error"]["code"] == "INVALID_ARGUMENT"
    assert error["error"]["details"]["field"] == "start_line"
    assert "content" not in error
    with TaskTree.open(db_path, actor="owner") as tree:
        assert tree.export_snapshot()["data"] == before

    monkeypatch.setattr(sys, "argv", ["task-tree", "excerpt", "--json"])
    try:
        main(["excerpt", "--json"])
    except SystemExit as exc:
        assert exc.code == 2
    else:
        raise AssertionError("a missing document id should be rejected by argparse")
    error = json.loads(capsys.readouterr().out)
    assert error["ok"] is False
    assert error["error"]["code"] == "INVALID_ARGUMENT"
