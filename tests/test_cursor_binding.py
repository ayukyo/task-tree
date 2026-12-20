from __future__ import annotations

import base64
import json

import pytest

from task_tree import ErrorCode, TaskTreeError
from task_tree.cli import main
from task_tree.core.service import _encode_cursor


def _expect_cursor_error(callable_, *, phrase: str) -> TaskTreeError:
    with pytest.raises(TaskTreeError) as caught:
        callable_()
    error = caught.value
    assert error.code == ErrorCode.INVALID_ARGUMENT
    assert error.details == {"field": "cursor"} or error.details.get("field") in {
        "children_cursor",
        "docs_cursor",
    }
    assert phrase in error.message
    assert "first page" in error.hint
    return error


def _legacy_overview_cursor(offset: int, branch_id: str) -> str:
    payload = {"offset": offset, "branch_id": branch_id}
    encoded = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    return base64.urlsafe_b64encode(encoded).decode("ascii").rstrip("=")


def test_overview_cursor_binds_focus_and_render_options(tree, root_id):
    branch = tree.branch_add(root_id, title="Overview focus")
    other = tree.branch_add(root_id, title="Another overview focus")
    for index in range(3):
        tree.leaf_add(branch["id"], title=f"Focused leaf {index}")
    nested = tree.branch_add(branch["id"], title="Nested overview branch")
    tree.leaf_add(nested["id"], title="Nested leaf")
    tree.leaf_add(other["id"], title="Elsewhere")
    archived = tree.branch_add(root_id, title="Archived overview branch")
    tree.leaf_add(archived["id"], title="Archived overview leaf")
    tree.branch_archive(archived["id"])

    first = tree.tree_overview(
        branch_id=branch["id"],
        max_depth=2,
        include_archived=True,
        dormant_after_days=30,
        limit=1,
    )
    cursor = first["next_cursor"]
    assert cursor is not None

    equivalent = tree.tree_overview(
        branch_id=branch["id"].upper(),
        max_depth=2,
        include_archived=True,
        dormant_after_days=30,
        limit=2,
        cursor=cursor,
    )
    assert len(equivalent["nodes"]) == 2
    assert [node["id"] for node in equivalent["nodes"]] != [
        first["nodes"][0]["id"],
        first["nodes"][0]["id"],
    ]

    for replacement in (
        {"branch_id": None},
        {"branch_id": other["id"]},
        {"max_depth": 1},
        {"sort": "recent"},
        {"include_archived": False},
        {"dormant_after_days": 31},
    ):
        arguments = {
            "branch_id": branch["id"],
            "max_depth": 2,
            "include_archived": True,
            "dormant_after_days": 30,
            "limit": 1,
            "cursor": cursor,
            **replacement,
        }
        _expect_cursor_error(
            lambda args=arguments: tree.tree_overview(**args), phrase="different query"
        )

    leaf_page = tree.leaf_list(branch_id=branch["id"], limit=1)
    assert leaf_page["next_cursor"] is not None
    _expect_cursor_error(
        lambda: tree.tree_overview(limit=1, cursor=leaf_page["next_cursor"]),
        phrase="different list view",
    )
    _expect_cursor_error(
        lambda: tree.leaf_list(limit=1, cursor=cursor), phrase="different list view"
    )
    for legacy in (_encode_cursor(1), _legacy_overview_cursor(1, branch["id"])):
        _expect_cursor_error(
            lambda old=legacy: tree.tree_overview(branch_id=branch["id"], cursor=old),
            phrase="not a valid pagination cursor",
        )


def test_leaf_list_cursor_binds_normalized_filters_and_list_view(tree, root_id):
    branch = tree.branch_add(root_id, title="Queue scope")
    other = tree.branch_add(root_id, title="Other queue scope")
    for index in range(3):
        tree.leaf_add(branch["id"], title=f"Queue signal {index}")
    tree.leaf_add(other["id"], title="Queue signal elsewhere")

    first = tree.leaf_list(branch_id=branch["id"], status="open", limit=1)
    assert first["truncated"] is True
    cursor = first["next_cursor"]
    assert cursor is not None

    equivalent = tree.leaf_list(
        branch_id=branch["id"].upper(), statuses=["open"], limit=2, cursor=cursor
    )
    assert len(equivalent["leaves"]) == 2
    assert [item["id"] for item in equivalent["leaves"]] != [item["id"] for item in first["leaves"]]

    changed_filters = (
        {"status": "blocked"},
        {"statuses": ["open", "blocked"]},
        {"claimed_by": "owner"},
        {"include_archived": True},
        {"branch_id": other["id"]},
    )
    for replacement in changed_filters:
        arguments = {
            "branch_id": branch["id"],
            "status": "open",
            "limit": 1,
            "cursor": cursor,
            **replacement,
        }
        if "status" in replacement and "statuses" not in replacement:
            arguments.pop("statuses", None)
        if "statuses" in replacement:
            arguments.pop("status", None)
        _expect_cursor_error(
            lambda args=arguments: tree.leaf_list(**args), phrase="different query"
        )

    search_page = tree.search("queue signal", limit=1)
    assert search_page["next_cursor"] is not None
    _expect_cursor_error(
        lambda: tree.leaf_list(limit=1, cursor=search_page["next_cursor"]),
        phrase="different list view",
    )
    _expect_cursor_error(
        lambda: tree.leaf_list(limit=1, cursor=_encode_cursor(1)),
        phrase="not a valid pagination cursor",
    )


def test_search_cursor_binds_normalized_query_context_and_list_view(tree, root_id):
    branch = tree.branch_add(root_id, title="Canary branch")
    other = tree.branch_add(root_id, title="Other search scope")
    for index in range(3):
        tree.leaf_add(branch["id"], title=f"Canary signal {index}")
    tree.leaf_add(other["id"], title="Canary signal elsewhere")

    first = tree.search("Canary Signal", branch_id=branch["id"], limit=1)
    assert first["truncated"] is True
    cursor = first["next_cursor"]
    assert cursor is not None

    equivalent = tree.search(
        "canary signal",
        branch_id=branch["id"].upper(),
        types=["sediment", "output", "node", "document"],
        limit=2,
        cursor=cursor,
    )
    assert len(equivalent["items"]) == 2

    changed_contexts = (
        {"query": "canary"},
        {"types": ["node"]},
        {"branch_id": other["id"]},
        {"include_archived": True},
    )
    for replacement in changed_contexts:
        arguments = {
            "query": "canary signal",
            "branch_id": branch["id"],
            "limit": 1,
            "cursor": cursor,
            **replacement,
        }
        _expect_cursor_error(lambda args=arguments: tree.search(**args), phrase="different query")

    leaf_page = tree.leaf_list(branch_id=branch["id"], limit=1)
    assert leaf_page["next_cursor"] is not None
    _expect_cursor_error(
        lambda: tree.search("canary signal", limit=1, cursor=leaf_page["next_cursor"]),
        phrase="different list view",
    )
    _expect_cursor_error(
        lambda: tree.search("canary signal", limit=1, cursor=_encode_cursor(1)),
        phrase="not a valid pagination cursor",
    )


def test_node_get_section_cursors_bind_target_section_and_visibility(tree, root_id):
    for index in range(3):
        tree.leaf_add(root_id, title=f"Context child {index}")
        tree.doc_create(root_id, title=f"Context document {index}", content=f"body {index}")
    other = tree.branch_add(root_id, title="Another node context")

    first = tree.node_get(root_id, children_limit=1, docs_limit=1)
    child_cursor = first["children"]["next_cursor"]
    docs_cursor = first["documents"]["next_cursor"]
    assert child_cursor is not None and docs_cursor is not None

    continued = tree.node_get(
        root_id.upper(),
        children_limit=2,
        children_cursor=child_cursor,
        docs_limit=3,
        docs_cursor=docs_cursor,
    )
    assert len(continued["children"]["items"]) == 2
    assert len(continued["documents"]["items"]) == 2

    error = _expect_cursor_error(
        lambda: tree.node_get(root_id, docs_cursor=child_cursor), phrase="different list view"
    )
    assert error.details["field"] == "docs_cursor"
    _expect_cursor_error(
        lambda: tree.node_get(other["id"], children_limit=1, children_cursor=child_cursor),
        phrase="different query",
    )
    _expect_cursor_error(
        lambda: tree.node_get(
            root_id, children_limit=1, children_cursor=child_cursor, include_archived=True
        ),
        phrase="different query",
    )
    _expect_cursor_error(
        lambda: tree.node_get(root_id, docs_cursor=_encode_cursor(1)),
        phrase="not a valid pagination cursor",
    )


def test_cli_and_machine_envelope_report_mismatched_cursors(tree, root_id, workspace, capsys):
    branch = tree.branch_add(root_id, title="CLI cursor scope")
    tree.branch_add(root_id, title="Another CLI cursor scope")
    for index in range(3):
        tree.leaf_add(branch["id"], title=f"Shared cursor needle {index}")
    tree.doc_create(root_id, title="Cursor docs", content="body")

    assert main(["leaves", str(workspace), "--limit", "1", "--json"]) == 0
    leaf_page = json.loads(capsys.readouterr().out)
    assert leaf_page["next_cursor"] is not None
    assert (
        main(
            [
                "search",
                "shared cursor needle",
                str(workspace),
                "--limit",
                "1",
                "--cursor",
                leaf_page["next_cursor"],
                "--json",
            ]
        )
        == 1
    )
    error = json.loads(capsys.readouterr().out)["error"]
    assert error["code"] == "INVALID_ARGUMENT"
    assert error["details"] == {"field": "cursor"}
    assert "same list operation" in error["hint"]

    assert main(["search", "shared cursor needle", str(workspace), "--limit", "1", "--json"]) == 0
    search_page = json.loads(capsys.readouterr().out)
    assert (
        main(
            [
                "search",
                "shared cursor needle",
                str(workspace),
                "--limit",
                "2",
                "--cursor",
                search_page["next_cursor"],
                "--json",
            ]
        )
        == 0
    )
    continued = json.loads(capsys.readouterr().out)
    assert len(continued["items"]) == 2

    first_node = tree.node_get(root_id, children_limit=1)
    assert first_node["children"]["next_cursor"] is not None
    assert (
        main(
            [
                "show",
                root_id,
                str(workspace),
                "--docs-cursor",
                first_node["children"]["next_cursor"],
                "--json",
            ]
        )
        == 1
    )
    error = json.loads(capsys.readouterr().out)["error"]
    assert error["code"] == "INVALID_ARGUMENT"
    assert error["details"] == {"field": "docs_cursor"}
    assert "same list operation" in error["hint"]
