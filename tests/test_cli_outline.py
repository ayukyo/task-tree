from __future__ import annotations

import json

from task_tree import TaskTree, __version__
from task_tree.cli import main


def _seed(workspace, db_path):
    initialized = TaskTree.initialize(workspace, actor="owner", project_name="CLI Outline")
    root_id = initialized["project"]["root_node_id"]
    with TaskTree.open(db_path, actor="owner") as tree:
        created = tree.doc_create(
            root_id,
            title="Guide",
            content="# Guide\n\n## Scope\nbody only\n```\n# hidden\n```\n### Detail ###\nSetext guide\n---\n",
        )
        document_id = created["document"]["id"]
        tree.doc_revise(document_id, base_revision=1, title="Latest", content="# Latest\n")
        archived = tree.branch_add(root_id, title="Archived outline")
        archived_doc = tree.doc_create(
            archived["id"], title="Old", content="# Old heading\n## Kept\n"
        )
        tree.branch_archive(archived["id"])
    return document_id, archived_doc["document"]["id"]


def test_cli_outline_json_and_human_output_preserve_bounds_and_revision(
    workspace, db_path, capsys, monkeypatch
):
    document_id, _ = _seed(workspace, db_path)
    monkeypatch.setenv("TASK_TREE_ACTOR", "cli-outline-reader")
    args = [
        "outline",
        document_id,
        str(workspace),
        "--revision",
        "1",
        "--limit",
        "1",
    ]
    assert main([*args, "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["command"] == "outline"
    assert payload["version"] == __version__
    assert payload["workspace"] == str(workspace.resolve())
    assert payload["document"]["id"] == document_id
    assert payload["revision"]["revision_no"] == 1
    assert "content" not in payload["revision"]
    assert payload["latest_revision"] == 2
    assert payload["is_latest"] is False
    assert payload["start_line"] == 1
    assert payload["limit"] == 1
    assert payload["min_level"] == 1
    assert payload["max_level"] == 6
    assert payload["headings"] == [
        {"line_no": 1, "level": 1, "title": "Guide", "parent_line_no": None, "section_end_line": 10}
    ]
    assert payload["total_lines"] == 10
    assert payload["total_headings"] == 4
    assert payload["returned_headings"] == 1
    assert payload["omitted_headings"] == 3
    assert payload["has_more"] is True
    assert payload["next_start_line"] == 2

    assert main(args) == 0
    output = capsys.readouterr().out
    assert output.startswith(f"task-tree outline {__version__}\n")
    assert f"Workspace: {workspace.resolve()}" in output
    assert f"Document: {document_id}" in output
    assert "Latest revision: 2" in output
    assert "Revision: 1 of 2 (not latest)" in output
    assert "Headings: 1 shown of 4 from line 1 (limit 1; 3 omitted)" in output
    assert "  1 [H1] Guide (parent none; lines 1-10)" in output
    assert "Next page: --start-line 2 --revision 1 (same filters)" in output
    assert "body only" not in output
    assert "# hidden" not in output

    assert (
        main(
            [
                "outline",
                document_id,
                str(workspace),
                "--revision",
                "1",
                "--start-line",
                "2",
                "--limit",
                "3",
                "--json",
            ]
        )
        == 0
    )
    tail = json.loads(capsys.readouterr().out)
    assert tail["headings"] == [
        {"line_no": 3, "level": 2, "title": "Scope", "parent_line_no": 1, "section_end_line": 8},
        {"line_no": 8, "level": 3, "title": "Detail", "parent_line_no": 3, "section_end_line": 8},
        {
            "line_no": 9,
            "level": 2,
            "title": "Setext guide",
            "parent_line_no": 1,
            "section_end_line": 10,
        },
    ]
    assert tail["total_headings"] == 3
    assert tail["returned_headings"] == 3
    assert tail["omitted_headings"] == 0
    assert tail["has_more"] is False
    assert tail["next_start_line"] is None

    assert main(["outline", document_id, str(workspace), "--json"]) == 0
    latest = json.loads(capsys.readouterr().out)
    assert latest["revision"]["revision_no"] == 2
    assert latest["is_latest"] is True
    assert latest["headings"] == [
        {"line_no": 1, "level": 1, "title": "Latest", "parent_line_no": None, "section_end_line": 1}
    ]
    assert latest["limit"] == 20

    level_args = [
        "outline",
        document_id,
        str(workspace),
        "--revision",
        "1",
        "--min-level",
        "2",
        "--max-level",
        "2",
        "--limit",
        "1",
    ]
    assert main([*level_args, "--json"]) == 0
    levels = json.loads(capsys.readouterr().out)
    assert levels["min_level"] == 2
    assert levels["max_level"] == 2
    assert levels["headings"] == [
        {"line_no": 3, "level": 2, "title": "Scope", "parent_line_no": 1, "section_end_line": 8}
    ]
    assert levels["total_headings"] == 2
    assert levels["returned_headings"] == 1
    assert levels["omitted_headings"] == 1
    assert levels["has_more"] is True
    assert levels["next_start_line"] == 4

    assert main(level_args) == 0
    filtered_output = capsys.readouterr().out
    assert "Levels: H2-H2" in filtered_output
    assert "Headings: 1 shown of 2 from line 1 (limit 1; 1 omitted)" in filtered_output
    assert "  3 [H2] Scope (parent 1; lines 3-8)" in filtered_output
    assert (
        "Next page: --start-line 4 --revision 1 --min-level 2 --max-level 2 (same filters)"
        in filtered_output
    )


def test_cli_outline_empty_archived_and_invalid_arguments_are_machine_readable(
    workspace, db_path, capsys, monkeypatch
):
    document_id, archived_document_id = _seed(workspace, db_path)
    monkeypatch.setenv("TASK_TREE_ACTOR", "cli-outline-invalid")
    with TaskTree.open(db_path, actor="owner") as owner:
        owner.doc_revise(
            document_id,
            base_revision=2,
            title="Plain",
            content="No headings here.\nStill plain.\n",
        )
    plain = [
        "outline",
        document_id,
        str(workspace),
        "--revision",
        "3",
    ]
    assert main(plain) == 0
    output = capsys.readouterr().out
    assert "Headings: none (zero matching headings" in output
    assert "Next page:" not in output

    with TaskTree.open(db_path, actor="owner") as owner:
        before = owner.export_snapshot()["data"]
    for option, value, field in (
        ("--limit", "0", "limit"),
        ("--limit", "101", "limit"),
        ("--start-line", "0", "start_line"),
        ("--start-line", "99", "start_line"),
        ("--min-level", "0", "min_level"),
        ("--min-level", "7", "min_level"),
        ("--max-level", "0", "max_level"),
        ("--max-level", "7", "max_level"),
    ):
        assert main(["outline", document_id, str(workspace), option, value, "--json"]) == 1
        error = json.loads(capsys.readouterr().out)
        assert error["ok"] is False
        assert error["error"]["code"] == "INVALID_ARGUMENT"
        assert error["error"]["details"]["field"] == field
        assert "headings" not in error

    assert (
        main(
            [
                "outline",
                document_id,
                str(workspace),
                "--min-level",
                "4",
                "--max-level",
                "2",
                "--json",
            ]
        )
        == 1
    )
    inverted = json.loads(capsys.readouterr().out)
    assert inverted["error"]["code"] == "INVALID_ARGUMENT"
    assert inverted["error"]["details"]["field"] == "min_level"

    archived_args = ["outline", archived_document_id, str(workspace), "--json"]
    assert main(archived_args) == 1
    error = json.loads(capsys.readouterr().out)
    assert error["error"]["code"] == "ARCHIVED"
    assert main([*archived_args[:-1], "--include-archived", "--json"]) == 0
    restored = json.loads(capsys.readouterr().out)
    assert restored["headings"] == [
        {
            "line_no": 1,
            "level": 1,
            "title": "Old heading",
            "parent_line_no": None,
            "section_end_line": 2,
        },
        {"line_no": 2, "level": 2, "title": "Kept", "parent_line_no": 1, "section_end_line": 2},
    ]
    assert restored["document"]["id"] == archived_document_id
    with TaskTree.open(db_path, actor="owner") as owner:
        assert owner.export_snapshot()["data"] == before
