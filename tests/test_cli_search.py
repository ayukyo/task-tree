from __future__ import annotations

import json
import sqlite3

import pytest

from task_tree import TaskTree, __version__
from task_tree.cli import main


def _json(capsys) -> dict:
    return json.loads(capsys.readouterr().out)


def _database_counts(db_path) -> dict[str, int]:
    tables = (
        "nodes",
        "documents",
        "document_revisions",
        "claims",
        "outputs",
        "sediments",
        "events",
    )
    with sqlite3.connect(db_path) as conn:
        return {
            table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] for table in tables
        }


def _seed_search_workspace(tree: TaskTree, root_id: str) -> dict:
    branch = tree.branch_add(
        root_id,
        title="Orchard",
        brief="Rocket storage ÄPFEL Kiste",
    )
    created = tree.doc_create(branch["id"], title="Design guide", content="phoenix first revision")
    revised = tree.doc_revise(
        created["document"]["id"],
        base_revision=1,
        title="Design guide",
        content="phoenix latest revision",
    )
    leaf = tree.leaf_add(branch["id"], title="Work leaf")
    claim = tree.leaf_claim(leaf["id"])
    output = tree.output_add(
        leaf["id"],
        claim_id=claim["claim_id"],
        fence=claim["fence"],
        kind="note",
        title="Falcon findings",
        summary="falcon summary body",
    )
    sediment = tree.sediment_add(
        root_id,
        source_node_id=leaf["id"],
        summary="Otter lesson",
        source_output_id=output["id"],
    )
    archived = tree.branch_add(root_id, title="Archived unicorn")
    tree.branch_archive(archived["id"])
    return {
        "branch": branch,
        "document": created["document"],
        "revision": revised["revision"],
        "leaf": leaf,
        "output": output,
        "sediment": sediment,
        "archived": archived,
    }


def test_search_json_covers_all_result_types_archival_and_is_read_only(
    tree, root_id, workspace, db_path, capsys
):
    data = _seed_search_workspace(tree, root_id)
    before = _database_counts(db_path)

    assert main(["search", "ROCKET", str(workspace), "--json"]) == 0
    payload = _json(capsys)
    assert payload["command"] == "search"
    assert payload["version"] == __version__
    assert payload["workspace"] == str(workspace.resolve())
    assert payload["query"] == "ROCKET"
    assert payload["limit"] == 20
    assert payload["include_archived"] is False
    assert payload["types"] == ["node", "document", "output", "sediment"]
    assert payload["total_matches"] == 1
    assert payload["truncated"] is False
    assert payload["next_cursor"] is None
    node_item = payload["items"][0]
    assert node_item["type"] == "node"
    assert node_item["id"] == data["branch"]["id"]
    assert node_item["node_title"] == "Orchard"
    assert node_item["node_kind"] == "branch"
    assert "rocket" in node_item["snippet"].casefold()

    assert main(["search", "äpfel", str(workspace), "--json"]) == 0
    assert _json(capsys)["items"][0]["id"] == data["branch"]["id"]

    assert main(["search", "phoenix", str(workspace), "--json"]) == 0
    doc_item = _json(capsys)["items"][0]
    assert doc_item["type"] == "document"
    assert doc_item["id"] == data["document"]["id"]
    assert doc_item["node_id"] == data["branch"]["id"]
    assert doc_item["revision_no"] == 2
    assert doc_item["revision_id"] == data["revision"]["id"]
    assert "latest" in doc_item["snippet"]

    assert main(["search", "FALCON", str(workspace), "--json"]) == 0
    output_item = _json(capsys)["items"][0]
    assert output_item["type"] == "output"
    assert output_item["id"] == data["output"]["id"]
    assert output_item["node_id"] == data["leaf"]["id"]
    assert output_item["output_kind"] == "note"

    assert main(["search", "otter", str(workspace), "--json"]) == 0
    sediment_item = _json(capsys)["items"][0]
    assert sediment_item["type"] == "sediment"
    assert sediment_item["id"] == data["sediment"]["id"]
    assert sediment_item["node_id"] == root_id
    assert sediment_item["source_node_id"] == data["leaf"]["id"]

    assert main(["search", "unicorn", str(workspace), "--json"]) == 0
    hidden = _json(capsys)
    assert hidden["total_matches"] == 0
    assert hidden["items"] == []

    assert main(["search", "unicorn", str(workspace), "--include-archived", "--json"]) == 0
    visible = _json(capsys)
    assert visible["include_archived"] is True
    assert visible["total_matches"] == 1
    archived_item = visible["items"][0]
    assert archived_item["id"] == data["archived"]["id"]
    assert archived_item["archived"] is True

    assert _database_counts(db_path) == before


def test_search_cli_paginates_without_gaps_or_duplicates(tree, root_id, workspace, capsys):
    for index in range(5):
        tree.leaf_add(root_id, title=f"Shared needle item {index}")
    expected = tree.search("shared needle", limit=50)
    expected_ids = [item["id"] for item in expected["items"]]
    assert expected["total_matches"] == 5

    seen: list[str] = []
    cursor = None
    pages = 0
    while True:
        arguments = ["search", "shared needle", str(workspace), "--limit", "2", "--json"]
        if cursor is not None:
            arguments += ["--cursor", cursor]
        assert main(arguments) == 0
        page = _json(capsys)
        pages += 1
        assert page["total_matches"] == 5
        assert page["limit"] == 2
        seen.extend(item["id"] for item in page["items"])
        cursor = page["next_cursor"]
        if cursor is None:
            assert page["truncated"] is False
            break
        assert page["truncated"] is True
    assert pages == 3
    assert seen == expected_ids
    assert len(set(seen)) == 5


def test_search_cli_type_filters_before_pagination_and_human_output(
    tree, root_id, workspace, capsys
):
    branch = tree.branch_add(root_id, title="Facet needle branch")
    document = tree.doc_create(branch["id"], title="Facet needle document", content="details")
    for index in range(3):
        tree.doc_revise(
            document["document"]["id"],
            base_revision=index + 1,
            title="Facet needle document",
            content=f"details {index}",
        )
    leaf = tree.leaf_add(branch["id"], title="Work leaf")
    claim = tree.leaf_claim(leaf["id"])
    output = tree.output_add(
        leaf["id"],
        claim_id=claim["claim_id"],
        fence=claim["fence"],
        kind="note",
        title="Facet needle output",
        summary="notes",
    )

    assert (
        main(
            [
                "search",
                "facet needle",
                str(workspace),
                "--type",
                "output",
                "--type",
                "document",
                "--type",
                "output",
                "--limit",
                "1",
                "--json",
            ]
        )
        == 0
    )
    first_page = _json(capsys)
    assert first_page["types"] == ["document", "output"]
    assert first_page["total_matches"] == 2
    assert first_page["truncated"] is True
    assert [item["id"] for item in first_page["items"]] == [document["document"]["id"]]

    assert (
        main(
            [
                "search",
                "facet needle",
                str(workspace),
                "--type",
                "output",
                "--type",
                "document",
                "--limit",
                "1",
                "--cursor",
                first_page["next_cursor"],
                "--json",
            ]
        )
        == 0
    )
    second_page = _json(capsys)
    assert second_page["total_matches"] == 2
    assert second_page["truncated"] is False
    assert [item["id"] for item in second_page["items"]] == [output["id"]]

    assert main(["search", "facet needle", str(workspace), "--type", "document"]) == 0
    human = capsys.readouterr().out
    assert "Filters: types=document" in human
    assert "Results: 1 shown, 1 matched (limit 20)" in human
    assert "- [node;" not in human
    assert "- [output;" not in human
    assert "- [document;" in human
    assert "Facet needle document" in human


def test_search_human_output_types_pagination_and_environment(
    tree, root_id, workspace, monkeypatch, capsys
):
    data = _seed_search_workspace(tree, root_id)
    monkeypatch.setenv("TASK_TREE_WORKSPACE", str(workspace))

    assert main(["search", "rocket"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    lines = captured.out.splitlines()
    assert lines[0] == f"task-tree search {__version__}"
    assert lines[1] == "Query: rocket"
    assert lines[2] == "Results: 1 shown, 1 matched (limit 20)"
    assert lines[3] == f"- [node; branch] Orchard ({data['branch']['id']})"
    assert "rocket" in lines[4].casefold()
    assert "Filters:" not in captured.out

    assert main(["search", "phoenix"]) == 0
    doc_out = capsys.readouterr().out
    assert f"- [document; material] Design guide ({data['document']['id']})" in doc_out
    assert (
        f"  node: Orchard ({data['branch']['id']}); revision 2 ({data['revision']['id']})"
        in doc_out
    )
    assert "phoenix latest revision" in doc_out
    assert "first revision" not in doc_out

    assert main(["search", "FALCON"]) == 0
    output_out = capsys.readouterr().out
    assert f"- [output; note] Falcon findings ({data['output']['id']})" in output_out
    assert f"  node: Work leaf ({data['leaf']['id']})" in output_out

    assert main(["search", "otter"]) == 0
    sediment_out = capsys.readouterr().out
    assert f"- [sediment] {data['sediment']['id']}" in sediment_out
    assert f"  node: Test project ({root_id}); source node: {data['leaf']['id']}" in sediment_out
    assert "Otter lesson" in sediment_out

    assert main(["search", "shared needle", "--include-archived"]) == 0
    none_out = capsys.readouterr().out
    assert "Filters: include_archived=true" in none_out
    assert "Results: 0 shown, 0 matched (limit 20)" in none_out

    for index in range(5):
        tree.leaf_add(root_id, title=f"Shared needle item {index}")
    assert main(["search", "shared needle", "--limit", "2"]) == 0
    first_page = capsys.readouterr().out
    assert "Results: 2 shown, 5 matched (limit 2)" in first_page
    cursor_line = next(line for line in first_page.splitlines() if line.startswith("More results"))
    cursor = cursor_line.split("next cursor: ", 1)[1]
    assert (
        "To continue: repeat the same query, filters and options, "
        "passing the cursor above as --cursor." in first_page
    )
    assert main(["search", "shared needle", "--limit", "2", "--cursor", cursor]) == 0
    second_page = capsys.readouterr().out
    assert "Results: 2 shown, 5 matched (limit 2)" in second_page
    assert "More results available; next cursor:" in second_page


def test_search_cli_branch_scope_composes_with_types_pagination_and_is_read_only(
    tree, root_id, workspace, db_path, capsys
):
    branch = tree.branch_add(root_id, title="Scoped needle branch")
    nested = tree.branch_add(branch["id"], title="Nested child")
    outside = tree.branch_add(root_id, title="Scoped needle outside")
    document = tree.doc_create(nested["id"], title="Scoped needle guide", content="details")
    leaf = tree.leaf_add(branch["id"], title="Scoped needle leaf")

    global_result = tree.search("scoped needle", limit=50)
    assert global_result["total_matches"] == 4
    scoped_expected = tree.search("scoped needle", branch_id=branch["id"], limit=50)
    expected_ids = [item["id"] for item in scoped_expected["items"]]
    assert expected_ids == [branch["id"], leaf["id"], document["document"]["id"]]
    before = _database_counts(db_path)

    seen: list[str] = []
    cursor = None
    pages = 0
    while True:
        arguments = [
            "search",
            "scoped needle",
            str(workspace),
            "--branch",
            branch["id"],
            "--limit",
            "1",
            "--json",
        ]
        if cursor is not None:
            arguments += ["--cursor", cursor]
        assert main(arguments) == 0
        page = _json(capsys)
        assert page["branch_id"] == branch["id"]
        assert page["total_matches"] == 3
        pages += 1
        seen.extend(item["id"] for item in page["items"])
        cursor = page["next_cursor"]
        if cursor is None:
            assert page["truncated"] is False
            break
        assert page["truncated"] is True
    assert pages == 3
    assert seen == expected_ids

    assert (
        main(
            [
                "search",
                "scoped needle",
                str(workspace),
                "--branch",
                branch["id"],
                "--type",
                "document",
                "--json",
            ]
        )
        == 0
    )
    only_document = _json(capsys)
    assert only_document["branch_id"] == branch["id"]
    assert only_document["types"] == ["document"]
    assert only_document["total_matches"] == 1
    assert only_document["items"][0]["id"] == document["document"]["id"]

    assert main(["search", "scoped needle", str(workspace), "--branch", branch["id"]]) == 0
    human = capsys.readouterr().out
    assert f"Filters: branch_id={branch['id']}" in human
    assert "Results: 3 shown, 3 matched (limit 20)" in human
    assert f"Scoped needle branch ({branch['id']})" in human
    assert "Scoped needle outside" not in human
    assert outside["id"] not in human

    assert main(["search", "scoped needle", str(workspace), "--json"]) == 0
    unscoped = _json(capsys)
    assert unscoped["branch_id"] is None
    assert unscoped["total_matches"] == 4
    assert _database_counts(db_path) == before


@pytest.mark.parametrize(
    ("arguments", "field"),
    [
        ([""], "query"),
        (["   "], "query"),
        (["q" * 201], "query"),
        (["line\nbreak"], "query"),
        (["needle", "--limit", "0"], "limit"),
        (["needle", "--limit", "51"], "limit"),
        (["needle", "--cursor", "not-a-cursor"], "cursor"),
        (["needle", "--type", "unknown"], "types"),
        (["needle", "--type", ""], "types"),
        (["needle", "--branch", "not-a-uuid"], "branch_id"),
    ],
)
def test_search_json_domain_errors(tree, workspace, arguments, field, capsys):
    assert main(["search", *arguments[:1], str(workspace), *arguments[1:], "--json"]) == 1
    payload = _json(capsys)
    assert payload["ok"] is False
    assert payload["error"]["code"] == "INVALID_ARGUMENT"
    assert payload["error"]["details"]["field"] == field


def test_search_missing_workspace_errors(workspace, capsys):
    assert main(["search", "anything", str(workspace), "--json"]) == 1
    payload = _json(capsys)
    assert payload["ok"] is False
    assert payload["error"]["code"] == "NOT_FOUND"
    assert not (workspace / ".task-tree").exists()

    assert main(["search", "anything", str(workspace)]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "error [NOT_FOUND]" in captured.err
    assert not (workspace / ".task-tree").exists()
