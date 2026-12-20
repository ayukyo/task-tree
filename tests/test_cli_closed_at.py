from __future__ import annotations

import json

from task_tree import TaskTree, __version__
from task_tree.cli import main


def _json(capsys) -> dict:
    return json.loads(capsys.readouterr().out)


def test_cli_leaves_and_show_expose_closed_at_in_json_and_human_output(
    workspace, db_path, clock, capsys
) -> None:
    initialized = TaskTree.initialize(
        workspace, actor="owner", project_name="Closed at CLI", clock=clock
    )
    root_id = initialized["project"]["root_node_id"]
    tree = TaskTree.open(db_path, actor="owner", clock=clock)
    try:
        branch = tree.branch_add(root_id, title="Delivery")
        open_leaf = tree.leaf_add(branch["id"], title="Open leaf")
        done_leaf = tree.leaf_add(branch["id"], title="Delivered leaf")
        claim = tree.leaf_claim(done_leaf["id"])
        clock.advance(seconds=90)
        finished = tree.leaf_finish(
            done_leaf["id"],
            claim_id=claim["claim_id"],
            fence=claim["fence"],
            outcome="done",
        )
    finally:
        tree.close()

    assert main(["leaves", str(workspace), "--status", "done", "--json"]) == 0
    payload = _json(capsys)
    assert payload["command"] == "leaves"
    assert payload["version"] == __version__
    assert [(item["id"], item["closed_at"]) for item in payload["leaves"]] == [
        (done_leaf["id"], finished["closed_at"])
    ]

    assert main(["show", done_leaf["id"], str(workspace), "--json"]) == 0
    shown = _json(capsys)
    assert shown["command"] == "show"
    assert shown["version"] == __version__
    assert shown["closed_at"] == finished["closed_at"]

    assert main(["leaves", str(workspace), "--status", "done"]) == 0
    leaves_output = capsys.readouterr()
    assert leaves_output.err == ""
    assert finished["closed_at"] in leaves_output.out
    assert "  closed: " in leaves_output.out

    assert main(["show", done_leaf["id"], str(workspace)]) == 0
    show_output = capsys.readouterr()
    assert show_output.err == ""
    assert f"Closed at: {finished['closed_at']}" in show_output.out

    assert main(["leaves", str(workspace), "--status", "open"]) == 0
    open_output = capsys.readouterr()
    assert open_leaf["id"] in open_output.out
    assert "  closed: " not in open_output.out

    assert main(["show", open_leaf["id"], str(workspace)]) == 0
    open_show = capsys.readouterr()
    assert "Closed at:" not in open_show.out
