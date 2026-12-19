from __future__ import annotations

import json

from task_tree import TaskTree
from task_tree.cli import main


def test_leaves_human_error_explains_repeated_status_syntax(workspace, capsys):
    TaskTree.initialize(workspace, actor="owner", project_name="Hints")

    assert main(["leaves", str(workspace), "--status", "open,in_progress"]) == 1
    captured = capsys.readouterr()

    assert captured.out == ""
    assert "error [INVALID_ARGUMENT]: status must be one of:" in captured.err
    assert (
        "hint: Pass one status per --status option, for example: "
        "--status open --status in_progress. Do not join statuses with commas." in captured.err
    )
    assert "Fix the arguments and retry." not in captured.err


def test_leaves_json_error_keeps_field_and_adds_status_hint(workspace, capsys):
    TaskTree.initialize(workspace, actor="owner", project_name="Hints")

    assert main(["leaves", str(workspace), "--status", "waiting", "--json"]) == 1
    captured = capsys.readouterr()
    payload = json.loads(captured.out)

    assert captured.err == ""
    assert payload["ok"] is False
    assert payload["error"]["code"] == "INVALID_ARGUMENT"
    assert payload["error"]["details"] == {"field": "status"}
    assert payload["error"]["hint"].startswith("Pass one status per --status option, for example:")


def test_search_comma_separated_types_hint_in_both_modes(workspace, capsys):
    TaskTree.initialize(workspace, actor="owner", project_name="Hints")
    arguments = ["search", "anything", str(workspace), "--type", "node,document"]

    assert main(arguments) == 1
    human = capsys.readouterr()
    assert human.out == ""
    assert (
        "hint: Pass one type per --type option, for example: "
        "--type node --type document. Do not join types with commas." in human.err
    )
    assert "Fix the arguments and retry." not in human.err

    assert main([*arguments, "--json"]) == 1
    machine = capsys.readouterr()
    payload = json.loads(machine.out)
    assert machine.err == ""
    assert payload["error"]["code"] == "INVALID_ARGUMENT"
    assert payload["error"]["details"] == {"field": "types"}
    assert "--type node --type document" in payload["error"]["hint"]


def test_human_domain_errors_show_generic_hint_without_claiming_specificity(workspace, capsys):
    TaskTree.initialize(workspace, actor="owner", project_name="Hints")

    assert main(["leaves", str(workspace), "--limit", "0"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == (
        "error [INVALID_ARGUMENT]: limit must be at least 1.\nhint: Fix the arguments and retry.\n"
    )


def test_history_keeps_free_text_tags_outside_enum_hints(workspace, capsys):
    TaskTree.initialize(workspace, actor="owner", project_name="Hints")

    result = main(["history", str(workspace), "--type", "leaf.claimed,sediment.created", "--json"])
    captured = capsys.readouterr()
    payload = json.loads(captured.out)

    assert result == 0
    assert captured.err == ""
    assert "error" not in payload
    assert payload["filters"]["types"] == ["leaf.claimed,sediment.created"]
    assert "Do not join" not in captured.out
