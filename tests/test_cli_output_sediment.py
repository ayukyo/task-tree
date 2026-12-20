from __future__ import annotations

import json

from task_tree import TaskTree, __version__
from task_tree.cli import main


def _json(capsys) -> dict:
    return json.loads(capsys.readouterr().out)


def _seed_record_workspace(workspace, db_path) -> tuple[TaskTree, dict]:
    initialized = TaskTree.initialize(workspace, actor="owner", project_name="CLI Records")
    root_id = initialized["project"]["root_node_id"]
    tree = TaskTree.open(db_path, actor="owner")
    plan = tree.branch_add(root_id, title="Reading branch")
    leaf = tree.leaf_add(plan["id"], title="Evidence leaf")
    claim = tree.leaf_claim(leaf["id"])
    output = tree.output_add(
        leaf["id"],
        claim_id=claim["claim_id"],
        fence=claim["fence"],
        kind="finding",
        title="Complete finding",
        summary="First line of full summary.\n  Second line keeps its indentation.",
        ref="reports/finding.md",
    )
    active_sediment = tree.sediment_add(
        root_id,
        source_node_id=leaf["id"],
        source_output_id=output["id"],
        summary="Reusable conclusion.\nSecond line of the conclusion.",
    )
    empty_output = tree.output_add(
        leaf["id"],
        claim_id=claim["claim_id"],
        fence=claim["fence"],
        kind="note",
        title="Follow-up without prose",
    )
    tree.leaf_finish(
        leaf["id"],
        claim_id=claim["claim_id"],
        fence=claim["fence"],
        outcome="done",
    )
    archived_branch = tree.branch_add(root_id, title="Archived reading branch")
    archived_leaf = tree.leaf_add(archived_branch["id"], title="Archived evidence leaf")
    archived_claim = tree.leaf_claim(archived_leaf["id"])
    archived_output = tree.output_add(
        archived_leaf["id"],
        claim_id=archived_claim["claim_id"],
        fence=archived_claim["fence"],
        kind="report",
        title="Archived finding",
        summary="Archived summary body.",
        ref="reports/archived.md",
    )
    archived_sediment = tree.sediment_add(
        archived_branch["id"],
        source_node_id=archived_leaf["id"],
        source_output_id=archived_output["id"],
        summary="Conclusion recorded on an archived target.",
    )
    tree.leaf_finish(
        archived_leaf["id"],
        claim_id=archived_claim["claim_id"],
        fence=archived_claim["fence"],
        outcome="done",
    )
    tree.branch_archive(archived_branch["id"])
    return tree, {
        "root_id": root_id,
        "plan": plan,
        "leaf": leaf,
        "output": output,
        "empty_output": empty_output,
        "active_sediment": active_sediment,
        "archived_branch": archived_branch,
        "archived_leaf": archived_leaf,
        "archived_output": archived_output,
        "archived_sediment": archived_sediment,
    }


def test_output_and_sediment_json_mirror_getters_and_render_full_records(
    workspace, db_path, monkeypatch, capsys
):
    tree, data = _seed_record_workspace(workspace, db_path)
    try:
        before = tree.export_snapshot()["data"]
        output = data["output"]
        sediment = data["active_sediment"]

        assert main(["output", output["id"], str(workspace), "--json"]) == 0
        payload = _json(capsys)
        assert payload == {
            "command": "output",
            "version": __version__,
            "workspace": str(workspace.resolve()),
            "output": output,
        }
        assert "claim_id" not in payload["output"]
        assert "fence" not in payload["output"]

        assert main(["sediment", sediment["id"], str(workspace), "--json"]) == 0
        payload = _json(capsys)
        assert payload == {
            "command": "sediment",
            "version": __version__,
            "workspace": str(workspace.resolve()),
            "sediment": sediment,
        }
        assert payload["sediment"]["summary"] == sediment["summary"]
        assert payload["sediment"]["source_output_id"] == output["id"]

        monkeypatch.setenv("TASK_TREE_WORKSPACE", str(workspace))
        assert main(["output", output["id"]]) == 0
        captured = capsys.readouterr()
        assert captured.err == ""
        assert captured.out == (
            f"task-tree output {__version__}\n"
            f"Workspace: {workspace.resolve()}\n"
            f"Output: {output['id']}\n"
            f"Node: {output['node_id']}\n"
            "Kind: finding\n"
            "Title: Complete finding\n"
            f"Recorded by owner at {output['created_at']}\n"
            "Ref: reports/finding.md\n"
            "Summary:\n"
            "  First line of full summary.\n"
            "    Second line keeps its indentation.\n"
        )

        assert main(["output", data["empty_output"]["id"]]) == 0
        empty = capsys.readouterr()
        assert empty.err == ""
        assert "Ref: (none)\nSummary: (empty)\n" in empty.out
        assert empty.out.endswith("Summary: (empty)\n")

        assert main(["sediment", sediment["id"]]) == 0
        captured = capsys.readouterr()
        assert captured.err == ""
        assert captured.out == (
            f"task-tree sediment {__version__}\n"
            f"Workspace: {workspace.resolve()}\n"
            f"Sediment: {sediment['id']}\n"
            f"Target: {sediment['target_node_id']}\n"
            f"Source: {sediment['source_node_id']}\n"
            f"Source output: {output['id']}\n"
            "Source doc revision: (none)\n"
            f"Recorded by owner at {sediment['created_at']}\n"
            "Summary:\n"
            "  Reusable conclusion.\n"
            "  Second line of the conclusion.\n"
        )
        assert tree.export_snapshot()["data"] == before
    finally:
        tree.close()


def test_records_report_archives_missing_inputs_and_workspace(workspace, db_path, capsys):
    tree, data = _seed_record_workspace(workspace, db_path)
    tree.close()
    output_id = data["archived_output"]["id"]
    sediment_id = data["archived_sediment"]["id"]
    unknown = "00000000-0000-0000-0000-000000000000"

    for command, record_id, field, entity, owner in (
        ("output", output_id, "output_id", "output", data["archived_leaf"]["id"]),
        ("sediment", sediment_id, "sediment_id", "sediment", data["archived_branch"]["id"]),
    ):
        assert main([command, record_id, str(workspace), "--json"]) == 1
        archived = _json(capsys)
        assert archived["ok"] is False
        assert archived["error"]["code"] == "ARCHIVED"
        assert archived["error"]["details"] == {"node_id": owner}

        assert main([command, record_id, str(workspace), "--include-archived", "--json"]) == 0
        included = _json(capsys)
        assert included["command"] == command
        assert included[entity]["id"] == record_id
        assert included[entity]["summary"]

        assert main([command, unknown, str(workspace), "--json"]) == 1
        missing = _json(capsys)
        assert missing["ok"] is False
        assert missing["error"]["code"] == "NOT_FOUND"
        assert missing["error"]["details"] == {"entity": entity, "id": unknown}

        assert main([command, "not-an-id", str(workspace), "--json"]) == 1
        invalid = _json(capsys)
        assert invalid["ok"] is False
        assert invalid["error"]["code"] == "INVALID_ARGUMENT"
        assert invalid["error"]["details"] == {"field": field}

        empty = workspace.parent / f"missing-{command}-workspace"
        assert main([command, unknown, str(empty), "--json"]) == 1
        no_workspace = _json(capsys)
        assert no_workspace["ok"] is False
        assert no_workspace["error"]["code"] == "NOT_FOUND"
        assert not (empty / ".task-tree").exists()

    # The target remains readable when only the evidence's source leaf is archived.
    assert main(["sediment", data["active_sediment"]["id"], str(workspace), "--json"]) == 0
    active = _json(capsys)
    assert active["sediment"] == data["active_sediment"]
