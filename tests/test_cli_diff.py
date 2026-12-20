from __future__ import annotations

import json
import sys

from task_tree import TaskTree, __version__
from task_tree.cli import main


def _seed(workspace, db_path):
    initialized = TaskTree.initialize(workspace, actor="owner", project_name="CLI Diff")
    root_id = initialized["project"]["root_node_id"]
    with TaskTree.open(db_path, actor="owner") as tree:
        branch = tree.branch_add(root_id, title="Review branch")
        created = tree.doc_create(
            branch["id"],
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


def test_cli_diff_json_and_human_output_share_the_domain_result(
    workspace, db_path, capsys, monkeypatch
):
    document_id, _ = _seed(workspace, db_path)
    monkeypatch.setenv("TASK_TREE_ACTOR", "cli-reviewer")
    args = [
        "diff",
        document_id,
        str(workspace),
        "--from-revision",
        "1",
        "--to-revision",
        "2",
        "--context",
        "1",
    ]
    assert main([*args, "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["command"] == "diff"
    assert payload["version"] == __version__
    assert payload["workspace"] == str(workspace.resolve())
    assert payload["document"]["id"] == document_id
    assert payload["changed"] is True
    assert payload["truncated"] is False
    assert payload["diff"] == "\n".join(
        [
            "--- r1",
            "+++ r2",
            "@@ -2,3 +2,3 @@",
            " keep",
            "-old",
            "+new",
            " keep again",
        ]
    )

    assert main(args) == 0
    output = capsys.readouterr().out
    assert output.startswith(f"task-tree diff {__version__}\n")
    assert f"Workspace: {workspace.resolve()}" in output
    assert f"Document: {document_id}" in output
    assert "Latest revision: 2" in output
    assert "Comparing: r1 (" in output and "-> r2 (" in output
    assert "Changed: yes" in output
    assert "Context: 1; diff lines: 7 shown of 7 (limit 80)" in output
    assert payload["diff"] in output
    assert "Truncated:" not in output


def test_cli_diff_reports_bound_truncation_no_change_and_archived_gate(
    workspace, db_path, capsys, monkeypatch
):
    document_id, archived_document_id = _seed(workspace, db_path)
    monkeypatch.setenv("TASK_TREE_ACTOR", "cli-reviewer")
    base = ["diff", document_id, str(workspace), "--max-lines", "3"]
    assert main([*base, "--from-revision", "1", "--to-revision", "2", "--json"]) == 0
    clipped = json.loads(capsys.readouterr().out)
    assert clipped["returned_lines"] == 3
    assert clipped["omitted_lines"] == clipped["total_lines"] - 3
    assert clipped["truncated"] is True
    assert len(clipped["diff"].splitlines()) == 3
    assert main([*base, "--from-revision", "1", "--to-revision", "2"]) == 0
    output = capsys.readouterr().out
    assert f"Truncated: {clipped['omitted_lines']} diff lines omitted" in output

    assert (
        main(
            [
                "diff",
                document_id,
                str(workspace),
                "--from-revision",
                "2",
                "--to-revision",
                "2",
                "--json",
            ]
        )
        == 0
    )
    unchanged = json.loads(capsys.readouterr().out)
    assert unchanged["changed"] is False
    assert unchanged["diff"] == ""
    assert unchanged["total_lines"] == 0

    archived_args = [
        "diff",
        archived_document_id,
        str(workspace),
        "--from-revision",
        "1",
        "--to-revision",
        "1",
        "--json",
    ]
    assert main(archived_args) == 1
    error = json.loads(capsys.readouterr().out)
    assert error["error"]["code"] == "ARCHIVED"
    assert main([*archived_args, "--include-archived"]) == 0
    restored = json.loads(capsys.readouterr().out)
    assert restored["changed"] is False
    assert restored["document"]["id"] == archived_document_id


def test_argparse_errors_remain_machine_readable_and_do_not_touch_state(
    tmp_path, capsys, monkeypatch
):
    monkeypatch.setattr(sys, "argv", ["task-tree", "diff", "--json"])
    try:
        main(["diff", str(tmp_path / "missing"), "--json"])
    except SystemExit as exc:
        assert exc.code == 2
    else:  # required options are checked by argparse
        raise AssertionError("missing --from-revision/--to-revision should be rejected")
    error = json.loads(capsys.readouterr().out)
    assert error["ok"] is False
    assert error["error"]["code"] == "INVALID_ARGUMENT"
    assert not (tmp_path / "missing").exists()
