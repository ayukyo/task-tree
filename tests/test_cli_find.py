from __future__ import annotations

import json
import sys

from task_tree import TaskTree, __version__
from task_tree.cli import main


def _seed(workspace, db_path):
    initialized = TaskTree.initialize(workspace, actor="owner", project_name="CLI Find")
    root_id = initialized["project"]["root_node_id"]
    with TaskTree.open(db_path, actor="owner") as tree:
        created = tree.doc_create(
            root_id,
            title="Release notes",
            content="Intro\nKeep ALPHA here\nplain\nAnother alpha line\nALPHA final\n",
        )
        document_id = created["document"]["id"]
        tree.doc_revise(
            document_id,
            base_revision=1,
            title="Release notes updated",
            content="alpha latest\nsame\n",
        )
        archived = tree.branch_add(root_id, title="Archived notes")
        archived_doc = tree.doc_create(archived["id"], title="Old", content="old\nalpha archived\n")
        tree.branch_archive(archived["id"])
    return document_id, archived_doc["document"]["id"]


def test_cli_find_json_and_human_output_share_bounded_domain_result(
    workspace, db_path, capsys, monkeypatch
):
    document_id, archived_document_id = _seed(workspace, db_path)
    monkeypatch.setenv("TASK_TREE_ACTOR", "cli-reader")
    args = [
        "find",
        document_id,
        "  alpha  ",
        str(workspace),
        "--revision",
        "1",
        "--start-line",
        "1",
        "--limit",
        "2",
    ]
    assert main([*args, "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["command"] == "find"
    assert payload["version"] == __version__
    assert payload["workspace"] == str(workspace.resolve())
    assert payload["document"]["id"] == document_id
    assert payload["revision"]["revision_no"] == 1
    assert "content" not in payload["revision"]
    assert payload["latest_revision"] == 2
    assert payload["is_latest"] is False
    assert payload["query"] == "alpha"
    assert payload["start_line"] == 1
    assert payload["limit"] == 2
    assert payload["context_lines"] == 0
    assert payload["total_lines"] == 5
    assert payload["total_matches"] == 3
    assert payload["matches"] == [
        {
            "line_no": 2,
            "snippet": "Keep ALPHA here",
            "context_before": [],
            "context_after": [],
        },
        {
            "line_no": 4,
            "snippet": "Another alpha line",
            "context_before": [],
            "context_after": [],
        },
    ]
    assert payload["returned_matches"] == 2
    assert payload["omitted_matches"] == 1
    assert payload["has_more"] is True
    assert payload["next_start_line"] == 5

    assert main(args) == 0
    output = capsys.readouterr().out
    assert output.startswith(f"task-tree find {__version__}\n")
    assert f"Workspace: {workspace.resolve()}" in output
    assert f"Document: {document_id}" in output
    assert "Latest revision: 2" in output
    assert "Revision: 1 of 2 (not latest)" in output
    assert "Query: alpha" in output
    assert "Matches: 2 shown of 3 from line 1 (limit 2; 1 omitted)" in output
    assert "Context preview:" not in output
    assert "  2: Keep ALPHA here" in output
    assert "  4: Another alpha line" in output
    assert "Next page: --start-line 5 --revision 1" in output
    assert "ALPHA final" not in output

    tail_args = [
        "find",
        document_id,
        "alpha",
        str(workspace),
        "--revision",
        "1",
        "--start-line",
        "5",
        "--limit",
        "2",
    ]
    assert main([*tail_args, "--json"]) == 0
    tail = json.loads(capsys.readouterr().out)
    assert tail["query"] == "alpha"
    assert tail["matches"] == [
        {
            "line_no": 5,
            "snippet": "ALPHA final",
            "context_before": [],
            "context_after": [],
        }
    ]
    assert tail["returned_matches"] == 1
    assert tail["total_matches"] == 1
    assert tail["omitted_matches"] == 0
    assert tail["has_more"] is False
    assert tail["next_start_line"] is None

    assert main(["find", document_id, "alpha", str(workspace), "--json"]) == 0
    latest = json.loads(capsys.readouterr().out)
    assert latest["revision"]["revision_no"] == 2
    assert latest["is_latest"] is True
    assert latest["matches"] == [
        {
            "line_no": 1,
            "snippet": "alpha latest",
            "context_before": [],
            "context_after": [],
        }
    ]
    assert latest["has_more"] is False
    assert latest["limit"] == 20

    assert main(["find", document_id, "absent", str(workspace)]) == 0
    output = capsys.readouterr().out
    assert "Matches: none" in output
    assert "zero matching lines" in output
    assert "Next page:" not in output

    archived_args = ["find", archived_document_id, "alpha", str(workspace), "--json"]
    assert main(archived_args) == 1
    error = json.loads(capsys.readouterr().out)
    assert error["error"]["code"] == "ARCHIVED"
    assert main([*archived_args, "--include-archived"]) == 0
    restored = json.loads(capsys.readouterr().out)
    assert restored["matches"] == [
        {
            "line_no": 2,
            "snippet": "alpha archived",
            "context_before": [],
            "context_after": [],
        }
    ]
    assert restored["document"]["id"] == archived_document_id


def test_cli_find_validation_errors_are_machine_readable(workspace, db_path, capsys, monkeypatch):
    document_id, _ = _seed(workspace, db_path)
    monkeypatch.setenv("TASK_TREE_ACTOR", "cli-reader")
    with TaskTree.open(db_path, actor="owner") as owner:
        before = owner.export_snapshot()["data"]
    args = [
        "find",
        document_id,
        "alpha",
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
    assert "matches" not in error
    with TaskTree.open(db_path, actor="owner") as tree:
        assert tree.export_snapshot()["data"] == before

    assert main(["find", document_id, "alpha", str(workspace), "--limit", "0", "--json"]) == 1
    error = json.loads(capsys.readouterr().out)
    assert error["error"]["details"]["field"] == "limit"

    assert main(["find", document_id, "alpha", str(workspace), "--context", "6", "--json"]) == 1
    error = json.loads(capsys.readouterr().out)
    assert error["error"]["details"]["field"] == "context_lines"

    monkeypatch.setattr(sys, "argv", ["task-tree", "find", "--json"])
    try:
        main(["find", "--json"])
    except SystemExit as exc:
        assert exc.code == 2
    else:
        raise AssertionError("a missing document id and query should be rejected by argparse")
    error = json.loads(capsys.readouterr().out)
    assert error["ok"] is False
    assert error["error"]["code"] == "INVALID_ARGUMENT"


def test_cli_find_context_previews_are_optional_and_do_not_change_paging(
    workspace, db_path, capsys, monkeypatch
):
    document_id, _ = _seed(workspace, db_path)
    monkeypatch.setenv("TASK_TREE_ACTOR", "cli-context-reader")
    args = [
        "find",
        document_id,
        "alpha",
        str(workspace),
        "--revision",
        "1",
        "--limit",
        "2",
        "--context",
        "1",
    ]
    assert main([*args, "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["context_lines"] == 1
    assert payload["total_matches"] == 3
    assert payload["returned_matches"] == 2
    assert payload["omitted_matches"] == 1
    assert payload["next_start_line"] == 5
    assert payload["matches"] == [
        {
            "line_no": 2,
            "snippet": "Keep ALPHA here",
            "context_before": [{"line_no": 1, "snippet": "Intro"}],
            "context_after": [{"line_no": 3, "snippet": "plain"}],
        },
        {
            "line_no": 4,
            "snippet": "Another alpha line",
            "context_before": [{"line_no": 3, "snippet": "plain"}],
            "context_after": [{"line_no": 5, "snippet": "ALPHA final"}],
        },
    ]

    assert main(args) == 0
    output = capsys.readouterr().out
    assert "Context preview: 1 line before and after each shown match" in output
    assert "    1 (before): Intro" in output
    assert "  2: Keep ALPHA here" in output
    assert "    3 (after): plain" in output
    assert "    3 (before): plain" in output
    assert "  4: Another alpha line" in output
    assert "    5 (after): ALPHA final" in output
    assert "Next page: --start-line 5 --revision 1" in output
