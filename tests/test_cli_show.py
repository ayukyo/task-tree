from __future__ import annotations

import json

from task_tree import TaskTree, __version__
from task_tree.cli import main


def _json(capsys) -> dict:
    return json.loads(capsys.readouterr().out)


def _seed_show_workspace(workspace, db_path) -> tuple[TaskTree, dict]:
    initialized = TaskTree.initialize(workspace, actor="owner", project_name="CLI Show")
    root_id = initialized["project"]["root_node_id"]
    tree = TaskTree.open(db_path, actor="owner")
    root_summary = tree.doc_create(
        root_id,
        title="CLI Show summary",
        content="root summary body",
        role="summary",
    )["document"]
    branch = tree.branch_add(
        root_id,
        title="Context branch",
        brief="Read this branch before working.",
    )
    document = tree.doc_create(
        branch["id"],
        title="Working guide",
        content="first document body",
    )
    revised = tree.doc_revise(
        document["document"]["id"],
        base_revision=1,
        title="Working guide",
        content="latest document body",
    )
    leaf = tree.leaf_add(branch["id"], title="Context leaf")
    claim = tree.leaf_claim(leaf["id"])
    output = tree.output_add(
        leaf["id"],
        claim_id=claim["claim_id"],
        fence=claim["fence"],
        kind="note",
        title="Context output",
        summary="A concise result summary",
        ref="evidence/context.txt",
    )
    sediment = tree.sediment_add(
        branch["id"],
        source_node_id=leaf["id"],
        summary="Reusable context lesson",
        source_output_id=output["id"],
    )
    archived = tree.branch_add(root_id, title="Archived context")
    archived_leaf = tree.leaf_add(archived["id"], title="Archived context leaf")
    tree.branch_archive(archived["id"])
    return tree, {
        "root_id": root_id,
        "root_summary": root_summary,
        "branch": branch,
        "document": document["document"],
        "revision": revised["revision"],
        "leaf": leaf,
        "claim": claim,
        "output": output,
        "sediment": sediment,
        "archived": archived,
        "archived_leaf": archived_leaf,
    }


def test_show_json_mirrors_node_get_sections_and_is_read_only(workspace, db_path, capsys):
    tree, data = _seed_show_workspace(workspace, db_path)
    try:
        before = tree.export_snapshot()["data"]

        assert main(["show", data["leaf"]["id"], str(workspace), "--json"]) == 0
        leaf_payload = _json(capsys)
        assert leaf_payload["command"] == "show"
        assert leaf_payload["version"] == __version__
        assert leaf_payload["workspace"] == str(workspace.resolve())
        assert leaf_payload["node"]["id"] == data["leaf"]["id"]
        assert leaf_payload["node"]["kind"] == "leaf"
        assert leaf_payload["node"]["title"] == "Context leaf"
        assert [item["id"] for item in leaf_payload["ancestors"]] == [
            data["root_id"],
            data["branch"]["id"],
        ]
        assert [item["title"] for item in leaf_payload["ancestors"]] == [
            "CLI Show",
            "Context branch",
        ]
        assert all(item["kind"] == "branch" for item in leaf_payload["ancestors"])
        assert leaf_payload["ancestors"][0]["summary_document"]["id"] == data["root_summary"]["id"]
        assert leaf_payload["ancestors"][0]["summary_document"]["role"] == "summary"
        assert leaf_payload["ancestors"][0]["summary_document"]["current_revision"] == 1
        assert "content" not in leaf_payload["ancestors"][0]["summary_document"]
        assert leaf_payload["ancestors"][1]["summary_document"] is None
        assert leaf_payload["effective_status"] == "in_progress"
        assert leaf_payload["active_claim"] == {
            "actor": "owner",
            "expires_at": data["claim"]["expires_at"],
        }
        assert "claim_id" not in leaf_payload["active_claim"]
        assert "fence" not in leaf_payload["active_claim"]
        assert [item["id"] for item in leaf_payload["outputs"]["items"]] == [data["output"]["id"]]
        output = leaf_payload["outputs"]["items"][0]
        assert output["title"] == "Context output"
        assert output["summary"] == "A concise result summary"
        assert output["ref"] == "evidence/context.txt"
        assert leaf_payload["outputs"]["truncated"] is False
        assert leaf_payload["outputs"]["next_cursor"] is None
        assert leaf_payload["children"]["items"] == []
        assert leaf_payload["documents"]["items"] == []
        assert leaf_payload["sediments"]["items"] == []
        assert leaf_payload["source_update"] is None

        assert main(["show", data["branch"]["id"], str(workspace), "--json"]) == 0
        branch_payload = _json(capsys)
        assert branch_payload["node"]["kind"] == "branch"
        assert branch_payload["active_claim"] is None
        assert [child["id"] for child in branch_payload["children"]["items"]] == [
            data["leaf"]["id"]
        ]
        document = branch_payload["documents"]["items"][0]
        assert document["id"] == data["document"]["id"]
        assert document["title"] == "Working guide"
        assert document["role"] == "material"
        assert document["current_revision"] == 2
        assert "content" not in document
        assert [item["id"] for item in branch_payload["sediments"]["items"]] == [
            data["sediment"]["id"]
        ]
        assert branch_payload["sediments"]["items"][0]["summary"] == "Reusable context lesson"
        assert branch_payload["sediments"]["items"][0]["source_output_id"] == data["output"]["id"]

        assert tree.export_snapshot()["data"] == before
    finally:
        tree.close()


def test_show_archives_errors_and_missing_workspace(workspace, db_path, capsys):
    tree, data = _seed_show_workspace(workspace, db_path)
    tree.close()

    assert main(["show", data["archived"]["id"], str(workspace), "--json"]) == 1
    archived_error = _json(capsys)
    assert archived_error["ok"] is False
    assert archived_error["error"]["code"] == "ARCHIVED"
    assert archived_error["error"]["details"]["node_id"] == data["archived"]["id"]

    assert (
        main(
            [
                "show",
                data["archived"]["id"],
                str(workspace),
                "--include-archived",
                "--json",
            ]
        )
        == 0
    )
    archived_payload = _json(capsys)
    assert archived_payload["node"]["id"] == data["archived"]["id"]
    assert archived_payload["node"]["archived_at"] is not None
    assert [child["id"] for child in archived_payload["children"]["items"]] == [
        data["archived_leaf"]["id"]
    ]

    assert (
        main(
            [
                "show",
                "00000000-0000-0000-0000-000000000000",
                str(workspace),
                "--json",
            ]
        )
        == 1
    )
    missing = _json(capsys)
    assert missing["ok"] is False
    assert missing["error"]["code"] == "NOT_FOUND"
    assert missing["error"]["details"] == {
        "entity": "node",
        "id": "00000000-0000-0000-0000-000000000000",
    }

    assert main(["show", "not-a-node", str(workspace), "--json"]) == 1
    invalid = _json(capsys)
    assert invalid["ok"] is False
    assert invalid["error"]["code"] == "INVALID_ARGUMENT"
    assert invalid["error"]["details"]["field"] == "node_id"

    empty = workspace.parent / "missing-show-workspace"
    assert (
        main(
            [
                "show",
                "00000000-0000-0000-0000-000000000000",
                str(empty),
                "--json",
            ]
        )
        == 1
    )
    no_workspace = _json(capsys)
    assert no_workspace["ok"] is False
    assert no_workspace["error"]["code"] == "NOT_FOUND"
    assert not (empty / ".task-tree").exists()

    assert main(["show", "not-used", str(empty)]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "error [NOT_FOUND]" in captured.err
    assert not (empty / ".task-tree").exists()


def test_show_section_pagination_has_no_gaps_or_duplicates(workspace, db_path, capsys):
    tree, data = _seed_show_workspace(workspace, db_path)
    try:
        for index in range(4):
            tree.leaf_add(data["branch"]["id"], title=f"Additional leaf {index}")
        expected = tree.node_get(data["branch"]["id"], children_limit=100)
        expected_ids = [child["id"] for child in expected["children"]["items"]]
        assert len(expected_ids) == 5

        seen: list[str] = []
        cursor = None
        pages = 0
        while True:
            arguments = [
                "show",
                data["branch"]["id"],
                str(workspace),
                "--children-limit",
                "2",
                "--json",
            ]
            if cursor is not None:
                arguments += ["--children-cursor", cursor]
            assert main(arguments) == 0
            payload = _json(capsys)
            section = payload["children"]
            seen.extend(child["id"] for child in section["items"])
            pages += 1
            if section["truncated"]:
                assert section["next_cursor"]
                cursor = section["next_cursor"]
            else:
                assert section["next_cursor"] is None
                break
        assert pages == 3
        assert seen == expected_ids
        assert len(set(seen)) == 5
    finally:
        tree.close()


def test_show_human_pagination_names_each_section_cursor_and_reuse(workspace, db_path, capsys):
    tree, data = _seed_show_workspace(workspace, db_path)
    try:
        tree.leaf_add(data["branch"]["id"], title="Second child")
        tree.doc_create(data["branch"]["id"], title="Second guide", content="more details")
        extra_output = tree.output_add(
            data["leaf"]["id"],
            claim_id=data["claim"]["claim_id"],
            fence=data["claim"]["fence"],
            kind="note",
            title="Second output",
            summary="Another concise summary",
        )
        tree.sediment_add(
            data["branch"]["id"],
            source_node_id=data["leaf"]["id"],
            source_output_id=extra_output["id"],
            summary="Second reusable lesson",
        )

        assert (
            main(
                [
                    "show",
                    data["branch"]["id"],
                    str(workspace),
                    "--children-limit",
                    "1",
                    "--docs-limit",
                    "1",
                    "--sediments-limit",
                    "1",
                ]
            )
            == 0
        )
        branch_output = capsys.readouterr().out
        assert (
            "  To continue the children section: repeat the other options and pass "
            "the cursor above as --children-cursor." in branch_output
        )
        assert (
            "  To continue the documents section: repeat the other options and pass "
            "the cursor above as --docs-cursor." in branch_output
        )
        assert (
            "  To continue the sediments section: repeat the other options and pass "
            "the cursor above as --sediments-cursor." in branch_output
        )

        assert (
            main(
                [
                    "show",
                    data["leaf"]["id"],
                    str(workspace),
                    "--outputs-limit",
                    "1",
                ]
            )
            == 0
        )
        leaf_output = capsys.readouterr().out
        assert (
            "  To continue the outputs section: repeat the other options and pass "
            "the cursor above as --outputs-cursor." in leaf_output
        )
    finally:
        tree.close()


def test_show_human_output_and_workspace_environment(workspace, db_path, monkeypatch, capsys):
    tree, data = _seed_show_workspace(workspace, db_path)
    tree.close()
    monkeypatch.setenv("TASK_TREE_WORKSPACE", str(workspace))

    assert main(["show", data["leaf"]["id"]]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    output = captured.out
    assert output.splitlines()[0] == f"task-tree show {__version__}"
    assert f"Workspace: {workspace.resolve()}" in output
    assert "Node: [leaf; in_progress] Context leaf" in output
    assert (
        f"Ancestors: [branch] CLI Show ({data['root_id']}) > "
        f"[branch] Context branch ({data['branch']['id']})"
    ) in output
    assert (
        f"Ancestor summary: [branch] CLI Show ({data['root_id']}) -> "
        f"CLI Show summary ({data['root_summary']['id']}), revision 1"
    ) in output
    assert "root summary body" not in output
    assert f"Active claim: owner until {data['claim']['expires_at']}" in output
    assert "Outputs: 1 shown" in output
    assert f"- [note] Context output ({data['output']['id']})" in output
    assert "A concise result summary" in output
    assert "To continue the" not in output
    assert "claim_id" not in output
    assert "fence" not in output

    assert main(["show", data["branch"]["id"]]) == 0
    branch_output = capsys.readouterr().out
    assert "Node: [branch] Context branch" in branch_output
    assert f"Ancestors: [branch] CLI Show ({data['root_id']})" in branch_output
    assert (
        f"Ancestor summary: [branch] CLI Show ({data['root_id']}) -> "
        f"CLI Show summary ({data['root_summary']['id']}), revision 1"
    ) in branch_output
    assert "root summary body" not in branch_output
    assert "Brief:" in branch_output
    assert "Read this branch before working." in branch_output
    assert "Children: 1 shown" in branch_output
    assert f"- [leaf; in_progress] Context leaf ({data['leaf']['id']})" in branch_output
    assert "Documents: 1 shown" in branch_output
    assert f"- [material] Working guide ({data['document']['id']}), revision 2" in branch_output
    assert "latest document body" not in branch_output
    assert "Sediments: 1 shown" in branch_output
    assert "Reusable context lesson" in branch_output
    assert "To continue the" not in branch_output
    assert "fence" not in branch_output

    assert main(["show", data["archived"]["id"], "--include-archived"]) == 0
    archived_output = capsys.readouterr().out
    assert "archived" in archived_output
    assert f"Ancestors: [branch] CLI Show ({data['root_id']})" in archived_output
    assert "Archived context leaf" in archived_output


def test_show_updated_is_opt_in_human_only_and_read_only(workspace, db_path, capsys):
    tree, data = _seed_show_workspace(workspace, db_path)
    blocked = tree.leaf_add(data["branch"]["id"], title="Blocked leaf")
    tree.leaf_block(blocked["id"], reason="Waiting for an external decision")
    finished = tree.leaf_add(data["branch"]["id"], title="Finished leaf")
    finished_claim = tree.leaf_claim(finished["id"])
    tree.leaf_finish(
        finished["id"],
        claim_id=finished_claim["claim_id"],
        fence=finished_claim["fence"],
        outcome="done",
    )
    derived_document = tree.doc_create(
        data["branch"]["id"], title="Derived source", content="first requirement text"
    )["document"]
    derived_leaf = tree.leaf_add(
        data["branch"]["id"],
        title="Derived leaf",
        origin="document",
        document_id=derived_document["id"],
        anchor="R1",
    )
    tree.doc_revise(
        derived_document["id"],
        base_revision=1,
        title="Derived source v2",
        content="revised requirement text",
    )
    cases = [
        (data["leaf"]["id"], False, False),
        (blocked["id"], False, False),
        (finished["id"], False, False),
        (derived_leaf["id"], False, False),
        (data["branch"]["id"], False, False),
        (data["archived"]["id"], True, True),
        (data["archived_leaf"]["id"], True, True),
    ]
    expected = {
        node_id: tree.node_get(node_id, include_archived=include_archived)["node"]
        for node_id, include_archived, _ in cases
    }
    derived_detail = tree.node_get(derived_leaf["id"])
    assert derived_detail["node"]["source"]["revision_no"] == 1
    assert derived_detail["source_update"]["stale"] is True
    assert derived_detail["source_update"]["anchored_revision"] == 1
    assert derived_detail["source_update"]["latest_revision"] == 2
    active_detail = tree.node_get(data["leaf"]["id"])
    assert active_detail["effective_status"] == "in_progress"
    assert active_detail["active_claim"] is not None
    assert tree.node_get(blocked["id"])["effective_status"] == "blocked"
    finished_detail = tree.node_get(finished["id"])
    assert finished_detail["effective_status"] == "done"
    assert finished_detail["closed_at"] is not None
    snapshot_before = tree.export_snapshot()["data"]
    tree.close()

    assert main(["show", data["leaf"]["id"], str(workspace)]) == 0
    assert "Updated at:" not in capsys.readouterr().out
    for node_id, include_archived, _ in cases:
        argv = ["show", node_id, str(workspace), "--show-updated"]
        if include_archived:
            argv.append("--include-archived")
        assert main(argv) == 0
        output = capsys.readouterr().out
        lines = output.splitlines()
        revision_line = f"Revision: {expected[node_id]['revision']}"
        assert lines.count(revision_line) == 1
        assert lines.count(f"Updated at: {expected[node_id]['updated_at']}") == 1
        assert lines[lines.index(revision_line) + 1] == (
            f"Updated at: {expected[node_id]['updated_at']}"
        )
    assert main(["show", data["branch"]["id"], str(workspace), "--show-updated"]) == 0
    branch_lines = capsys.readouterr().out.splitlines()
    ordered_labels = ("Revision:", "Updated at:", "Active claim:", "Children:")
    positions = [
        next(index for index, line in enumerate(branch_lines) if line.startswith(label))
        for label in ordered_labels
    ]
    assert positions == sorted(positions)

    assert main(["show", str(derived_leaf["id"]), str(workspace), "--show-updated"]) == 0
    stale_output = capsys.readouterr().out
    assert "Source update: stale; anchored revision 1, latest revision 2 (Derived source v2)" in (
        stale_output
    )

    page_args = ["show", data["branch"]["id"], str(workspace), "--children-limit", "1"]
    assert main([*page_args, "--json"]) == 0
    plain_page = _json(capsys)
    assert main([*page_args, "--show-updated", "--json"]) == 0
    flagged_page = _json(capsys)
    assert flagged_page == plain_page
    assert flagged_page["children"]["truncated"] is True
    cursor = flagged_page["children"]["next_cursor"]
    assert cursor
    assert "Updated at:" not in json.dumps(flagged_page)
    assert main([*page_args, "--children-cursor", cursor, "--show-updated"]) == 0
    second_page = capsys.readouterr().out
    second_lines = second_page.splitlines()
    assert second_page.count("Updated at: ") == 1
    branch_revision = f"Revision: {expected[data['branch']['id']]['revision']}"
    assert second_lines[second_lines.index(branch_revision) + 1] == (
        f"Updated at: {expected[data['branch']['id']]['updated_at']}"
    )
    assert "More available; next cursor:" in second_page

    assert main(["show", data["leaf"]["id"], str(workspace), "--json"]) == 0
    plain_json = _json(capsys)
    assert main(["show", data["leaf"]["id"], str(workspace), "--show-updated", "--json"]) == 0
    flagged_json = _json(capsys)
    assert flagged_json == plain_json
    assert flagged_json["node"]["updated_at"] == expected[data["leaf"]["id"]]["updated_at"]
    assert "Updated at:" not in json.dumps(flagged_json)
    assert main(["show", derived_leaf["id"], str(workspace), "--show-updated", "--json"]) == 0
    derived_json = _json(capsys)
    assert derived_json["source_update"]["stale"] is True
    assert "Updated at:" not in json.dumps(derived_json)

    reopened = TaskTree.open(db_path, actor="owner")
    try:
        assert reopened.export_snapshot()["data"] == snapshot_before
    finally:
        reopened.close()


def test_show_invalid_section_options_are_machine_readable(tree, root_id, workspace, capsys):
    cases = [
        (["--children-limit", "0"], "children_limit"),
        (["--children-limit", "101"], "children_limit"),
        (["--children-cursor", "not-a-cursor"], "children_cursor"),
        (["--docs-limit", "0"], "docs_limit"),
        (["--docs-cursor", "not-a-cursor"], "docs_cursor"),
        (["--outputs-limit", "101"], "outputs_limit"),
        (["--outputs-cursor", "not-a-cursor"], "outputs_cursor"),
        (["--sediments-limit", "0"], "sediments_limit"),
        (["--sediments-cursor", "not-a-cursor"], "sediments_cursor"),
    ]
    for options, field in cases:
        assert main(["show", root_id, str(workspace), *options, "--json"]) == 1
        payload = _json(capsys)
        assert payload["ok"] is False
        assert payload["error"]["code"] == "INVALID_ARGUMENT"
        assert payload["error"]["details"]["field"] == field
