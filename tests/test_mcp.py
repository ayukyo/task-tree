"""Contracts and end-to-end tests for the task-tree MCP adapter.

The async MCP tests use the official Python SDK both in-process and over a real
stdio subprocess. On Windows sandboxes where asyncio cannot create a loopback
socketpair, run this module from WSL or another unrestricted host.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import re
import sqlite3
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from task_tree import TaskTree, mcp_server
from task_tree.cli import main
from task_tree.mcp_server import (
    TaskTreeMCPServer,
    build_server,
    resolve_actor,
    resolve_workspace,
)

READ_TOOLS = {
    "tree_overview",
    "leaf_list",
    "node_get",
    "doc_get",
    "doc_diff",
    "doc_excerpt",
    "doc_find",
    "doc_outline",
    "doc_revisions",
    "event_list",
    "search",
    "output_get",
    "sediment_get",
}
# These two writes return the current node on a repeated call and emit no new
# archive/restore event. Optional idempotency keys on output_add/sediment_add
# are deliberately not enough for a static idempotent hint.
IDEMPOTENT_WRITE_TOOLS = {"branch_archive", "branch_restore"}
# Promotion converts leaf identity one way and clears leaf-only fields.
DESTRUCTIVE_WRITE_TOOLS = {"leaf_promote"}

EXPECTED_TOOL_NAMES = [
    "tree_overview",
    "leaf_list",
    "node_get",
    "doc_get",
    "doc_diff",
    "doc_excerpt",
    "doc_find",
    "doc_outline",
    "doc_revisions",
    "event_list",
    "output_get",
    "sediment_get",
    "branch_add",
    "leaf_add",
    "leaf_edit",
    "leaf_promote",
    "search",
    "branch_archive",
    "branch_restore",
    "leaf_block",
    "leaf_reopen",
    "doc_create",
    "doc_revise",
    "leaf_claim",
    "leaf_renew",
    "leaf_release",
    "leaf_finish",
    "output_add",
    "sediment_add",
]

EXPECTED_PARAMETERS = {
    "tree_overview": {
        "max_depth",
        "limit",
        "cursor",
        "sort",
        "leaf_statuses",
        "include_archived",
        "dormant_after_days",
        "branch_id",
    },
    "leaf_list": {
        "status",
        "statuses",
        "claimed_by",
        "claimed",
        "unclaimed",
        "claimable",
        "branch_id",
        "title_contains",
        "parent_title_contains",
        "created_since",
        "created_before",
        "updated_since",
        "updated_before",
        "closed_since",
        "closed_before",
        "lease_expires_before",
        "limit",
        "cursor",
        "include_archived",
        "sort",
        "include_details",
        "include_ancestor_path",
    },
    "node_get": {
        "node_id",
        "children_limit",
        "children_cursor",
        "docs_limit",
        "docs_cursor",
        "outputs_limit",
        "outputs_cursor",
        "sediments_limit",
        "sediments_cursor",
        "include_archived",
    },
    "doc_get": {"document_id", "revision_no", "revision_id", "include_archived"},
    "doc_diff": {
        "document_id",
        "from_revision",
        "to_revision",
        "context_lines",
        "max_lines",
        "include_archived",
    },
    "doc_excerpt": {
        "document_id",
        "revision_no",
        "start_line",
        "max_lines",
        "include_archived",
    },
    "doc_find": {
        "document_id",
        "query",
        "revision_no",
        "start_line",
        "limit",
        "context_lines",
        "include_archived",
    },
    "doc_outline": {
        "document_id",
        "revision_no",
        "start_line",
        "limit",
        "min_level",
        "max_level",
        "include_archived",
    },
    "doc_revisions": {
        "document_id",
        "limit",
        "before",
        "after",
        "order",
        "include_archived",
    },
    "event_list": {
        "limit",
        "before_seq",
        "after_seq",
        "event_type",
        "event_actor",
        "event_types",
        "event_actors",
        "entity_type",
        "entity_id",
        "since",
        "until",
        "order",
    },
    "output_get": {"output_id", "include_archived"},
    "sediment_get": {"sediment_id", "include_archived"},
    "branch_add": {"parent_id", "title", "brief"},
    "leaf_add": {
        "parent_id",
        "title",
        "brief",
        "done_criteria",
        "origin",
        "document_id",
        "doc_revision_id",
        "anchor",
    },
    "leaf_edit": {"leaf_id", "revision", "title", "brief", "done_criteria"},
    "leaf_promote": {"leaf_id"},
    "search": {"query", "limit", "cursor", "include_archived", "types", "branch_id"},
    "branch_archive": {"branch_id"},
    "branch_restore": {"branch_id"},
    "leaf_block": {"leaf_id", "reason"},
    "leaf_reopen": {"leaf_id"},
    "doc_create": {"node_id", "title", "content", "role", "note"},
    "doc_revise": {"document_id", "base_revision", "title", "content", "note"},
    "leaf_claim": {"leaf_id", "lease_seconds"},
    "leaf_renew": {"leaf_id", "claim_id", "fence", "lease_seconds"},
    "leaf_release": {"leaf_id", "claim_id", "fence"},
    "leaf_finish": {"leaf_id", "claim_id", "fence", "outcome", "closing_note"},
    "output_add": {
        "leaf_id",
        "claim_id",
        "fence",
        "kind",
        "title",
        "summary",
        "ref",
        "idempotency_key",
    },
    "sediment_add": {
        "target_node_id",
        "source_node_id",
        "summary",
        "source_output_id",
        "source_doc_revision_id",
        "idempotency_key",
    },
}

EXPECTED_REQUIRED = {
    "tree_overview": [],
    "leaf_list": [],
    "node_get": ["node_id"],
    "doc_get": [],
    "doc_diff": ["document_id", "from_revision", "to_revision"],
    "doc_excerpt": ["document_id"],
    "doc_find": ["document_id", "query"],
    "doc_outline": ["document_id"],
    "doc_revisions": ["document_id"],
    "event_list": [],
    "output_get": ["output_id"],
    "sediment_get": ["sediment_id"],
    "branch_add": ["parent_id", "title"],
    "leaf_add": ["parent_id", "title"],
    "leaf_edit": ["leaf_id", "revision"],
    "leaf_promote": ["leaf_id"],
    "search": ["query"],
    "branch_archive": ["branch_id"],
    "branch_restore": ["branch_id"],
    "leaf_block": ["leaf_id", "reason"],
    "leaf_reopen": ["leaf_id"],
    "doc_create": ["node_id", "title", "content"],
    "doc_revise": ["document_id", "base_revision", "title", "content"],
    "leaf_claim": ["leaf_id"],
    "leaf_renew": ["leaf_id", "claim_id", "fence"],
    "leaf_release": ["leaf_id", "claim_id", "fence"],
    "leaf_finish": ["leaf_id", "claim_id", "fence", "outcome"],
    "output_add": ["leaf_id", "claim_id", "fence", "kind", "title"],
    "sediment_add": ["target_node_id", "source_node_id", "summary"],
}


def _run(coro: Any, *, timeout: float = 30.0) -> Any:
    async def bounded() -> Any:
        return await asyncio.wait_for(coro, timeout=timeout)

    return asyncio.run(bounded())


def _init_workspace(tmp_path: Path) -> tuple[Path, str]:
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    initialized = TaskTree.initialize(
        workspace,
        actor="owner",
        project_name="MCP test",
    )
    return workspace, initialized["project"]["root_node_id"]


def _payload(result: Any) -> dict[str, Any]:
    assert result.structured_content is not None
    payload = result.structured_content
    assert len(result.content) == 1
    assert result.content[0].type == "text"
    assert json.loads(result.content[0].text) == payload
    return payload


def _success(result: Any) -> dict[str, Any]:
    assert result.is_error is False
    payload = _payload(result)
    assert payload["ok"] is True
    meta = payload["meta"]
    assert set(meta) == {
        "server",
        "version",
        "actor",
        "temporary_actor",
        "schema_version",
    }
    assert meta["server"] == "task-tree"
    assert meta["schema_version"] == 3
    return payload


def _error(result: Any, code: str) -> dict[str, Any]:
    assert result.is_error is True
    payload = _payload(result)
    assert payload["ok"] is False
    assert payload["error"]["code"] == code
    assert payload["error"]["message"]
    assert payload["meta"]["server"] == "task-tree"
    return payload


def test_tools_list_exposes_a_compact_annotated_contract(tmp_path: Path) -> None:
    workspace, _ = _init_workspace(tmp_path)
    server = build_server(workspace=workspace, actor="alice")

    tools = _run(server.list_tools())

    assert [tool.name for tool in tools] == EXPECTED_TOOL_NAMES
    for tool in tools:
        schema = tool.input_schema
        properties = schema["properties"]

        assert tool.description
        assert set(properties) == EXPECTED_PARAMETERS[tool.name]
        assert schema.get("required", []) == EXPECTED_REQUIRED[tool.name]
        assert "actor" not in properties
        assert "workspace" not in properties
        for spec in properties.values():
            assert spec["description"]

        annotations = tool.annotations
        assert annotations is not None
        assert annotations.read_only_hint is (tool.name in READ_TOOLS)
        assert annotations.idempotent_hint is (
            tool.name in READ_TOOLS or tool.name in IDEMPOTENT_WRITE_TOOLS
        )
        assert annotations.destructive_hint is (tool.name in DESTRUCTIVE_WRITE_TOOLS)
        assert annotations.open_world_hint is False
    descriptions = {tool.name: tool.description for tool in tools}
    assert "one-way transition" in descriptions["leaf_promote"]
    assert "no-op" in descriptions["branch_restore"]
    overview_schema = tools[EXPECTED_TOOL_NAMES.index("tree_overview")].input_schema
    sort_schema = overview_schema["properties"]["sort"]
    assert sort_schema["enum"] == ["created", "recent"]
    assert sort_schema["default"] == "created"
    assert "whole-subtree" in sort_schema["description"]
    leaf_statuses_schema = overview_schema["properties"]["leaf_statuses"]
    assert any(
        option.get("type") == "array" and option.get("items", {}).get("type") == "string"
        for option in leaf_statuses_schema.get("anyOf", [])
    )
    assert leaf_statuses_schema["default"] is None
    assert "whole visible subtree" in leaf_statuses_schema["description"]
    leaf_schema = tools[EXPECTED_TOOL_NAMES.index("leaf_list")].input_schema
    leaf_sort_schema = leaf_schema["properties"]["sort"]
    assert leaf_sort_schema["enum"] == [
        "created",
        "created_desc",
        "updated",
        "updated_asc",
        "title",
        "parent_title",
        "closed",
        "closed_asc",
        "lease_expires_asc",
    ]
    assert leaf_sort_schema["default"] == "created"
    assert "latest leaf update" in leaf_sort_schema["description"]
    assert "least recently updated" in leaf_sort_schema["description"]
    assert "Unicode code-point order" in leaf_sort_schema["description"]
    assert "locale, pinyin or numeric-natural" in leaf_sort_schema["description"]
    assert "latest terminal finish" in leaf_sort_schema["description"]
    assert "closed_asc puts dated leaves first" in leaf_sort_schema["description"]
    assert "earliest comes first" in leaf_sort_schema["description"]
    assert "both then put leaves without closed_at last" in leaf_sort_schema["description"]
    assert (
        "lease_expires_asc puts leaves with a current active claim first"
        in (leaf_sort_schema["description"])
    )
    assert (
        "parent_title groups filtered leaves ascending by that same fold "
        "of their direct parent branch's current title" in leaf_sort_schema["description"]
    )
    assert "preserving creation order within each group" in leaf_sort_schema["description"]
    assert "without rewriting titles" in leaf_sort_schema["description"]
    title_contains_schema = leaf_schema["properties"]["title_contains"]
    assert title_contains_schema["default"] is None
    assert "NFKC" in title_contains_schema["description"]
    assert "contiguous substring" in title_contains_schema["description"]
    parent_title_contains_schema = leaf_schema["properties"]["parent_title_contains"]
    assert parent_title_contains_schema["default"] is None
    assert "direct parent branch's current title" in parent_title_contains_schema["description"]
    assert "NFKC" in parent_title_contains_schema["description"]
    assert "Ancestors" in parent_title_contains_schema["description"]
    assert "combines with" in parent_title_contains_schema["description"]
    since_schema = leaf_schema["properties"]["updated_since"]
    before_schema = leaf_schema["properties"]["updated_before"]
    assert since_schema["default"] is None
    assert before_schema["default"] is None
    assert "explicit UTC offset" in since_schema["description"]
    assert "truncated to milliseconds" in since_schema["description"]
    assert "half-open [since, before) window" in since_schema["description"]
    assert "strictly before" in before_schema["description"]
    assert "truncated to milliseconds" in before_schema["description"]
    assert "Does not inspect claim expiry" in before_schema["description"]
    closed_since_schema = leaf_schema["properties"]["closed_since"]
    closed_before_schema = leaf_schema["properties"]["closed_before"]
    assert closed_since_schema["default"] is None
    assert closed_before_schema["default"] is None
    assert "currently done or dropped" in closed_since_schema["description"]
    assert "derived closed_at" in closed_since_schema["description"]
    assert "half-open [since, before) window" in closed_since_schema["description"]
    assert "Reopened, promoted or open" in closed_since_schema["description"]
    assert "strictly before" in closed_before_schema["description"]
    assert "current terminal state only" in closed_before_schema["description"]
    unclaimed_schema = leaf_schema["properties"]["unclaimed"]
    assert unclaimed_schema["default"] is False
    assert "unexpired" in unclaimed_schema["description"]
    assert "AND-combined" in unclaimed_schema["description"]
    claimable_schema = leaf_schema["properties"]["claimable"]
    assert claimable_schema["default"] is False
    assert "effective_status" in claimable_schema["description"]
    assert "include_archived=true" in claimable_schema["description"]
    assert "Unlike unclaimed" in claimable_schema["description"]
    assert "title_contains" in tools[EXPECTED_TOOL_NAMES.index("leaf_list")].description
    assert "parent_title_contains" in tools[EXPECTED_TOOL_NAMES.index("leaf_list")].description
    assert "direct parent branch only" in tools[EXPECTED_TOOL_NAMES.index("leaf_list")].description
    assert "sort='title'" in tools[EXPECTED_TOOL_NAMES.index("leaf_list")].description
    assert "unclaimed=true" in tools[EXPECTED_TOOL_NAMES.index("leaf_list")].description
    assert "claimable=true" in tools[EXPECTED_TOOL_NAMES.index("leaf_list")].description


def test_doc_excerpt_returns_windows_and_errors_through_mcp(tmp_path: Path) -> None:
    workspace, root_id = _init_workspace(tmp_path)
    db_path = workspace / ".task-tree" / "tree.db"
    with TaskTree.open(db_path, actor="owner") as tree:
        created = tree.doc_create(
            root_id,
            title="Long guide",
            content="header\nkeep one\nold\nkeep two\nfooter\n",
        )
        document_id = created["document"]["id"]
        tree.doc_revise(
            document_id,
            base_revision=1,
            title="Long guide revised",
            content="header\nkeep one\nnew\nkeep two\nfooter\n",
        )
        archived_branch = tree.branch_add(root_id, title="Archived notes")
        archived_doc = tree.doc_create(
            archived_branch["id"], title="Old notes", content="secret\nkept\n"
        )
        archived_document_id = archived_doc["document"]["id"]
        tree.branch_archive(archived_branch["id"])
        before = tree.export_snapshot()["data"]

    async def scenario() -> None:
        server = build_server(workspace=workspace, actor="alice")

        async def call(name: str, **arguments: Any) -> Any:
            return await server.call_tool(name, arguments)

        first = _success(
            await call(
                "doc_excerpt",
                document_id=document_id,
                revision_no=1,
                start_line=2,
                max_lines=2,
            )
        )["data"]
        assert first["document"]["id"] == document_id
        assert first["revision"]["revision_no"] == 1
        assert "content" not in first["revision"]
        assert first["latest_revision"] == 2
        assert first["is_latest"] is False
        assert first["content"] == "keep one\nold"
        assert first["start_line"] == 2
        assert first["end_line"] == 3
        assert first["returned_lines"] == 2
        assert first["total_lines"] == 5
        assert first["omitted_lines"] == 3
        assert first["has_more"] is True
        assert first["next_start_line"] == 4

        second = _success(
            await call(
                "doc_excerpt",
                document_id=document_id,
                revision_no=1,
                start_line=first["next_start_line"],
                max_lines=2,
            )
        )["data"]
        assert second["content"] == "keep two\nfooter"
        assert second["start_line"] == 4
        assert second["end_line"] == 5
        assert second["returned_lines"] == 2
        assert second["omitted_lines"] == 3
        assert second["has_more"] is False
        assert second["next_start_line"] is None

        latest = _success(await call("doc_excerpt", document_id=document_id))["data"]
        assert latest["revision"]["revision_no"] == 2
        assert latest["is_latest"] is True
        assert latest["content"] == "header\nkeep one\nnew\nkeep two\nfooter"
        assert latest["start_line"] == 1
        assert latest["end_line"] == 5
        assert latest["max_lines"] == 80
        assert latest["omitted_lines"] == 0
        assert latest["has_more"] is False

        beyond = _error(
            await call("doc_excerpt", document_id=document_id, start_line=6),
            "INVALID_ARGUMENT",
        )
        assert beyond["error"]["details"]["field"] == "start_line"
        archived = _error(
            await call("doc_excerpt", document_id=archived_document_id),
            "ARCHIVED",
        )
        assert archived["error"]["details"] == {"node_id": archived_branch["id"]}
        included = _success(
            await call(
                "doc_excerpt",
                document_id=archived_document_id,
                start_line=2,
                max_lines=1,
                include_archived=True,
            )
        )["data"]
        assert included["content"] == "kept"
        assert included["returned_lines"] == 1

    _run(scenario())

    with TaskTree.open(db_path, actor="owner") as tree:
        assert tree.export_snapshot()["data"] == before


def test_leaf_list_include_details_through_mcp(tmp_path: Path) -> None:
    workspace, root_id = _init_workspace(tmp_path)
    db_path = workspace / ".task-tree" / "tree.db"
    rich_brief = "第一行  \n\n  第二行\t结束\n尾行 😀\u2028仍是说明"
    rich_criteria = "条件 A  \n  条件 B"
    with TaskTree.open(db_path, actor="seed") as tree:
        branch = tree.branch_add(root_id, title="MCP details queue")
        sparse = tree.leaf_add(branch["id"], title="alpha sparse")
        rich = tree.leaf_add(
            branch["id"],
            title="beta detailed",
            brief=f"\t{rich_brief}\n",
            done_criteria=f"{rich_criteria}\n",
        )
        claim = tree.leaf_claim(sparse["id"])
    with sqlite3.connect(db_path) as conn:
        counts = {
            table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            for table in ("nodes", "claims", "outputs", "sediments", "events")
        }

    server = build_server(workspace=workspace, actor="mcp-details-reader")
    tools = _run(server.list_tools())
    leaf_list_tool = next(tool for tool in tools if tool.name == "leaf_list")
    details_schema = leaf_list_tool.input_schema["properties"]["include_details"]
    assert details_schema["type"] == "boolean"
    assert details_schema["default"] is False
    assert "verbatim" in details_schema["description"]
    assert "not bound to the cursor" in details_schema["description"]
    assert "brief and done_criteria" in leaf_list_tool.description

    async def scenario() -> None:
        async def call(name: str, **arguments: Any) -> Any:
            return await server.call_tool(name, arguments)

        compact = _success(await call("leaf_list", sort="title"))["data"]
        detailed = _success(await call("leaf_list", sort="title", include_details=True))["data"]
        assert [item["id"] for item in compact["leaves"]] == [sparse["id"], rich["id"]]
        assert [item["id"] for item in detailed["leaves"]] == [sparse["id"], rich["id"]]
        assert all(
            "brief" not in item and "done_criteria" not in item for item in compact["leaves"]
        )
        for key in (
            "project",
            "schema_version",
            "total_matches",
            "limit",
            "filters",
            "sort",
            "truncated",
            "next_cursor",
        ):
            assert detailed[key] == compact[key]
        by_id = {item["id"]: item for item in detailed["leaves"]}
        assert by_id[sparse["id"]]["brief"] == ""
        assert by_id[sparse["id"]]["done_criteria"] is None
        assert by_id[sparse["id"]]["active_claim"] == {
            "actor": "seed",
            "expires_at": claim["expires_at"],
        }
        assert by_id[rich["id"]]["brief"] == rich_brief
        assert by_id[rich["id"]]["done_criteria"] == rich_criteria
        serialized = json.dumps(detailed, ensure_ascii=False)
        assert claim["claim_id"] not in serialized
        assert '"fence"' not in serialized

        first_compact = _success(await call("leaf_list", sort="title", limit=1))["data"]
        first_detailed = _success(
            await call("leaf_list", sort="title", limit=1, include_details=True)
        )["data"]
        assert [item["id"] for item in first_detailed["leaves"]] == [sparse["id"]]
        assert first_detailed["next_cursor"] == first_compact["next_cursor"]
        assert first_detailed["leaves"][0]["brief"] == ""
        assert first_detailed["leaves"][0]["done_criteria"] is None
        continuation = first_detailed["next_cursor"]
        assert continuation is not None
        second_compact = _success(
            await call("leaf_list", sort="title", limit=1, cursor=continuation)
        )["data"]
        second_detailed = _success(
            await call(
                "leaf_list",
                sort="title",
                limit=1,
                cursor=continuation,
                include_details=True,
            )
        )["data"]
        assert [item["id"] for item in second_compact["leaves"]] == [rich["id"]]
        assert "brief" not in second_compact["leaves"][0]
        assert "done_criteria" not in second_compact["leaves"][0]
        assert [item["id"] for item in second_detailed["leaves"]] == [rich["id"]]
        assert second_detailed["leaves"][0]["brief"] == rich_brief
        assert second_detailed["leaves"][0]["done_criteria"] == rich_criteria
        assert second_detailed["total_matches"] == second_compact["total_matches"] == 2
        assert second_detailed["truncated"] is False
        assert second_detailed["next_cursor"] is None

    _run(scenario())
    with sqlite3.connect(db_path) as conn:
        after = {
            table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            for table in ("nodes", "claims", "outputs", "sediments", "events")
        }
    assert after == counts


def test_leaf_list_status_counts_through_mcp(tmp_path: Path) -> None:
    workspace, root_id = _init_workspace(tmp_path)
    db_path = workspace / ".task-tree" / "tree.db"
    expected = {
        "open": 1,
        "in_progress": 1,
        "blocked": 1,
        "done": 1,
        "dropped": 1,
    }
    with TaskTree.open(db_path, actor="seed") as tree:
        branch = tree.branch_add(root_id, title="MCP counted queue")
        idle = tree.leaf_add(branch["id"], title="Idle")
        active = tree.leaf_add(branch["id"], title="Active")
        tree.leaf_claim(active["id"])
        blocked = tree.leaf_add(branch["id"], title="Blocked")
        tree.leaf_block(blocked["id"], reason="Waiting for input")
        done = tree.leaf_add(branch["id"], title="Done")
        done_claim = tree.leaf_claim(done["id"])
        tree.leaf_finish(
            done["id"],
            claim_id=done_claim["claim_id"],
            fence=done_claim["fence"],
            outcome="done",
        )
        dropped = tree.leaf_add(branch["id"], title="Dropped")
        dropped_claim = tree.leaf_claim(dropped["id"])
        tree.leaf_finish(
            dropped["id"],
            claim_id=dropped_claim["claim_id"],
            fence=dropped_claim["fence"],
            outcome="dropped",
        )
        archived_branch = tree.branch_add(root_id, title="MCP archived counts")
        tree.leaf_add(archived_branch["id"], title="Archived idle")
        tree.branch_archive(archived_branch["id"])
    with sqlite3.connect(db_path) as conn:
        counts = {
            table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            for table in ("nodes", "claims", "outputs", "sediments", "events")
        }

    server = build_server(workspace=workspace, actor="mcp-counts-reader")
    tools = _run(server.list_tools())
    leaf_list_tool = next(tool for tool in tools if tool.name == "leaf_list")
    assert "status_counts" in leaf_list_tool.description
    assert "before pagination" in leaf_list_tool.description
    assert "do not change with sort, limit, cursor or include_details" in (
        leaf_list_tool.description
    )

    async def scenario() -> None:
        async def call(name: str, **arguments: Any) -> Any:
            return await server.call_tool(name, arguments)

        plain = _success(await call("leaf_list"))["data"]
        detailed = _success(await call("leaf_list", include_details=True))["data"]
        assert plain["total_matches"] == detailed["total_matches"] == 5
        assert list(plain["status_counts"]) == [
            "open",
            "in_progress",
            "blocked",
            "done",
            "dropped",
        ]
        assert plain["status_counts"] == detailed["status_counts"] == expected
        assert [item["id"] for item in plain["leaves"]] == [
            idle["id"],
            active["id"],
            blocked["id"],
            done["id"],
            dropped["id"],
        ]
        assert all("brief" not in item and "done_criteria" not in item for item in plain["leaves"])
        assert all("brief" in item and "done_criteria" in item for item in detailed["leaves"])

        first = _success(await call("leaf_list", sort="title", limit=2, include_archived=True))[
            "data"
        ]
        assert first["truncated"] is True
        assert first["total_matches"] == 6
        assert first["status_counts"] == {**expected, "open": 2}
        continuation = first["next_cursor"]
        assert continuation is not None
        second = _success(
            await call(
                "leaf_list",
                sort="title",
                limit=2,
                cursor=continuation,
                include_archived=True,
            )
        )["data"]
        assert second["status_counts"] == first["status_counts"]
        assert second["total_matches"] == first["total_matches"]
        assert {item["id"] for item in first["leaves"]}.isdisjoint(
            item["id"] for item in second["leaves"]
        )

        selected = _success(await call("leaf_list", statuses=["blocked", "in_progress"]))["data"]
        assert selected["total_matches"] == 2
        assert selected["status_counts"] == {
            "open": 0,
            "in_progress": 1,
            "blocked": 1,
            "done": 0,
            "dropped": 0,
        }
        claimable = _success(await call("leaf_list", claimable=True))["data"]
        assert claimable["total_matches"] == 1
        assert claimable["status_counts"] == {
            "open": 1,
            "in_progress": 0,
            "blocked": 0,
            "done": 0,
            "dropped": 0,
        }
        empty = _success(await call("leaf_list", title_contains="missing title"))["data"]
        assert empty["total_matches"] == 0
        assert empty["status_counts"] == {status: 0 for status in expected}
        assert "claim_id" not in json.dumps([plain, detailed, first, second])
        assert '"fence"' not in json.dumps([plain, detailed, first, second])

    _run(scenario())
    with sqlite3.connect(db_path) as conn:
        after = {
            table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            for table in ("nodes", "claims", "outputs", "sediments", "events")
        }
    assert after == counts


def test_doc_find_returns_bounded_matching_lines_and_errors_through_mcp(tmp_path: Path) -> None:
    workspace, root_id = _init_workspace(tmp_path)
    db_path = workspace / ".task-tree" / "tree.db"
    with TaskTree.open(db_path, actor="owner") as tree:
        created = tree.doc_create(
            root_id,
            title="Find guide",
            content="Intro\nKeep ALPHA here\nplain\nAnother alpha line\nALPHA final\n",
        )
        document_id = created["document"]["id"]
        tree.doc_revise(
            document_id,
            base_revision=1,
            title="Find guide revised",
            content="alpha latest\nsame\n",
        )
        archived_branch = tree.branch_add(root_id, title="Archived notes")
        archived_doc = tree.doc_create(
            archived_branch["id"], title="Old notes", content="secret\nalpha kept\n"
        )
        archived_document_id = archived_doc["document"]["id"]
        tree.branch_archive(archived_branch["id"])
        before = tree.export_snapshot()["data"]

    async def scenario() -> None:
        server = build_server(workspace=workspace, actor="alice")

        async def call(name: str, **arguments: Any) -> Any:
            return await server.call_tool(name, arguments)

        first = _success(
            await call(
                "doc_find",
                document_id=document_id,
                query="  alpha  ",
                revision_no=1,
                start_line=1,
                limit=2,
            )
        )["data"]
        assert first["document"]["id"] == document_id
        assert first["revision"]["revision_no"] == 1
        assert "content" not in first["revision"]
        assert first["latest_revision"] == 2
        assert first["is_latest"] is False
        assert first["query"] == "alpha"
        assert first["start_line"] == 1
        assert first["limit"] == 2
        assert first["context_lines"] == 0
        assert first["total_lines"] == 5
        assert first["total_matches"] == 3
        assert first["matches"] == [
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
        assert first["returned_matches"] == 2
        assert first["omitted_matches"] == 1
        assert first["has_more"] is True
        assert first["next_start_line"] == 5

        second = _success(
            await call(
                "doc_find",
                document_id=document_id,
                query="alpha",
                revision_no=first["revision"]["revision_no"],
                start_line=first["next_start_line"],
                limit=2,
            )
        )["data"]
        assert second["matches"] == [
            {
                "line_no": 5,
                "snippet": "ALPHA final",
                "context_before": [],
                "context_after": [],
            }
        ]
        assert second["returned_matches"] == 1
        assert second["total_matches"] == 1
        assert second["omitted_matches"] == 0
        assert second["has_more"] is False
        assert second["next_start_line"] is None

        latest = _success(await call("doc_find", document_id=document_id, query="alpha"))["data"]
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
        assert latest["limit"] == 20
        assert latest["has_more"] is False

        invalid = _error(
            await call("doc_find", document_id=document_id, query="alpha", limit=0),
            "INVALID_ARGUMENT",
        )
        assert invalid["error"]["details"]["field"] == "limit"
        invalid_context = _error(
            await call("doc_find", document_id=document_id, query="alpha", context_lines=6),
            "INVALID_ARGUMENT",
        )
        assert invalid_context["error"]["details"]["field"] == "context_lines"
        beyond = _error(
            await call("doc_find", document_id=document_id, query="alpha", start_line=6),
            "INVALID_ARGUMENT",
        )
        assert beyond["error"]["details"]["field"] == "start_line"
        archived = _error(
            await call("doc_find", document_id=archived_document_id, query="alpha"),
            "ARCHIVED",
        )
        assert archived["error"]["details"] == {"node_id": archived_branch["id"]}
        included = _success(
            await call(
                "doc_find",
                document_id=archived_document_id,
                query="ALPHA",
                start_line=2,
                limit=1,
                include_archived=True,
            )
        )["data"]
        assert included["matches"] == [
            {
                "line_no": 2,
                "snippet": "alpha kept",
                "context_before": [],
                "context_after": [],
            }
        ]
        assert included["returned_matches"] == 1

        contextual = _success(
            await call(
                "doc_find",
                document_id=document_id,
                query="alpha",
                revision_no=1,
                limit=2,
                context_lines=1,
            )
        )["data"]
        assert contextual["context_lines"] == 1
        assert contextual["total_matches"] == 3
        assert contextual["returned_matches"] == 2
        assert contextual["omitted_matches"] == 1
        assert contextual["next_start_line"] == 5
        assert contextual["matches"] == [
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

    _run(scenario())
    with TaskTree.open(db_path, actor="owner") as tree:
        assert tree.export_snapshot()["data"] == before


def test_doc_outline_returns_heading_pages_and_errors_through_mcp(tmp_path: Path) -> None:
    workspace, root_id = _init_workspace(tmp_path)
    db_path = workspace / ".task-tree" / "tree.db"
    with TaskTree.open(db_path, actor="owner") as tree:
        created = tree.doc_create(
            root_id,
            title="Outline guide",
            content="# Guide\n\n```\n# hidden\n```\n## Scope\n### Detail\nSetext section\n==============\n",
        )
        document_id = created["document"]["id"]
        tree.doc_revise(document_id, base_revision=1, title="Latest", content="# Latest\n")
        archived_branch = tree.branch_add(root_id, title="Archived outline")
        archived_document = tree.doc_create(
            archived_branch["id"], title="Old outline", content="# Old\n## Kept\n"
        )
        archived_document_id = archived_document["document"]["id"]
        tree.branch_archive(archived_branch["id"])
        before = tree.export_snapshot()["data"]

    async def scenario() -> None:
        server = build_server(workspace=workspace, actor="alice")

        async def call(name: str, **arguments: Any) -> Any:
            return await server.call_tool(name, arguments)

        page = _success(
            await call(
                "doc_outline",
                document_id=document_id,
                revision_no=1,
                limit=1,
            )
        )["data"]
        assert page["document"]["id"] == document_id
        assert page["revision"]["revision_no"] == 1
        assert "content" not in page["revision"]
        assert page["latest_revision"] == 2
        assert page["is_latest"] is False
        assert page["start_line"] == 1
        assert page["limit"] == 1
        assert page["min_level"] == 1
        assert page["max_level"] == 6
        assert page["headings"] == [
            {
                "line_no": 1,
                "level": 1,
                "title": "Guide",
                "parent_line_no": None,
                "section_end_line": 7,
            }
        ]
        assert page["total_lines"] == 9
        assert page["total_headings"] == 4
        assert page["returned_headings"] == 1
        assert page["omitted_headings"] == 3
        assert page["has_more"] is True
        assert page["next_start_line"] == 2

        tail = _success(
            await call(
                "doc_outline",
                document_id=document_id,
                revision_no=1,
                start_line=page["next_start_line"],
                limit=3,
            )
        )["data"]
        assert tail["headings"] == [
            {
                "line_no": 6,
                "level": 2,
                "title": "Scope",
                "parent_line_no": 1,
                "section_end_line": 7,
            },
            {
                "line_no": 7,
                "level": 3,
                "title": "Detail",
                "parent_line_no": 6,
                "section_end_line": 7,
            },
            {
                "line_no": 8,
                "level": 1,
                "title": "Setext section",
                "parent_line_no": None,
                "section_end_line": 9,
            },
        ]
        assert tail["total_headings"] == 3
        assert tail["returned_headings"] == 3
        assert tail["omitted_headings"] == 0
        assert tail["has_more"] is False
        assert tail["next_start_line"] is None

        latest = _success(await call("doc_outline", document_id=document_id))["data"]
        assert latest["revision"]["revision_no"] == 2
        assert latest["is_latest"] is True
        assert latest["limit"] == 20
        assert latest["headings"] == [
            {
                "line_no": 1,
                "level": 1,
                "title": "Latest",
                "parent_line_no": None,
                "section_end_line": 1,
            }
        ]

        filtered = _success(
            await call(
                "doc_outline",
                document_id=document_id,
                revision_no=1,
                min_level=2,
                max_level=3,
                limit=1,
            )
        )["data"]
        assert filtered["min_level"] == 2
        assert filtered["max_level"] == 3
        assert filtered["headings"] == [
            {
                "line_no": 6,
                "level": 2,
                "title": "Scope",
                "parent_line_no": 1,
                "section_end_line": 7,
            }
        ]
        assert filtered["total_headings"] == 2
        assert filtered["returned_headings"] == 1
        assert filtered["omitted_headings"] == 1
        assert filtered["has_more"] is True
        assert filtered["next_start_line"] == 7
        resumed = _success(
            await call(
                "doc_outline",
                document_id=document_id,
                revision_no=1,
                start_line=filtered["next_start_line"],
                min_level=2,
                max_level=3,
                limit=1,
            )
        )["data"]
        assert resumed["headings"] == [
            {
                "line_no": 7,
                "level": 3,
                "title": "Detail",
                "parent_line_no": 6,
                "section_end_line": 7,
            }
        ]
        assert resumed["total_headings"] == 1
        assert resumed["has_more"] is False

        for field, kwargs in (
            ("document_id", {"document_id": "not-a-document"}),
            ("limit", {"limit": 101}),
            ("start_line", {"start_line": 99}),
            ("min_level", {"min_level": 0}),
            ("min_level", {"min_level": 7}),
            ("max_level", {"max_level": 0}),
            ("max_level", {"max_level": 7}),
            ("min_level", {"min_level": 3, "max_level": 2}),
        ):
            arguments = {"document_id": document_id, **kwargs}
            invalid = _error(
                await call("doc_outline", **arguments),
                "INVALID_ARGUMENT",
            )
            assert invalid["error"]["details"]["field"] == field
        archived = _error(
            await call("doc_outline", document_id=archived_document_id),
            "ARCHIVED",
        )
        assert archived["error"]["details"] == {"node_id": archived_branch["id"]}
        included = _success(
            await call(
                "doc_outline",
                document_id=archived_document_id,
                include_archived=True,
            )
        )["data"]
        assert included["headings"] == [
            {
                "line_no": 1,
                "level": 1,
                "title": "Old",
                "parent_line_no": None,
                "section_end_line": 2,
            },
            {"line_no": 2, "level": 2, "title": "Kept", "parent_line_no": 1, "section_end_line": 2},
        ]

    _run(scenario())
    with TaskTree.open(db_path, actor="owner") as tree:
        assert tree.export_snapshot()["data"] == before


def test_output_and_sediment_get_through_mcp(tmp_path: Path) -> None:
    workspace, root_id = _init_workspace(tmp_path)

    async def scenario() -> None:
        server = build_server(workspace=workspace, actor="alice")

        async def call(name: str, **arguments: Any) -> Any:
            return await server.call_tool(name, arguments)

        branch = _success(await call("branch_add", parent_id=root_id, title="Record branch"))[
            "data"
        ]
        leaf = _success(await call("leaf_add", parent_id=branch["id"], title="Record work"))["data"]
        claim = _success(await call("leaf_claim", leaf_id=leaf["id"]))["data"]
        output = _success(
            await call(
                "output_add",
                leaf_id=leaf["id"],
                claim_id=claim["claim_id"],
                fence=claim["fence"],
                kind="finding",
                title="Full record",
                summary="Complete summary line one.\nLine two stays intact.",
                ref="reports/full-record.md",
            )
        )["data"]
        root_sediment = _success(
            await call(
                "sediment_add",
                target_node_id=root_id,
                source_node_id=leaf["id"],
                source_output_id=output["id"],
                summary="Reusable root conclusion.",
            )
        )["data"]
        branch_sediment = _success(
            await call(
                "sediment_add",
                target_node_id=branch["id"],
                source_node_id=leaf["id"],
                source_output_id=output["id"],
                summary="Reusable branch conclusion.",
            )
        )["data"]

        got_output = _success(await call("output_get", output_id=output["id"]))
        assert got_output["data"] == {"output": output}
        assert "claim_id" not in json.dumps(got_output["data"])
        assert '"fence"' not in json.dumps(got_output["data"])
        got_root = _success(await call("sediment_get", sediment_id=root_sediment["id"]))
        assert got_root["data"] == {"sediment": root_sediment}
        got_branch = _success(
            await call(
                "sediment_get",
                sediment_id=branch_sediment["id"],
                include_archived=False,
            )
        )
        assert got_branch["data"] == {"sediment": branch_sediment}

        _error(await call("output_get", output_id="not-an-id"), "INVALID_ARGUMENT")
        _error(await call("output_get", output_id=str(uuid.uuid4())), "NOT_FOUND")
        _error(await call("sediment_get", sediment_id="not-an-id"), "INVALID_ARGUMENT")
        _error(await call("sediment_get", sediment_id=str(uuid.uuid4())), "NOT_FOUND")

        _success(
            await call(
                "leaf_finish",
                leaf_id=leaf["id"],
                claim_id=claim["claim_id"],
                fence=claim["fence"],
                outcome="done",
            )
        )
        _success(await call("branch_archive", branch_id=branch["id"]))

        archived_output = _error(
            await call("output_get", output_id=output["id"]),
            "ARCHIVED",
        )
        assert archived_output["error"]["details"] == {"node_id": leaf["id"]}
        archived_sediment = _error(
            await call("sediment_get", sediment_id=branch_sediment["id"]),
            "ARCHIVED",
        )
        assert archived_sediment["error"]["details"] == {"node_id": branch["id"]}

        included_output = _success(
            await call("output_get", output_id=output["id"], include_archived=True)
        )
        assert included_output["data"] == {"output": output}
        included_sediment = _success(
            await call("sediment_get", sediment_id=branch_sediment["id"], include_archived=True)
        )
        assert included_sediment["data"] == {"sediment": branch_sediment}
        # The root target remains visible even when the evidence source is archived.
        assert _success(await call("sediment_get", sediment_id=root_sediment["id"]))["data"] == {
            "sediment": root_sediment
        }

    _run(scenario())


def test_leaf_list_work_queue_through_mcp(tmp_path: Path) -> None:
    workspace, root_id = _init_workspace(tmp_path)

    async def scenario() -> None:
        server = build_server(workspace=workspace, actor="alice")

        async def call(name: str, **arguments: Any) -> Any:
            return await server.call_tool(name, arguments)

        branch = _success(await call("branch_add", parent_id=root_id, title="Work queue branch"))[
            "data"
        ]
        active_leaf = _success(
            await call("leaf_add", parent_id=branch["id"], title="Active alice leaf")
        )["data"]
        blocked_leaf = _success(
            await call("leaf_add", parent_id=branch["id"], title="Blocked leaf")
        )["data"]
        other_branch = _success(await call("branch_add", parent_id=root_id, title="Other branch"))[
            "data"
        ]
        other_leaf = _success(
            await call("leaf_add", parent_id=other_branch["id"], title="Open other leaf")
        )["data"]
        claim = _success(await call("leaf_claim", leaf_id=active_leaf["id"]))["data"]
        _success(await call("leaf_block", leaf_id=blocked_leaf["id"], reason="Waiting for review"))

        active = _success(await call("leaf_list", status="in_progress"))["data"]
        assert [item["id"] for item in active["leaves"]] == [active_leaf["id"]]
        assert active["total_matches"] == 1
        assert active["filters"] == {
            "status": "in_progress",
            "statuses": ["in_progress"],
            "claimed_by": None,
            "unclaimed": False,
            "claimed": False,
            "claimable": False,
            "branch_id": None,
            "title_contains": None,
            "parent_title_contains": None,
            "created_since": None,
            "created_before": None,
            "updated_since": None,
            "updated_before": None,
            "closed_since": None,
            "closed_before": None,
            "lease_expires_before": None,
            "include_archived": False,
        }
        item = active["leaves"][0]
        assert item["effective_status"] == "in_progress"
        assert item["parent_title"] == "Work queue branch"
        assert item["active_claim"] == {
            "actor": "alice",
            "expires_at": claim["expires_at"],
        }
        unfinished = _success(
            await call("leaf_list", statuses=["blocked", "in_progress", "blocked"])
        )["data"]
        assert [item["id"] for item in unfinished["leaves"]] == [
            active_leaf["id"],
            blocked_leaf["id"],
        ]
        assert unfinished["total_matches"] == 2
        assert unfinished["filters"] == {
            "status": None,
            "statuses": ["in_progress", "blocked"],
            "claimed_by": None,
            "unclaimed": False,
            "claimed": False,
            "claimable": False,
            "branch_id": None,
            "title_contains": None,
            "parent_title_contains": None,
            "created_since": None,
            "created_before": None,
            "updated_since": None,
            "updated_before": None,
            "closed_since": None,
            "closed_before": None,
            "lease_expires_before": None,
            "include_archived": False,
        }
        serialized = json.dumps(active)
        assert "claim_id" not in serialized
        assert '"fence"' not in serialized

        mine = _success(await call("leaf_list", claimed_by="alice"))["data"]
        assert [item["id"] for item in mine["leaves"]] == [active_leaf["id"]]
        nobody = _success(await call("leaf_list", claimed_by="bob"))["data"]
        assert nobody["leaves"] == []
        blocked = _success(
            await call(
                "leaf_list",
                branch_id=branch["id"],
                status="blocked",
                include_archived=False,
            )
        )["data"]
        assert [item["id"] for item in blocked["leaves"]] == [blocked_leaf["id"]]
        assert blocked["leaves"][0]["blocked_reason"] == "Waiting for review"
        assert blocked["leaves"][0]["parent_title"] == "Work queue branch"
        scoped = _success(await call("leaf_list", branch_id=branch["id"]))["data"]
        assert {item["id"] for item in scoped["leaves"]} == {
            active_leaf["id"],
            blocked_leaf["id"],
        }
        assert other_leaf["id"] not in {item["id"] for item in scoped["leaves"]}
        other = _success(await call("leaf_list", branch_id=other_branch["id"]))["data"]
        assert other["leaves"][0]["parent_title"] == "Other branch"

        _error(
            await call("leaf_list", branch_id=active_leaf["id"]),
            "INVALID_NODE_KIND",
        )
        _error(await call("leaf_list", status="pending"), "INVALID_ARGUMENT")
        _error(await call("leaf_list", statuses=[]), "INVALID_ARGUMENT")
        _error(await call("leaf_list", statuses=["pending"]), "INVALID_ARGUMENT")
        _error(
            await call("leaf_list", status="open", statuses=["blocked"]),
            "INVALID_ARGUMENT",
        )
        _error(await call("leaf_list", limit=201), "INVALID_ARGUMENT")

    _run(scenario())


def test_leaf_and_node_cursors_reject_changed_context_through_mcp(tmp_path: Path) -> None:
    workspace, root_id = _init_workspace(tmp_path)

    async def scenario() -> None:
        server = build_server(workspace=workspace, actor="alice")

        async def call(name: str, **arguments: Any) -> Any:
            return await server.call_tool(name, arguments)

        branch = _success(await call("branch_add", parent_id=root_id, title="Cursor branch"))[
            "data"
        ]
        other = _success(await call("branch_add", parent_id=root_id, title="Other branch"))["data"]
        for index in range(3):
            _success(await call("leaf_add", parent_id=branch["id"], title=f"Cursor leaf {index}"))
        _success(await call("leaf_add", parent_id=other["id"], title="Other cursor leaf"))

        first = _success(await call("leaf_list", branch_id=branch["id"], status="open", limit=1))[
            "data"
        ]
        assert first["next_cursor"] is not None
        resumed = _success(
            await call(
                "leaf_list",
                branch_id=branch["id"].upper(),
                statuses=["open"],
                limit=2,
                cursor=first["next_cursor"],
            )
        )["data"]
        assert len(resumed["leaves"]) == 2
        rejected = await call("leaf_list", status="blocked", cursor=first["next_cursor"])
        error = _error(rejected, "INVALID_ARGUMENT")
        assert error["error"]["details"] == {"field": "cursor"}
        assert "first page" in error["error"]["hint"]

        search_first = _success(await call("search", query="cursor leaf", limit=1))["data"]
        assert search_first["next_cursor"] is not None
        error = _error(
            await call("leaf_list", limit=1, cursor=search_first["next_cursor"]),
            "INVALID_ARGUMENT",
        )
        assert "same list operation" in error["error"]["hint"]

        node_first = _success(await call("node_get", node_id=root_id, children_limit=1))["data"]
        assert node_first["children"]["next_cursor"] is not None
        error = _error(
            await call(
                "node_get", node_id=root_id, docs_cursor=node_first["children"]["next_cursor"]
            ),
            "INVALID_ARGUMENT",
        )
        assert error["error"]["details"] == {"field": "docs_cursor"}
        assert "same list operation" in error["error"]["hint"]

    _run(scenario())


def test_resolve_actor_and_workspace_precedence(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("TASK_TREE_ACTOR", raising=False)
    monkeypatch.setenv("TASK_TREE_WORKSPACE", str(tmp_path / "from-env"))
    (tmp_path / "from-env").mkdir()

    assert resolve_actor(" alice ") == ("alice", False)
    first_actor, first_temporary = resolve_actor()
    second_actor, second_temporary = resolve_actor()
    assert first_temporary is True and second_temporary is True
    assert re.fullmatch(r"agent-[0-9a-f]{6}", first_actor)
    assert re.fullmatch(r"agent-[0-9a-f]{6}", second_actor)
    assert first_actor != second_actor

    monkeypatch.setenv("TASK_TREE_ACTOR", "  env-bob  ")
    assert resolve_actor() == ("env-bob", False)
    assert resolve_actor("alice") == ("alice", False)

    monkeypatch.setenv("TASK_TREE_ACTOR", "   ")
    assert resolve_actor()[1] is True
    monkeypatch.setenv("TASK_TREE_ACTOR", "x" * 129)
    with pytest.raises(ValueError):
        resolve_actor()

    for invalid in ["", "   ", "two\nlines", "bad\x00actor", "x" * 129]:
        with pytest.raises(ValueError):
            resolve_actor(invalid)

    monkeypatch.chdir(tmp_path)
    assert resolve_workspace() == (tmp_path / "from-env").resolve()
    explicit = tmp_path / "explicit"
    assert resolve_workspace(explicit) == explicit.resolve()
    assert resolve_workspace(str(explicit)) == explicit.resolve()
    with pytest.raises(ValueError):
        resolve_workspace("   ")

    monkeypatch.setenv("TASK_TREE_WORKSPACE", "   ")
    assert resolve_workspace() == tmp_path.resolve()
    monkeypatch.delenv("TASK_TREE_WORKSPACE")
    assert resolve_workspace() == tmp_path.resolve()


def test_server_identity_is_fixed_and_temporary_identity_is_visible(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    workspace, root_id = _init_workspace(tmp_path)
    monkeypatch.delenv("TASK_TREE_ACTOR", raising=False)
    monkeypatch.setenv("TASK_TREE_WORKSPACE", str(tmp_path / "must-not-win"))

    async def scenario() -> None:
        stable = build_server(workspace=workspace, actor="  alice  ")
        assert isinstance(stable, TaskTreeMCPServer)
        assert stable.workspace == workspace.resolve()
        assert stable.actor == "alice"
        assert stable.temporary_actor is False

        overview = _success(await stable.call_tool("tree_overview", {}))
        assert overview["meta"]["actor"] == "alice"
        assert overview["meta"]["temporary_actor"] is False

        created = _success(
            await stable.call_tool("branch_add", {"parent_id": root_id, "title": "Alpha"})
        )
        assert created["data"]["created_by"] == "alice"

        spoofed = await stable.call_tool(
            "branch_add",
            {"parent_id": root_id, "title": "Spoofed", "actor": "mallory"},
        )
        error = _error(spoofed, "INVALID_ARGUMENT")
        assert error["error"]["details"]["unexpected"] == ["actor"]
        assert "configured on the server" in error["error"]["hint"]
        root = _success(await stable.call_tool("node_get", {"node_id": root_id}))
        assert [child["title"] for child in root["data"]["children"]["items"]] == ["Alpha"]

        temporary = build_server(workspace=workspace, actor=None)
        assert temporary.temporary_actor is True
        assert re.fullmatch(r"agent-[0-9a-f]{6}", temporary.actor)
        assert "NO configured actor" in temporary.instructions

        temporary_overview = _success(await temporary.call_tool("tree_overview", {}))
        assert temporary_overview["meta"]["actor"] == temporary.actor
        assert temporary_overview["meta"]["temporary_actor"] is True

        branch = _success(
            await temporary.call_tool(
                "branch_add", {"parent_id": root_id, "title": "Temporary work"}
            )
        )
        assert branch["data"]["created_by"] == temporary.actor
        leaf = _success(
            await temporary.call_tool(
                "leaf_add", {"parent_id": branch["data"]["id"], "title": "Temp leaf"}
            )
        )
        claim = _success(await temporary.call_tool("leaf_claim", {"leaf_id": leaf["data"]["id"]}))
        detail = _success(await temporary.call_tool("node_get", {"node_id": leaf["data"]["id"]}))
        assert detail["data"]["effective_status"] == "in_progress"
        assert detail["data"]["active_claim"]["actor"] == temporary.actor
        assert "claim_id" not in detail["data"]["active_claim"]
        assert "fence" not in detail["data"]["active_claim"]
        assert claim["data"]["claim_id"]
        assert claim["data"]["actor"] == temporary.actor

    _run(scenario())


def test_all_tools_workflow_guards_and_persistence(tmp_path: Path) -> None:
    workspace, root_id = _init_workspace(tmp_path)
    state: dict[str, str] = {}

    async def scenario() -> None:
        server = build_server(workspace=workspace, actor="alice")
        bob = build_server(workspace=workspace, actor="bob")

        async def call(name: str, **arguments: Any) -> Any:
            return await server.call_tool(name, arguments)

        overview = _success(await call("tree_overview"))
        assert overview["data"]["project"]["root_node_id"] == root_id
        assert overview["data"]["project"]["name"] == "MCP test"
        assert overview["meta"]["actor"] == "alice"

        plan = _success(
            await call("branch_add", parent_id=root_id, title="Plan", brief="Workstream")
        )["data"]
        assert plan["kind"] == "branch"
        assert plan["created_by"] == "alice"

        leaf = _success(
            await call(
                "leaf_add",
                parent_id=plan["id"],
                title="Write tests",
                brief="Initial brief",
                done_criteria="All tests green",
            )
        )["data"]
        leaf_id = leaf["id"]
        assert leaf["kind"] == "leaf"
        assert leaf["status"] == "open"
        assert leaf["effective_status"] == "open"
        assert leaf["revision"] == 1
        assert leaf["done_criteria"] == "All tests green"

        edited = _success(
            await call(
                "leaf_edit",
                leaf_id=leaf_id,
                revision=leaf["revision"],
                title="Write integration tests",
            )
        )["data"]
        assert edited["title"] == "Write integration tests"
        assert edited["brief"] == "Initial brief"
        assert edited["done_criteria"] == "All tests green"
        assert edited["revision"] == 2

        edited = _success(await call("leaf_edit", leaf_id=leaf_id, revision=2, brief=""))["data"]
        assert edited["brief"] == ""
        assert edited["done_criteria"] == "All tests green"
        assert edited["revision"] == 3

        edited = _success(await call("leaf_edit", leaf_id=leaf_id, revision=3, done_criteria=""))[
            "data"
        ]
        assert edited["done_criteria"] is None
        assert edited["revision"] == 4

        stale_edit = await call("leaf_edit", leaf_id=leaf_id, revision=1, title="Stale")
        _error(stale_edit, "NODE_REVISION_CONFLICT")

        claim = _success(await call("leaf_claim", leaf_id=leaf_id, lease_seconds=60))["data"]
        claim_id = claim["claim_id"]
        fence = claim["fence"]
        assert claim["leaf_id"] == leaf_id
        assert claim["actor"] == "alice"
        assert claim["lease_seconds"] == 60
        assert claim["fence"] >= 1

        held = await bob.call_tool("leaf_claim", {"leaf_id": leaf_id})
        _error(held, "CLAIM_HELD")
        wrong_actor = await bob.call_tool(
            "leaf_renew",
            {"leaf_id": leaf_id, "claim_id": claim_id, "fence": fence},
        )
        _error(wrong_actor, "INVALID_CLAIM")

        renewed = _success(
            await call(
                "leaf_renew",
                leaf_id=leaf_id,
                claim_id=claim_id,
                fence=fence,
                lease_seconds=120,
            )
        )["data"]
        assert renewed["claim_id"] == claim_id
        assert renewed["fence"] == fence
        assert renewed["lease_seconds"] == 120
        assert renewed["last_renewed_at"]
        assert renewed["expires_at"]

        output = _success(
            await call(
                "output_add",
                leaf_id=leaf_id,
                claim_id=claim_id,
                fence=fence,
                kind="finding",
                title="Protocol verified",
                summary="SDK client and server complete a stdio handshake.",
                ref="tests/test_mcp.py",
            )
        )["data"]
        output_id = output["id"]
        assert output["node_id"] == leaf_id
        assert output["kind"] == "finding"
        assert output["summary"] == "SDK client and server complete a stdio handshake."
        assert output["ref"] == "tests/test_mcp.py"
        assert output["created_by"] == "alice"

        document = _success(
            await call(
                "doc_create",
                node_id=leaf_id,
                title="Design v1",
                content="# Design\n\nVersion one body.",
                note="Initial notes",
            )
        )["data"]
        document_id = document["document"]["id"]
        first_revision_id = document["revision"]["id"]
        assert document["document"]["role"] == "material"
        assert document["revision"]["revision_no"] == 1
        assert "content" not in document["revision"]
        assert "content" not in document["document"]

        latest = _success(await call("doc_get", document_id=document_id))["data"]
        assert latest["revision"]["revision_no"] == 1
        assert latest["revision"]["content"] == "# Design\n\nVersion one body."

        revised = _success(
            await call(
                "doc_revise",
                document_id=document_id,
                base_revision=1,
                title="Design v2",
                content="# Design\n\nVersion two body.",
                note="Tightened",
            )
        )["data"]
        assert revised["document"]["id"] == document_id
        assert revised["revision"]["revision_no"] == 2
        assert revised["revision"]["title"] == "Design v2"
        assert revised["revision"]["note"] == "Tightened"
        assert "content" not in revised["revision"]

        latest = _success(await call("doc_get", document_id=document_id))["data"]
        assert latest["revision"]["revision_no"] == 2
        assert latest["revision"]["content"] == "# Design\n\nVersion two body."
        original = _success(await call("doc_get", document_id=document_id, revision_no=1))["data"]
        assert original["revision"]["content"] == "# Design\n\nVersion one body."
        by_immutable_id = _success(await call("doc_get", revision_id=first_revision_id))["data"]
        assert by_immutable_id == original
        assert by_immutable_id["revision"]["id"] == first_revision_id
        assert by_immutable_id["is_latest"] is False
        scoped = _success(
            await call("doc_get", document_id=document_id, revision_id=first_revision_id)
        )["data"]
        assert scoped == original
        latest_by_id = _success(await call("doc_get", revision_id=revised["revision"]["id"]))[
            "data"
        ]
        assert latest_by_id["document"]["id"] == document_id
        assert latest_by_id["revision"]["revision_no"] == 2
        assert latest_by_id["is_latest"] is True
        diff = _success(
            await call(
                "doc_diff",
                document_id=document_id,
                from_revision=1,
                to_revision=2,
                context_lines=1,
            )
        )["data"]
        assert diff["changed"] is True
        assert diff["document"]["id"] == document_id
        assert diff["from_revision"]["revision_no"] == 1
        assert diff["to_revision"]["revision_no"] == 2
        assert "content" not in diff["from_revision"]
        assert "content" not in diff["to_revision"]
        assert diff["diff"].splitlines()[:2] == ["--- r1", "+++ r2"]
        assert "-Version one body." in diff["diff"]
        assert "+Version two body." in diff["diff"]
        assert diff["truncated"] is False
        clipped = _success(
            await call(
                "doc_diff",
                document_id=document_id,
                from_revision=1,
                to_revision=2,
                context_lines=1,
                max_lines=3,
            )
        )["data"]
        assert clipped["returned_lines"] == 3
        assert clipped["truncated"] is True
        assert clipped["diff"] == "\n".join(diff["diff"].splitlines()[:3])
        no_change = _success(
            await call(
                "doc_diff",
                document_id=document_id,
                from_revision=2,
                to_revision=2,
            )
        )["data"]
        assert no_change["changed"] is False
        assert no_change["diff"] == ""
        _error(
            await call(
                "doc_diff",
                document_id=document_id,
                from_revision=1,
                to_revision=2,
                context_lines=21,
            ),
            "INVALID_ARGUMENT",
        )
        _error(
            await call(
                "doc_diff",
                document_id=document_id,
                from_revision=1,
                to_revision=99,
            ),
            "NOT_FOUND",
        )
        _error(await call("doc_get"), "INVALID_ARGUMENT")
        _error(
            await call("doc_get", revision_id=first_revision_id, revision_no=1),
            "INVALID_ARGUMENT",
        )
        missing = _error(
            await call("doc_get", revision_id="00000000-0000-0000-0000-000000000000"),
            "NOT_FOUND",
        )
        assert missing["error"]["details"] == {
            "entity": "document_revision",
            "id": "00000000-0000-0000-0000-000000000000",
        }

        conflict = await call(
            "doc_revise",
            document_id=document_id,
            base_revision=1,
            title="Stale write",
            content="must not overwrite v2",
        )
        conflict_payload = _error(conflict, "REVISION_CONFLICT")
        assert conflict_payload["error"]["hint"]
        unchanged = _success(await call("doc_get", document_id=document_id))["data"]
        assert unchanged["revision"]["revision_no"] == 2

        second_document = _success(
            await call(
                "doc_create",
                node_id=plan["id"],
                title="Second material",
                content="Extra shared context.",
            )
        )["data"]
        second_document_id = second_document["document"]["id"]
        third_document = _success(
            await call(
                "doc_create",
                node_id=plan["id"],
                title="Third material",
                content="One more shared note.",
            )
        )["data"]
        third_document_id = third_document["document"]["id"]

        first_page = _success(await call("node_get", node_id=plan["id"], docs_limit=1))["data"]
        assert len(first_page["documents"]["items"]) == 1
        assert first_page["documents"]["truncated"] is True
        assert first_page["documents"]["next_cursor"] is not None
        assert all("content" not in item for item in first_page["documents"]["items"])
        second_page = _success(
            await call(
                "node_get",
                node_id=plan["id"],
                docs_limit=1,
                docs_cursor=first_page["documents"]["next_cursor"],
            )
        )["data"]
        assert len(second_page["documents"]["items"]) == 1
        assert second_page["documents"]["truncated"] is False
        assert second_page["documents"]["next_cursor"] is None
        assert {
            item["id"]
            for item in (first_page["documents"]["items"] + second_page["documents"]["items"])
        } == {second_document_id, third_document_id}

        leaf_detail = _success(await call("node_get", node_id=leaf_id))["data"]
        assert leaf_detail["effective_status"] == "in_progress"
        assert leaf_detail["ancestors"] == [
            {
                "id": root_id,
                "kind": "branch",
                "title": "MCP test",
                "archived_at": None,
                "summary_document": None,
            },
            {
                "id": plan["id"],
                "kind": "branch",
                "title": "Plan",
                "archived_at": None,
                "summary_document": None,
            },
        ]
        assert leaf_detail["active_claim"]["actor"] == "alice"
        assert "claim_id" not in leaf_detail["active_claim"]
        assert "fence" not in leaf_detail["active_claim"]
        assert {item["id"] for item in leaf_detail["outputs"]["items"]} == {output_id}
        assert {item["id"] for item in leaf_detail["documents"]["items"]} == {document_id}
        assert all("content" not in item for item in leaf_detail["documents"]["items"])
        claimed_overview = _success(await call("tree_overview", max_depth=3, limit=100))["data"]
        claimed_leaf = next(n for n in claimed_overview["nodes"] if n["id"] == leaf_id)
        assert claimed_leaf["active_claim"] == leaf_detail["active_claim"]
        assert "claim_id" not in claimed_leaf["active_claim"]
        assert "fence" not in claimed_leaf["active_claim"]

        bad_fence = await call(
            "leaf_finish",
            leaf_id=leaf_id,
            claim_id=claim_id,
            fence=fence + 1,
            outcome="done",
        )
        _error(bad_fence, "INVALID_CLAIM")
        finished = _success(
            await call(
                "leaf_finish",
                leaf_id=leaf_id,
                claim_id=claim_id,
                fence=fence,
                outcome="done",
                closing_note="Evidence recorded",
            )
        )["data"]
        assert finished["outcome"] == "done"
        assert finished["effective_status"] == "done"
        assert finished["closing_note"] == "Evidence recorded"

        stale_finish = await call(
            "leaf_finish",
            leaf_id=leaf_id,
            claim_id=claim_id,
            fence=fence,
            outcome="done",
        )
        _error(stale_finish, "FENCE_STALE")

        promoted = _success(await call("leaf_promote", leaf_id=leaf_id))["data"]
        assert promoted["id"] == leaf_id
        assert promoted["kind"] == "branch"
        assert promoted["status"] is None
        assert promoted["promoted_at"]
        assert promoted["title"] == "Write integration tests"

        first_sediment = _success(
            await call(
                "sediment_add",
                target_node_id=root_id,
                source_node_id=leaf_id,
                summary="  Reusable output conclusion  ",
                source_output_id=output_id,
            )
        )["data"]
        assert first_sediment["target_node_id"] == root_id
        assert first_sediment["source_node_id"] == leaf_id
        assert first_sediment["source_output_id"] == output_id
        assert first_sediment["source_doc_revision_id"] is None
        assert first_sediment["summary"] == "Reusable output conclusion"
        assert first_sediment["created_by"] == "alice"

        second_sediment = _success(
            await call(
                "sediment_add",
                target_node_id=root_id,
                source_node_id=leaf_id,
                summary="Pinned v1 wording",
                source_doc_revision_id=first_revision_id,
            )
        )["data"]
        assert second_sediment["source_output_id"] is None
        assert second_sediment["source_doc_revision_id"] == first_revision_id
        assert second_sediment["created_by"] == "alice"
        state["first_sediment_id"] = first_sediment["id"]
        state["second_sediment_id"] = second_sediment["id"]

        missing_reference = await call(
            "sediment_add",
            target_node_id=root_id,
            source_node_id=leaf_id,
            summary="No evidence attached",
        )
        _error(missing_reference, "INVALID_ARGUMENT")
        both_references = await call(
            "sediment_add",
            target_node_id=root_id,
            source_node_id=leaf_id,
            summary="Two kinds of evidence",
            source_output_id=output_id,
            source_doc_revision_id=first_revision_id,
        )
        _error(both_references, "INVALID_ARGUMENT")

        other_leaf = _success(
            await call("leaf_add", parent_id=plan["id"], title="Blocked then released")
        )["data"]
        blocked = _success(
            await call(
                "leaf_block",
                leaf_id=other_leaf["id"],
                reason="Waiting for upstream data",
            )
        )["data"]
        assert blocked["status"] == "blocked"
        assert blocked["blocked_reason"] == "Waiting for upstream data"
        reopened = _success(await call("leaf_reopen", leaf_id=other_leaf["id"]))["data"]
        assert reopened["status"] == "open"
        assert reopened["effective_status"] == "open"
        assert reopened["blocked_reason"] is None

        other_claim = _success(await call("leaf_claim", leaf_id=other_leaf["id"]))["data"]
        assert other_claim["actor"] == "alice"
        released = _success(
            await call(
                "leaf_release",
                leaf_id=other_leaf["id"],
                claim_id=other_claim["claim_id"],
                fence=other_claim["fence"],
            )
        )["data"]
        assert released["released_at"]
        assert released["release_reason"] == "released"
        released_detail = _success(await call("node_get", node_id=other_leaf["id"]))["data"]
        assert released_detail["effective_status"] == "open"
        assert released_detail["active_claim"] is None

        root_detail = _success(await call("node_get", node_id=root_id))["data"]
        assert {item["id"] for item in root_detail["sediments"]["items"]} == {
            state["first_sediment_id"],
            state["second_sediment_id"],
        }
        promoted_detail = _success(await call("node_get", node_id=leaf_id))["data"]
        assert {item["id"] for item in promoted_detail["outputs"]["items"]} == {output_id}
        assert {item["id"] for item in promoted_detail["documents"]["items"]} == {document_id}

        final_overview = _success(await call("tree_overview", max_depth=3, limit=1))["data"]
        assert len(final_overview["nodes"]) == 1
        assert final_overview["truncated"] is True
        assert "max_nodes" in final_overview["truncated_reasons"]
        assert final_overview["next_cursor"] is not None
        second_overview = _success(
            await call(
                "tree_overview",
                max_depth=3,
                limit=100,
                cursor=final_overview["next_cursor"],
            )
        )["data"]
        assert len(second_overview["nodes"]) == 3
        assert second_overview["next_cursor"] is None
        assert {node["id"] for node in final_overview["nodes"] + second_overview["nodes"]} == {
            root_id,
            plan["id"],
            leaf_id,
            other_leaf["id"],
        }
        assert second_overview["leaf_status_counts"]["open"] == 1
        assert second_overview["total_visible_nodes"] == 4
        assert (
            next(n for n in second_overview["nodes"] if n["id"] == leaf_id)["active_claim"] is None
        )

    _run(scenario())

    # A new server process opens the database afresh; nothing relies on memory.
    async def persisted() -> None:
        reader = build_server(workspace=workspace, actor="carol")
        root = _success(await reader.call_tool("node_get", {"node_id": root_id}))
        assert {item["id"] for item in root["data"]["sediments"]["items"]} == {
            state["first_sediment_id"],
            state["second_sediment_id"],
        }
        overview = _success(await reader.call_tool("tree_overview", {}))
        assert overview["data"]["total_visible_nodes"] == 4
        assert overview["meta"]["actor"] == "carol"

    _run(persisted())


def test_doc_revisions_metadata_replay_and_read_only_through_mcp(tmp_path: Path) -> None:
    workspace, root_id = _init_workspace(tmp_path)
    db_path = workspace / ".task-tree" / "tree.db"
    seed = TaskTree.open(db_path, actor="seed")
    branch = seed.branch_add(root_id, title="Revision history")
    leaf = seed.leaf_add(branch["id"], title="Publish the guide")
    created = seed.doc_create(leaf["id"], title="Guide v1", content="BODY-MUST-NOT-LEAK-v1")
    document_id = created["document"]["id"]
    for revision_no in range(2, 5):
        seed.doc_revise(
            document_id,
            base_revision=revision_no - 1,
            title=f"Guide v{revision_no}",
            content=f"BODY-MUST-NOT-LEAK-v{revision_no}",
        )
    seed.close()

    def table_counts() -> dict[str, int]:
        connection = sqlite3.connect(db_path)
        try:
            tables = [
                row[0]
                for row in connection.execute(
                    "SELECT name FROM sqlite_master "
                    "WHERE type = 'table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
                )
            ]
            return {
                table: connection.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]
                for table in tables
            }
        finally:
            connection.close()

    before = table_counts()
    revision_fields = {
        "id",
        "revision_no",
        "title",
        "content_sha256",
        "note",
        "created_by",
        "created_at",
    }

    async def scenario() -> None:
        server = build_server(workspace=workspace, actor="reader")

        async def call(**arguments: Any) -> Any:
            return await server.call_tool(
                "doc_revisions", {"document_id": document_id, **arguments}
            )

        first = _success(await call(limit=2))["data"]
        assert first["document"]["id"] == document_id
        assert first["document"]["node_id"] == leaf["id"]
        assert first["latest_revision"] == 4
        assert first["limit"] == 2
        assert first["order"] == "desc"
        assert [item["revision_no"] for item in first["revisions"]] == [4, 3]
        assert first["next_before"] == 3
        assert first["next_after"] is None
        assert all(set(item) == revision_fields for item in first["revisions"])
        assert "BODY-MUST-NOT-LEAK" not in json.dumps(first)

        older = _success(await call(limit=2, before=first["next_before"]))["data"]
        assert [item["revision_no"] for item in older["revisions"]] == [2, 1]
        assert older["next_before"] is None
        assert older["next_after"] is None

        asc_first = _success(await call(limit=2, order="asc"))["data"]
        assert asc_first["order"] == "asc"
        assert [item["revision_no"] for item in asc_first["revisions"]] == [1, 2]
        assert asc_first["next_before"] is None
        assert asc_first["next_after"] == 2
        asc_second = _success(await call(limit=2, order="asc", after=asc_first["next_after"]))[
            "data"
        ]
        assert [item["revision_no"] for item in asc_second["revisions"]] == [3, 4]
        assert asc_second["next_after"] is None

        bounded = _success(await call(limit=1, order="asc", after=0, before=5))["data"]
        assert [item["revision_no"] for item in bounded["revisions"]] == [1]
        assert bounded["next_after"] == 1
        bounded = _success(await call(limit=2, order="asc", after=bounded["next_after"], before=5))[
            "data"
        ]
        assert [item["revision_no"] for item in bounded["revisions"]] == [2, 3]
        assert bounded["next_after"] == 3
        bounded = _success(await call(limit=2, order="asc", after=bounded["next_after"], before=5))[
            "data"
        ]
        assert [item["revision_no"] for item in bounded["revisions"]] == [4]
        assert bounded["next_after"] is None
        empty = _success(await call(order="asc", after=2, before=2))["data"]
        assert empty["revisions"] == []
        assert empty["next_after"] is None

        newest_window = _success(await call(limit=1, before=4, after=1))["data"]
        assert [item["revision_no"] for item in newest_window["revisions"]] == [3]
        assert newest_window["next_before"] == 3
        older_window = _success(await call(limit=1, before=newest_window["next_before"], after=1))[
            "data"
        ]
        assert [item["revision_no"] for item in older_window["revisions"]] == [2]
        assert older_window["next_before"] is None

        for arguments, field in (
            ({"order": "sideways"}, "order"),
            ({"after": -1}, "after"),
            ({"before": 0}, "before"),
            ({"after": 4, "before": 3}, "before"),
            ({"limit": 0}, "limit"),
            ({"limit": 101}, "limit"),
        ):
            invalid = _error(await call(**arguments), "INVALID_ARGUMENT")
            assert invalid["error"]["details"]["field"] == field

        assert table_counts() == before
        archiver = TaskTree.open(db_path, actor="archiver")
        archiver.branch_archive(branch["id"])
        archiver.close()
        archived_before = table_counts()
        archived = _error(await call(), "ARCHIVED")
        assert archived["error"]["details"]["node_id"] == leaf["id"]
        included = _success(await call(include_archived=True))["data"]
        assert [item["revision_no"] for item in included["revisions"]] == [4, 3, 2, 1]
        missing = _error(
            await server.call_tool(
                "doc_revisions", {"document_id": "00000000-0000-0000-0000-000000000000"}
            ),
            "NOT_FOUND",
        )
        assert missing["error"]["details"]["entity"] == "document"
        _error(
            await server.call_tool("doc_revisions", {"document_id": "not-a-document"}),
            "INVALID_ARGUMENT",
        )
        _error(
            await server.call_tool(
                "doc_revisions",
                {"document_id": document_id, "order": 1},
            ),
            "INVALID_ARGUMENT",
        )
        assert table_counts() == archived_before

    _run(scenario())


def test_event_list_audit_replay_filters_and_sanitization_through_mcp(tmp_path: Path) -> None:
    workspace, root_id = _init_workspace(tmp_path)
    db_path = workspace / ".task-tree" / "tree.db"
    seed = TaskTree.open(db_path, actor="seed")
    branch = seed.branch_add(root_id, title="Audit trail")
    leaf = seed.leaf_add(branch["id"], title="Trace changes")
    claim = seed.leaf_claim(leaf["id"])
    seed.close()

    def event_count() -> int:
        connection = sqlite3.connect(db_path)
        try:
            return int(connection.execute("SELECT COUNT(*) FROM events").fetchone()[0])
        finally:
            connection.close()

    baseline = TaskTree.open(db_path, actor="baseline")
    expected = baseline.event_list(limit=100)
    window = baseline.event_list(
        limit=100, since=expected["events"][-1]["created_at"], until="2999-01-01T00:00:00Z"
    )
    baseline.close()
    expected_sequences = [event["seq"] for event in expected["events"]]
    assert len(expected_sequences) >= 4
    assert expected_sequences == sorted(expected_sequences, reverse=True)
    event_fields = {"seq", "type", "actor", "entity_type", "entity_id", "created_at"}
    before = event_count()

    async def scenario() -> None:
        server = build_server(workspace=workspace, actor="mcp-auditor")

        async def call(**arguments: Any) -> Any:
            return await server.call_tool("event_list", arguments)

        first = _success(await call(limit=2))["data"]
        assert first["schema_version"] == 3
        assert first["order"] == "desc"
        assert first["limit"] == 2
        assert [event["seq"] for event in first["events"]] == expected_sequences[:2]
        assert first["next_before"] == expected_sequences[1]
        assert first["next_after"] is None
        assert all(set(event) == event_fields for event in first["events"])
        assert first["filters"]["after_seq"] is None
        assert first["filters"]["before_seq"] is None

        descending: list[int] = []
        cursor: int | None = None
        while True:
            arguments = {"limit": 2}
            if cursor is not None:
                arguments["before_seq"] = cursor
            page = _success(await call(**arguments))["data"]
            assert page["filters"]["before_seq"] == cursor
            descending.extend(event["seq"] for event in page["events"])
            cursor = page["next_before"]
            if cursor is None:
                break
        assert descending == expected_sequences

        ascending = _success(await call(limit=2, order="asc"))["data"]
        assert ascending["order"] == "asc"
        assert [event["seq"] for event in ascending["events"]] == list(
            reversed(expected_sequences)
        )[:2]
        assert ascending["next_before"] is None
        assert ascending["next_after"] == ascending["events"][-1]["seq"]
        ascending_rest = _success(
            await call(limit=100, order="asc", after_seq=ascending["next_after"])
        )["data"]
        assert [event["seq"] for event in ascending["events"] + ascending_rest["events"]] == list(
            reversed(expected_sequences)
        )
        assert ascending_rest["filters"]["after_seq"] == ascending["next_after"]
        assert ascending_rest["next_after"] is None

        claim_event = _success(
            await call(
                event_type="leaf.claimed",
                event_actor="seed",
                entity_type="leaf",
                entity_id=leaf["id"],
            )
        )
        claim_events = claim_event["data"]["events"]
        assert len(claim_events) == 1
        assert set(claim_events[0]) == event_fields
        assert claim_events[0]["entity_type"] == "leaf"
        assert claim_events[0]["entity_id"] == leaf["id"]
        assert claim["claim_id"] not in json.dumps(claim_event["data"])
        assert "payload" not in json.dumps(claim_events[0])

        mixed = _success(
            await call(
                event_types=["leaf.claimed", "branch.created"],
                event_actors=["seed", "nobody"],
            )
        )["data"]
        mixed_events = mixed["events"]
        assert {event["type"] for event in mixed_events} == {"leaf.claimed", "branch.created"}
        assert all(event["actor"] == "seed" for event in mixed_events)
        assert mixed["filters"]["types"] == ["leaf.claimed", "branch.created"]
        assert mixed["filters"]["actors"] == ["seed", "nobody"]

        bounded = _success(await call(limit=100, since=expected["events"][-1]["created_at"]))[
            "data"
        ]
        assert bounded["events"] == window["events"]
        assert bounded["filters"]["since"] == window["filters"]["since"]

        for arguments, field in (
            ({"order": "sideways"}, "order"),
            ({"after_seq": -1}, "after_seq"),
            ({"before_seq": 0}, "before_seq"),
            ({"after_seq": 100, "before_seq": 3}, "before_seq"),
            ({"event_type": "leaf.claimed", "event_types": ["branch.created"]}, "event_types"),
            ({"event_actor": "seed", "event_actors": ["seed"]}, "actors"),
            ({"since": "2027-01-01T00:00:00Z", "until": "2026-01-01T00:00:00Z"}, "until"),
            ({"entity_id": "not-an-entity"}, "entity_id"),
        ):
            invalid = _error(await call(**arguments), "INVALID_ARGUMENT")
            assert invalid["error"]["details"]["field"] == field

        assert event_count() == before

    _run(scenario())


def test_m3_discovery_archive_source_drift_and_idempotency_through_mcp(tmp_path: Path) -> None:
    workspace, root_id = _init_workspace(tmp_path)

    async def scenario() -> None:
        server = build_server(workspace=workspace, actor="alice")

        async def call(name: str, **arguments: Any) -> Any:
            return await server.call_tool(name, arguments)

        overview = _success(
            await call("tree_overview", include_archived=True, dormant_after_days=45)
        )["data"]
        assert overview["schema_version"] == 3
        assert overview["include_archived"] is True
        assert overview["dormant_after_days"] == 45
        assert overview["nodes"][0]["id"] == root_id
        assert overview["nodes"][0]["dormant"] is False
        assert overview["nodes"][0]["archived"] is False
        assert overview["nodes"][0]["last_activity_at"]

        plan = _success(await call("branch_add", parent_id=root_id, title="Plan rocket"))["data"]
        document = _success(
            await call(
                "doc_create",
                node_id=plan["id"],
                title="Launch specification",
                content="Phoenix launch specification, revision one.",
            )
        )["data"]
        document_id = document["document"]["id"]
        leaf = _success(
            await call(
                "leaf_add",
                parent_id=plan["id"],
                title="Implement launch checklist",
                brief="Derived work item",
                origin="document",
                document_id=document_id,
                anchor="section-1",
            )
        )["data"]
        leaf_id = leaf["id"]

        detail = _success(await call("node_get", node_id=leaf_id))["data"]
        assert detail["source_update"] == {
            "document_id": document_id,
            "anchored_revision": 1,
            "latest_revision": 1,
            "latest_title": "Launch specification",
            "latest_revision_created_at": document["revision"]["created_at"],
            "stale": False,
        }
        revised = _success(
            await call(
                "doc_revise",
                document_id=document_id,
                base_revision=1,
                title="Launch specification v2",
                content="Phoenix launch specification, revision two.",
            )
        )["data"]
        detail = _success(await call("node_get", node_id=leaf_id))["data"]
        assert detail["source_update"]["stale"] is True
        assert detail["source_update"]["anchored_revision"] == 1
        assert detail["source_update"]["latest_revision"] == 2
        assert detail["source_update"]["latest_title"] == "Launch specification v2"
        assert (
            detail["source_update"]["latest_revision_created_at"]
            == revised["revision"]["created_at"]
        )
        assert detail["node"]["source"]["revision_no"] == 1
        assert detail["node"]["source"]["anchor"] == "section-1"

        claim = _success(await call("leaf_claim", leaf_id=leaf_id, lease_seconds=120))["data"]
        output_request = {
            "leaf_id": leaf_id,
            "claim_id": claim["claim_id"],
            "fence": claim["fence"],
            "kind": "finding",
            "title": "Falcon benchmark",
            "summary": "Falcon latency halves under the new scheduler.",
            "ref": "docs/benchmark.md",
            "idempotency_key": "mcp-output-1",
        }
        output = _success(await call("output_add", **output_request))["data"]
        output_replay = _success(await call("output_add", **output_request))["data"]
        assert output_replay == output
        output_conflict = _error(
            await call("output_add", **{**output_request, "title": "Changed title"}),
            "IDEMPOTENCY_CONFLICT",
        )
        assert output_conflict["error"]["details"] == {
            "operation": "output_add",
            "idempotency_key": "mcp-output-1",
        }
        assert _success(await call("output_add", **output_request))["data"] == output
        another_output = _success(
            await call("output_add", **{**output_request, "idempotency_key": "mcp-output-2"})
        )["data"]
        assert another_output["id"] != output["id"]

        phoenix = _success(await call("search", query="PHOENIX"))["data"]
        assert phoenix["total_matches"] == 1
        assert phoenix["items"][0]["type"] == "document"
        assert phoenix["items"][0]["id"] == document_id
        assert phoenix["items"][0]["revision_no"] == 2
        assert phoenix["items"][0]["node_id"] == plan["id"]
        assert phoenix["items"][0]["archived"] is False
        rocket = _success(await call("search", query="rocket"))["data"]
        assert [item["id"] for item in rocket["items"]] == [plan["id"]]
        assert rocket["items"][0]["type"] == "node"
        falcon = _success(await call("search", query="falcon"))["data"]
        assert falcon["total_matches"] == 2
        assert {item["type"] for item in falcon["items"]} == {"output"}
        assert {item["id"] for item in falcon["items"]} == {output["id"], another_output["id"]}
        no_documents = _success(await call("search", query="falcon", types=["document"]))["data"]
        assert no_documents["types"] == ["document"]
        assert no_documents["total_matches"] == 0
        only_outputs = _success(
            await call("search", query="falcon", types=["sediment", "output", "output"])
        )["data"]
        assert only_outputs["types"] == ["output", "sediment"]
        assert only_outputs["total_matches"] == 2
        assert {item["type"] for item in only_outputs["items"]} == {"output"}
        _error(await call("search", query="falcon", types=[]), "INVALID_ARGUMENT")
        scoped_rocket = _success(await call("search", query="rocket", branch_id=plan["id"]))["data"]
        assert scoped_rocket["branch_id"] == plan["id"]
        assert scoped_rocket["total_matches"] == 1
        assert [item["id"] for item in scoped_rocket["items"]] == [plan["id"]]
        root_scoped_falcon = _success(await call("search", query="falcon", branch_id=root_id))[
            "data"
        ]
        assert root_scoped_falcon["branch_id"] == root_id
        assert root_scoped_falcon["total_matches"] == 2
        _error(
            await call("search", query="falcon", branch_id=leaf_id),
            "INVALID_NODE_KIND",
        )
        _error(
            await call("search", query="falcon", branch_id="not-a-uuid"),
            "INVALID_ARGUMENT",
        )
        _error(
            await call(
                "search",
                query="falcon",
                branch_id="00000000-0000-4000-8000-000000000000",
            ),
            "NOT_FOUND",
        )

        sediment_request = {
            "target_node_id": root_id,
            "source_node_id": leaf_id,
            "summary": "Reusable mcp sediment lesson",
            "source_output_id": output["id"],
            "idempotency_key": "mcp-sediment-1",
        }
        sediment = _success(await call("sediment_add", **sediment_request))["data"]
        assert _success(await call("sediment_add", **sediment_request))["data"] == sediment
        sediment_conflict = _error(
            await call("sediment_add", **{**sediment_request, "summary": "Changed lesson"}),
            "IDEMPOTENCY_CONFLICT",
        )
        assert sediment_conflict["error"]["details"] == {
            "operation": "sediment_add",
            "idempotency_key": "mcp-sediment-1",
        }
        reusable = _success(await call("search", query="reusable"))["data"]
        assert reusable["total_matches"] == 1
        assert reusable["items"][0]["type"] == "sediment"
        assert reusable["items"][0]["id"] == sediment["id"]
        assert reusable["items"][0]["node_id"] == root_id
        assert reusable["items"][0]["source_node_id"] == leaf_id

        for index in range(3):
            _success(await call("leaf_add", parent_id=root_id, title=f"Page token {index}"))
        first_page = _success(await call("search", query="page token", limit=2))["data"]
        assert first_page["total_matches"] == 3
        assert len(first_page["items"]) == 2
        assert first_page["truncated"] is True
        assert first_page["next_cursor"] is not None
        second_page = _success(
            await call(
                "search",
                query="page token",
                limit=2,
                cursor=first_page["next_cursor"],
            )
        )["data"]
        assert second_page["total_matches"] == 3
        assert len(second_page["items"]) == 1
        assert second_page["truncated"] is False
        assert second_page["next_cursor"] is None
        assert len({item["id"] for item in first_page["items"] + second_page["items"]}) == 3

        invalid_query = await call("search", query="   ")
        _error(invalid_query, "INVALID_ARGUMENT")
        invalid_days = await call("tree_overview", dormant_after_days=0)
        _error(invalid_days, "INVALID_ARGUMENT")

        finished = _success(
            await call(
                "leaf_finish",
                leaf_id=leaf_id,
                claim_id=claim["claim_id"],
                fence=claim["fence"],
                outcome="done",
            )
        )["data"]
        assert finished["outcome"] == "done"
        archived = _success(await call("branch_archive", branch_id=plan["id"]))["data"]
        assert archived["id"] == plan["id"]
        assert archived["archived_at"]
        archived_again = _success(await call("branch_archive", branch_id=plan["id"]))["data"]
        assert archived_again == archived

        visible = _success(await call("tree_overview", max_depth=3, limit=100))["data"]
        assert plan["id"] not in {node["id"] for node in visible["nodes"]}
        assert leaf_id not in {node["id"] for node in visible["nodes"]}
        assert visible["total_visible_nodes"] == 4
        hidden_search = _success(await call("search", query="phoenix"))["data"]
        assert hidden_search["total_matches"] == 0
        archived_search = _success(await call("search", query="phoenix", include_archived=True))[
            "data"
        ]
        assert archived_search["total_matches"] == 1
        assert archived_search["items"][0]["archived"] is True
        with_archived = _success(
            await call("tree_overview", max_depth=3, limit=100, include_archived=True)
        )["data"]
        archived_nodes = {node["id"]: node for node in with_archived["nodes"]}
        assert archived_nodes[plan["id"]]["archived"] is True
        assert archived_nodes[leaf_id]["archived"] is True
        assert archived_nodes[leaf_id]["depth"] == 2
        hidden_detail = await call("node_get", node_id=plan["id"])
        _error(hidden_detail, "ARCHIVED")
        archived_detail = _success(
            await call("node_get", node_id=plan["id"], include_archived=True)
        )["data"]
        assert archived_detail["node"]["archived_at"] == archived["archived_at"]

        restored = _success(await call("branch_restore", branch_id=plan["id"]))["data"]
        assert restored["id"] == plan["id"]
        assert restored["archived_at"] is None
        restored_again = _success(await call("branch_restore", branch_id=plan["id"]))["data"]
        assert restored_again == restored
        visible_again = _success(await call("tree_overview", max_depth=3, limit=100))["data"]
        assert plan["id"] in {node["id"] for node in visible_again["nodes"]}
        assert leaf_id in {node["id"] for node in visible_again["nodes"]}
        assert visible_again["total_visible_nodes"] == 6
        restored_search = _success(await call("search", query="phoenix"))["data"]
        assert restored_search["total_matches"] == 1
        assert restored_search["items"][0]["archived"] is False

        restored_detail = _success(await call("node_get", node_id=leaf_id))["data"]
        assert restored_detail["effective_status"] == "done"
        assert restored_detail["source_update"]["stale"] is True
        assert len(restored_detail["outputs"]["items"]) == 2

    _run(scenario())


def test_uninitialized_and_invalid_requests_use_the_same_envelope(
    tmp_path: Path,
) -> None:
    workspace = tmp_path / "empty"
    workspace.mkdir()
    missing = tmp_path / "missing"

    async def scenario() -> None:
        server = build_server(workspace=workspace, actor="alice")

        uninitialized = _error(await server.call_tool("tree_overview", {}), "NOT_FOUND")
        assert "task-tree init" in uninitialized["error"]["hint"]
        assert uninitialized["meta"]["schema_version"] is None
        assert uninitialized["meta"]["actor"] == "alice"
        assert not (workspace / ".task-tree").exists()
        assert not server.db_path.exists()

        missing_server = build_server(workspace=missing, actor="alice")
        absent = _error(await missing_server.call_tool("tree_overview", {}), "NOT_FOUND")
        assert "--workspace" in absent["error"]["hint"]
        assert absent["meta"]["schema_version"] is None

        unknown = _error(await server.call_tool("no_such_tool", {}), "NOT_FOUND")
        assert "tools/list" in unknown["error"]["hint"]
        assert unknown["meta"]["schema_version"] is None

        typed = await server.call_tool(
            "tree_overview", {"limit": "secret-token-must-not-be-echoed"}
        )
        invalid_type = _error(typed, "INVALID_ARGUMENT")
        error = invalid_type["error"]
        assert error["details"]["tool"] == "tree_overview"
        assert error["details"]["errors"][0]["location"] == "limit"
        assert "secret-token-must-not-be-echoed" not in typed.content[0].text
        assert invalid_type["meta"]["schema_version"] is None

        extra = _error(
            await server.call_tool("tree_overview", {"workspace": "/tmp/other"}),
            "INVALID_ARGUMENT",
        )
        assert extra["error"]["details"]["unexpected"] == ["workspace"]
        assert "configured on the server" in extra["error"]["hint"]

        initialized_workspace = tmp_path / "initialized"
        initialized_workspace.mkdir()
        TaskTree.initialize(initialized_workspace, actor="owner")
        initialized_server = build_server(workspace=initialized_workspace, actor="alice")
        blank = _error(
            await initialized_server.call_tool("doc_get", {"document_id": "not-a-uuid"}),
            "INVALID_ARGUMENT",
        )
        assert blank["meta"]["schema_version"] == 3

        uninitialized_by_reader = await missing_server.call_tool("no_such_tool", {})
        _error(uninitialized_by_reader, "NOT_FOUND")

    _run(scenario())


def test_unexpected_failures_are_logged_and_redacted(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    workspace, _ = _init_workspace(tmp_path)
    server = build_server(workspace=workspace, actor="alice")
    secret = "runtime-secret /private/path token=abc123"

    def explode(*args: Any, **kwargs: Any) -> Any:
        raise RuntimeError(secret)

    monkeypatch.setattr(mcp_server.TaskTree, "open", staticmethod(explode))

    with caplog.at_level(logging.ERROR, logger="task_tree.mcp"):
        result = _run(server.call_tool("tree_overview", {}))

    payload = _error(result, "INTERNAL_ERROR")
    assert payload["error"]["message"] == "The task-tree server could not complete the request."
    assert "server logs" in payload["error"]["hint"]
    assert "details" not in payload["error"]
    assert payload["meta"]["schema_version"] is None
    assert secret not in result.content[0].text
    assert secret not in json.dumps(payload)

    records = [
        record
        for record in caplog.records
        if record.name == "task_tree.mcp"
        and "Unhandled error while executing a task-tree MCP tool" in record.getMessage()
    ]
    assert records
    assert records[0].exc_info is not None
    assert secret in str(records[0].exc_info[1])


def test_cli_mcp_rejects_invalid_actor_before_starting(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.chdir(tmp_path)
    exit_code = main(["mcp", "--actor", "   "])
    captured = capsys.readouterr()

    assert exit_code == 2
    assert "INVALID_ARGUMENT" in captured.err
    assert not (tmp_path / ".task-tree").exists()


def _stdio_environment(**updates: str | None) -> dict[str, str]:
    environment = os.environ.copy()
    environment.pop("TASK_TREE_ACTOR", None)
    environment.pop("TASK_TREE_WORKSPACE", None)
    for key, value in updates.items():
        if value is None:
            environment.pop(key, None)
        else:
            environment[key] = value
    return environment


def test_real_stdio_subprocess_handshake_and_calls(tmp_path: Path) -> None:
    workspace, root_id = _init_workspace(tmp_path)

    async def explicit_actor_scenario() -> None:
        parameters = StdioServerParameters(
            command=sys.executable,
            args=[
                "-m",
                "task_tree",
                "mcp",
                "--workspace",
                str(workspace),
                "--actor",
                "mcp-e2e",
            ],
            cwd=str(workspace),
            env=_stdio_environment(
                TASK_TREE_ACTOR="env-must-not-win",
                TASK_TREE_WORKSPACE=str(tmp_path / "env-workspace-must-not-win"),
            ),
        )
        async with (
            stdio_client(parameters) as (read_stream, write_stream),
            ClientSession(read_stream, write_stream, read_timeout_seconds=15.0) as session,
        ):
            initialized = await session.initialize()
            assert initialized.server_info.name == "task-tree"
            assert initialized.instructions
            assert "leaf_claim" in initialized.instructions
            assert "NO configured actor" not in initialized.instructions

            listed = await session.list_tools()
            assert [tool.name for tool in listed.tools] == EXPECTED_TOOL_NAMES

            overview = await session.call_tool("tree_overview", {})
            payload = _success(overview)
            assert payload["meta"]["actor"] == "mcp-e2e"
            assert payload["meta"]["temporary_actor"] is False

            created = await session.call_tool(
                "branch_add",
                {"parent_id": root_id, "title": "Created over stdio"},
            )
            created_payload = _success(created)
            assert created_payload["data"]["created_by"] == "mcp-e2e"
            branch_id = created_payload["data"]["id"]

            leaf = await session.call_tool(
                "leaf_add",
                {"parent_id": branch_id, "title": "Linked to needs_review"},
            )
            leaf_data = _success(leaf)["data"]
            assert leaf_data["status"] == "open"

            document = await session.call_tool(
                "doc_create",
                {
                    "node_id": leaf_data["id"],
                    "title": "Revision replay over stdio",
                    "content": "STDIO-BODY-MUST-NOT-LEAK",
                },
            )
            document_id = _success(document)["data"]["document"]["id"]
            revised = await session.call_tool(
                "doc_revise",
                {
                    "document_id": document_id,
                    "base_revision": 1,
                    "title": "Revision replay over stdio v2",
                    "content": "STDIO-BODY-MUST-NOT-LEAK-v2",
                },
            )
            assert _success(revised)["data"]["revision"]["revision_no"] == 2
            first_revision = await session.call_tool(
                "doc_revisions",
                {"document_id": document_id, "limit": 1, "order": "asc"},
            )
            first_revision_payload = _success(first_revision)["data"]
            assert [item["revision_no"] for item in first_revision_payload["revisions"]] == [1]
            assert first_revision_payload["next_after"] == 1
            assert "STDIO-BODY-MUST-NOT-LEAK" not in first_revision.content[0].text
            second_revision = await session.call_tool(
                "doc_revisions",
                {
                    "document_id": document_id,
                    "limit": 1,
                    "order": "asc",
                    "after": first_revision_payload["next_after"],
                },
            )
            second_revision_payload = _success(second_revision)["data"]
            assert [item["revision_no"] for item in second_revision_payload["revisions"]] == [2]
            assert second_revision_payload["next_after"] is None
            history = await session.call_tool(
                "event_list",
                {
                    "event_types": ["document.revised"],
                    "entity_type": "document",
                    "entity_id": document_id,
                    "order": "asc",
                },
            )
            history_payload = _success(history)["data"]
            assert [item["type"] for item in history_payload["events"]] == ["document.revised"]
            assert history_payload["events"][0]["entity_id"] == document_id
            assert "STDIO-BODY-MUST-NOT-LEAK" not in history.content[0].text

            invalid_type = await session.call_tool(
                "tree_overview", {"limit": "not-an-integer-secret"}
            )
            invalid_payload = _error(invalid_type, "INVALID_ARGUMENT")
            assert invalid_payload["error"]["details"]["errors"][0]["location"] == "limit"
            assert "not-an-integer-secret" not in invalid_type.content[0].text

            spoofed = await session.call_tool(
                "branch_add",
                {
                    "parent_id": root_id,
                    "title": "Spoof attempt",
                    "actor": "mallory",
                },
            )
            spoof_payload = _error(spoofed, "INVALID_ARGUMENT")
            assert spoof_payload["error"]["details"]["unexpected"] == ["actor"]

            unknown = await session.call_tool("does_not_exist", {})
            _error(unknown, "NOT_FOUND")

            root = await session.call_tool("node_get", {"node_id": root_id})
            titles = [child["title"] for child in _success(root)["data"]["children"]["items"]]
            assert titles == ["Created over stdio"]

    _run(explicit_actor_scenario(), timeout=60.0)

    async def temporary_actor_scenario() -> None:
        parameters = StdioServerParameters(
            command=sys.executable,
            args=["-m", "task_tree", "mcp", "--workspace", str(workspace)],
            cwd=str(workspace),
            env=_stdio_environment(),
        )
        async with (
            stdio_client(parameters) as (read_stream, write_stream),
            ClientSession(read_stream, write_stream, read_timeout_seconds=15.0) as session,
        ):
            initialized = await session.initialize()
            assert initialized.server_info.name == "task-tree"
            assert initialized.instructions
            assert "NO configured actor" in initialized.instructions

            overview = await session.call_tool("tree_overview", {})
            payload = _success(overview)
            temporary_actor = payload["meta"]["actor"]
            assert payload["meta"]["temporary_actor"] is True
            assert re.fullmatch(r"agent-[0-9a-f]{6}", temporary_actor)

            created = await session.call_tool(
                "branch_add",
                {"parent_id": root_id, "title": "Temporary stdio work"},
            )
            created_payload = _success(created)
            assert created_payload["data"]["created_by"] == temporary_actor
            branch_id = created_payload["data"]["id"]

            leaf = await session.call_tool(
                "leaf_add",
                {"parent_id": branch_id, "title": "Temporary leaf"},
            )
            claim = await session.call_tool("leaf_claim", {"leaf_id": _success(leaf)["data"]["id"]})
            claim_payload = _success(claim)
            assert claim_payload["data"]["actor"] == temporary_actor

            root = await session.call_tool("node_get", {"node_id": root_id})
            titles = [child["title"] for child in _success(root)["data"]["children"]["items"]]
            assert titles == ["Created over stdio", "Temporary stdio work"]

    _run(temporary_actor_scenario(), timeout=60.0)


def test_tree_overview_can_focus_a_branch_subtree_through_mcp(tmp_path: Path) -> None:
    workspace, root_id = _init_workspace(tmp_path)

    async def scenario() -> None:
        server = build_server(workspace=workspace, actor="alice")

        async def call(name: str, **arguments: Any) -> Any:
            return await server.call_tool(name, arguments)

        branch = _success(await call("branch_add", parent_id=root_id, title="Scoped branch"))[
            "data"
        ]
        first_leaf = _success(
            await call("leaf_add", parent_id=branch["id"], title="First scoped leaf")
        )["data"]
        nested = _success(await call("branch_add", parent_id=branch["id"], title="Nested branch"))[
            "data"
        ]
        deep_leaf = _success(
            await call("leaf_add", parent_id=nested["id"], title="Deep scoped leaf")
        )["data"]
        outside = _success(await call("leaf_add", parent_id=root_id, title="Outside leaf"))["data"]
        _success(await call("leaf_claim", leaf_id=deep_leaf["id"]))

        whole = _success(await call("tree_overview", max_depth=3))["data"]
        assert whole["branch_id"] is None
        assert whole["total_visible_nodes"] == 6
        assert whole["leaf_status_counts"]["open"] == 2
        assert whole["leaf_status_counts"]["in_progress"] == 1
        assert whole["scope_leaf_status_counts"] == {
            "open": 2,
            "in_progress": 1,
            "blocked": 0,
            "done": 0,
            "dropped": 0,
        }
        whole_by_id = {node["id"]: node for node in whole["nodes"]}
        assert whole_by_id[root_id]["subtree_leaf_status_counts"] == {
            "open": 2,
            "in_progress": 1,
            "blocked": 0,
            "done": 0,
            "dropped": 0,
        }
        assert whole_by_id[branch["id"]]["subtree_leaf_status_counts"] == {
            "open": 1,
            "in_progress": 1,
            "blocked": 0,
            "done": 0,
            "dropped": 0,
        }
        assert whole_by_id[deep_leaf["id"]]["subtree_leaf_status_counts"] == {
            "open": 0,
            "in_progress": 1,
            "blocked": 0,
            "done": 0,
            "dropped": 0,
        }

        scoped = _success(await call("tree_overview", branch_id=branch["id"], max_depth=1))["data"]
        assert scoped["branch_id"] == branch["id"]
        assert [node["id"] for node in scoped["nodes"]] == [
            branch["id"],
            first_leaf["id"],
            nested["id"],
        ]
        assert [node["depth"] for node in scoped["nodes"]] == [0, 1, 1]
        assert scoped["nodes"][0]["parent_id"] == root_id
        assert scoped["nodes"][2]["child_count"] == 1
        assert scoped["nodes"][0]["subtree_leaf_status_counts"] == {
            "open": 1,
            "in_progress": 1,
            "blocked": 0,
            "done": 0,
            "dropped": 0,
        }
        assert scoped["nodes"][2]["subtree_leaf_status_counts"] == {
            "open": 0,
            "in_progress": 1,
            "blocked": 0,
            "done": 0,
            "dropped": 0,
        }
        assert scoped["total_visible_nodes"] == 3
        assert scoped["leaf_status_counts"] == {
            "open": 1,
            "in_progress": 0,
            "blocked": 0,
            "done": 0,
            "dropped": 0,
        }
        assert scoped["scope_leaf_status_counts"] == {
            "open": 1,
            "in_progress": 1,
            "blocked": 0,
            "done": 0,
            "dropped": 0,
        }
        assert scoped["truncated_reasons"] == ["max_depth"]
        assert deep_leaf["id"] not in {node["id"] for node in scoped["nodes"]}
        assert outside["id"] not in {node["id"] for node in scoped["nodes"]}

        full = _success(await call("tree_overview", branch_id=branch["id"], max_depth=3))["data"]
        assert [node["id"] for node in full["nodes"]] == [
            branch["id"],
            first_leaf["id"],
            nested["id"],
            deep_leaf["id"],
        ]
        assert [node["depth"] for node in full["nodes"]] == [0, 1, 1, 2]
        assert full["total_visible_nodes"] == 4
        assert full["leaf_status_counts"]["in_progress"] == 1
        assert full["leaf_status_counts"]["open"] == 1
        assert full["truncated"] is False
        full_by_id = {node["id"]: node for node in full["nodes"]}
        assert full_by_id[deep_leaf["id"]]["active_claim"]["actor"] == "alice"
        assert full_by_id[branch["id"]]["last_activity_at"] is not None

        first_page = _success(
            await call("tree_overview", branch_id=branch["id"], max_depth=3, limit=2)
        )["data"]
        assert [node["id"] for node in first_page["nodes"]] == [
            branch["id"],
            first_leaf["id"],
        ]
        assert first_page["total_visible_nodes"] == 4
        assert first_page["next_cursor"] is not None
        assert first_page["nodes"][0]["subtree_leaf_status_counts"] == {
            "open": 1,
            "in_progress": 1,
            "blocked": 0,
            "done": 0,
            "dropped": 0,
        }
        assert first_page["nodes"][1]["subtree_leaf_status_counts"] == {
            "open": 1,
            "in_progress": 0,
            "blocked": 0,
            "done": 0,
            "dropped": 0,
        }
        remaining = _success(
            await call(
                "tree_overview",
                branch_id=branch["id"],
                max_depth=3,
                limit=2,
                cursor=first_page["next_cursor"],
            )
        )["data"]
        assert [node["id"] for node in remaining["nodes"]] == [nested["id"], deep_leaf["id"]]
        assert remaining["total_visible_nodes"] == 4
        assert remaining["next_cursor"] is None
        assert remaining["truncated"] is False
        assert remaining["nodes"][0]["subtree_leaf_status_counts"] == {
            "open": 0,
            "in_progress": 1,
            "blocked": 0,
            "done": 0,
            "dropped": 0,
        }
        assert remaining["nodes"][1]["subtree_leaf_status_counts"] == {
            "open": 0,
            "in_progress": 1,
            "blocked": 0,
            "done": 0,
            "dropped": 0,
        }

        wrong_kind = await call("tree_overview", branch_id=first_leaf["id"])
        error = _error(wrong_kind, "INVALID_NODE_KIND")
        assert error["error"]["details"]["field"] == "branch_id"
        _error(await call("tree_overview", branch_id="not-a-uuid"), "INVALID_ARGUMENT")

    _run(scenario())


def test_tree_overview_focus_header_and_cursor_binding_through_mcp(tmp_path: Path) -> None:
    workspace, root_id = _init_workspace(tmp_path)

    async def scenario() -> None:
        server = build_server(workspace=workspace, actor="alice")

        async def call(name: str, **arguments: Any) -> Any:
            return await server.call_tool(name, arguments)

        first = _success(await call("branch_add", parent_id=root_id, title="First branch"))["data"]
        second = _success(await call("branch_add", parent_id=root_id, title="Second branch"))[
            "data"
        ]
        for branch in (first, second):
            _success(await call("leaf_add", parent_id=branch["id"], title="Child one"))
            _success(await call("leaf_add", parent_id=branch["id"], title="Child two"))

        header = _success(await call("tree_overview", branch_id=first["id"], max_depth=0))["data"]
        assert [node["id"] for node in header["nodes"]] == [first["id"]]
        assert header["nodes"][0]["child_count"] == 2
        assert header["nodes"][0]["subtree_leaf_status_counts"] == {
            "open": 2,
            "in_progress": 0,
            "blocked": 0,
            "done": 0,
            "dropped": 0,
        }
        assert header["truncated_reasons"] == ["max_depth"]
        assert all(value == 0 for value in header["leaf_status_counts"].values())

        _error(await call("tree_overview", max_depth=0), "INVALID_ARGUMENT")
        focused = _success(await call("tree_overview", branch_id=first["id"], limit=1))["data"]
        assert focused["next_cursor"] is not None
        rejected = await call(
            "tree_overview", branch_id=second["id"], cursor=focused["next_cursor"]
        )
        error = _error(rejected, "INVALID_ARGUMENT")
        assert error["error"]["details"] == {"field": "cursor"}
        for changed_options in (
            {"max_depth": 1},
            {"include_archived": True},
            {"dormant_after_days": 31},
        ):
            rejected = await call(
                "tree_overview",
                branch_id=first["id"],
                cursor=focused["next_cursor"],
                **changed_options,
            )
            error = _error(rejected, "INVALID_ARGUMENT")
            assert error["error"]["details"] == {"field": "cursor"}
            assert "different query context" in error["error"]["message"]
        resumed = _success(
            await call(
                "tree_overview",
                branch_id=first["id"].upper(),
                limit=2,
                cursor=focused["next_cursor"],
            )
        )["data"]
        assert len(resumed["nodes"]) == 2
        assert resumed["nodes"][0]["id"] != focused["nodes"][0]["id"]

    _run(scenario())


def test_node_get_ancestors_include_summary_pointer_through_mcp(tmp_path: Path) -> None:
    workspace, root_id = _init_workspace(tmp_path)

    async def scenario() -> None:
        server = build_server(workspace=workspace, actor="alice")

        async def call(name: str, **arguments: Any) -> Any:
            return await server.call_tool(name, arguments)

        root_summary = _success(
            await call(
                "doc_create",
                node_id=root_id,
                title="Shared root guide",
                content="Read this shared context first.",
                role="summary",
            )
        )["data"]["document"]
        branch = _success(await call("branch_add", parent_id=root_id, title="Branch"))["data"]
        leaf = _success(await call("leaf_add", parent_id=branch["id"], title="Leaf"))["data"]

        detail = _success(await call("node_get", node_id=leaf["id"]))["data"]
        assert [item["id"] for item in detail["ancestors"]] == [root_id, branch["id"]]
        pointer = detail["ancestors"][0]["summary_document"]
        assert pointer["id"] == root_summary["id"]
        assert pointer["role"] == "summary"
        assert pointer["title"] == "Shared root guide"
        assert pointer["current_revision"] == 1
        assert "content" not in pointer
        assert detail["ancestors"][1]["summary_document"] is None

        document = _success(await call("doc_get", document_id=pointer["id"]))["data"]
        assert document["revision"]["content"] == "Read this shared context first."

    _run(scenario())


def test_tree_overview_recent_sort_through_mcp(tmp_path: Path) -> None:
    workspace, root_id = _init_workspace(tmp_path)

    class SeedClock:
        def __init__(self) -> None:
            self.current = datetime(2026, 1, 1, tzinfo=timezone.utc)

        def now(self) -> datetime:
            return self.current

        def advance(self, **delta: float) -> None:
            self.current += timedelta(**delta)

    clock = SeedClock()
    db_path = workspace / ".task-tree" / "tree.db"
    with TaskTree.open(db_path, actor="seed", clock=clock) as tree:
        quiet = tree.branch_add(root_id, title="Quiet older branch")
        clock.advance(minutes=1)
        recent = tree.branch_add(root_id, title="Recently active branch")
        clock.advance(minutes=1)
        recent_leaf = tree.leaf_add(recent["id"], title="Recent branch leaf")

    async def scenario() -> None:
        server = build_server(workspace=workspace, actor="alice")

        async def call(name: str, **arguments: Any) -> Any:
            return await server.call_tool(name, arguments)

        default = _success(await call("tree_overview", max_depth=3))["data"]
        assert default["sort"] == "created"
        assert [node["id"] for node in default["nodes"]] == [
            root_id,
            quiet["id"],
            recent["id"],
            recent_leaf["id"],
        ]

        latest = _success(await call("tree_overview", max_depth=3, sort="recent", limit=2))["data"]
        assert latest["sort"] == "recent"
        assert len(latest["nodes"]) == 2
        assert [node["id"] for node in latest["nodes"]] == [root_id, recent["id"]]
        assert latest["total_visible_nodes"] == default["total_visible_nodes"]
        assert latest["leaf_status_counts"] == default["leaf_status_counts"]
        assert latest["next_cursor"] is not None
        mismatch = _error(
            await call("tree_overview", max_depth=3, limit=2, cursor=latest["next_cursor"]),
            "INVALID_ARGUMENT",
        )
        assert mismatch["error"]["details"] == {"field": "cursor"}
        resumed = _success(
            await call(
                "tree_overview",
                max_depth=3,
                sort="recent",
                limit=2,
                cursor=latest["next_cursor"],
            )
        )["data"]
        assert [node["id"] for node in resumed["nodes"]] == [
            quiet["id"],
            recent_leaf["id"],
        ]
        assert resumed["next_cursor"] is None

        invalid = _error(await call("tree_overview", sort="newest"), "INVALID_ARGUMENT")
        # The MCP input schema rejects values outside the Literal before the
        # domain service runs; the authoritative field-level bound belongs to
        # the domain parameter tests and the exposed enum is checked above.
        assert invalid["error"]["details"]["tool"] == "tree_overview"

    _run(scenario())


def test_tree_overview_leaf_statuses_through_mcp(tmp_path: Path) -> None:
    workspace, root_id = _init_workspace(tmp_path)
    db_path = workspace / ".task-tree" / "tree.db"
    with TaskTree.open(db_path, actor="seed") as tree:
        active = tree.branch_add(root_id, title="Active delivery")
        open_leaf = tree.leaf_add(active["id"], title="Open work")
        finished = tree.branch_add(root_id, title="Finished delivery")
        done_leaf = tree.leaf_add(finished["id"], title="Delivered work")
        claim = tree.leaf_claim(done_leaf["id"])
        tree.leaf_finish(
            done_leaf["id"],
            claim_id=claim["claim_id"],
            fence=claim["fence"],
            outcome="done",
        )

    async def scenario() -> None:
        server = build_server(workspace=workspace, actor="alice")

        async def call(name: str, **arguments: Any) -> Any:
            return await server.call_tool(name, arguments)

        default = _success(await call("tree_overview"))["data"]
        assert default["leaf_statuses"] == []
        assert len(default["nodes"]) == 5
        full_scope = {"open": 1, "in_progress": 0, "blocked": 0, "done": 1, "dropped": 0}
        assert default["scope_leaf_status_counts"] == full_scope

        done = _success(await call("tree_overview", leaf_statuses=["done"]))["data"]
        assert done["leaf_statuses"] == ["done"]
        assert [node["id"] for node in done["nodes"]] == [
            root_id,
            finished["id"],
            done_leaf["id"],
        ]
        assert done["total_visible_nodes"] == 3
        assert done["scope_leaf_status_counts"] == full_scope

        first = _success(await call("tree_overview", leaf_statuses=["open"], limit=2))["data"]
        assert first["leaf_statuses"] == ["open"]
        assert [node["id"] for node in first["nodes"]] == [root_id, active["id"]]
        assert first["next_cursor"] is not None
        assert first["scope_leaf_status_counts"] == full_scope

        omitted = _error(
            await call("tree_overview", limit=2, cursor=first["next_cursor"]),
            "INVALID_ARGUMENT",
        )
        assert omitted["error"]["details"] == {"field": "cursor"}
        canonical = _success(
            await call(
                "tree_overview",
                leaf_statuses=["open", "open"],
                limit=3,
                cursor=first["next_cursor"],
            )
        )["data"]
        assert canonical["leaf_statuses"] == ["open"]
        assert [node["id"] for node in canonical["nodes"]] == [open_leaf["id"]]
        assert canonical["next_cursor"] is None
        assert canonical["scope_leaf_status_counts"] == full_scope

        multiple = _success(await call("tree_overview", leaf_statuses=["dropped", "open"]))["data"]
        assert multiple["leaf_statuses"] == ["open", "dropped"]
        assert multiple["total_visible_nodes"] == 3
        assert multiple["scope_leaf_status_counts"] == full_scope

        invalid = _error(await call("tree_overview", leaf_statuses=[]), "INVALID_ARGUMENT")
        assert invalid["error"]["details"] == {"field": "leaf_statuses"}

    _run(scenario())


def test_leaf_list_updated_sort_through_mcp(tmp_path: Path) -> None:
    workspace, root_id = _init_workspace(tmp_path)

    class SeedClock:
        def __init__(self) -> None:
            self.current = datetime(2026, 1, 1, tzinfo=timezone.utc)

        def now(self) -> datetime:
            return self.current

        def advance(self, **delta: float) -> None:
            self.current += timedelta(**delta)

    clock = SeedClock()
    db_path = workspace / ".task-tree" / "tree.db"
    with TaskTree.open(db_path, actor="seed", clock=clock) as tree:
        branch = tree.branch_add(root_id, title="Queue ordering")
        older = tree.leaf_add(branch["id"], title="Older leaf")
        same_time = tree.leaf_add(branch["id"], title="Same-time leaf")
        clock.advance(minutes=1)
        newer = tree.leaf_add(branch["id"], title="Newer leaf")
        clock.advance(minutes=1)
        tree.leaf_block(older["id"], reason="Waiting for review")
        tree.leaf_claim(newer["id"])

    async def scenario() -> None:
        server = build_server(workspace=workspace, actor="alice")

        async def call(name: str, **arguments: Any) -> Any:
            return await server.call_tool(name, arguments)

        created = _success(await call("leaf_list"))["data"]
        assert created["sort"] == "created"
        assert [item["id"] for item in created["leaves"]] == [
            older["id"],
            same_time["id"],
            newer["id"],
        ]
        updated = _success(await call("leaf_list", sort="updated", limit=2))["data"]
        assert updated["sort"] == "updated"
        assert [item["id"] for item in updated["leaves"]] == [older["id"], newer["id"]]
        assert updated["leaves"][0]["updated_at"] == updated["leaves"][1]["updated_at"]
        assert updated["total_matches"] == 3
        assert updated["truncated"] is True
        mismatch = _error(
            await call("leaf_list", limit=2, cursor=updated["next_cursor"]),
            "INVALID_ARGUMENT",
        )
        assert mismatch["error"]["details"] == {"field": "cursor"}
        resumed = _success(
            await call(
                "leaf_list",
                sort="updated",
                limit=2,
                cursor=updated["next_cursor"],
            )
        )["data"]
        assert resumed["sort"] == "updated"
        assert [item["id"] for item in resumed["leaves"]] == [same_time["id"]]
        assert resumed["next_cursor"] is None
        invalid = _error(await call("leaf_list", sort="newest"), "INVALID_ARGUMENT")
        assert invalid["error"]["details"]["tool"] == "leaf_list"

    _run(scenario())


def test_leaf_list_closed_sort_through_mcp(tmp_path: Path) -> None:
    workspace, root_id = _init_workspace(tmp_path)

    class SeedClock:
        def __init__(self) -> None:
            self.current = datetime(2026, 1, 1, tzinfo=timezone.utc)

        def now(self) -> datetime:
            return self.current

        def advance(self, **delta: float) -> None:
            self.current += timedelta(**delta)

    clock = SeedClock()
    db_path = workspace / ".task-tree" / "tree.db"
    with TaskTree.open(db_path, actor="seed", clock=clock) as tree:
        branch = tree.branch_add(root_id, title="Completed queue")
        first_done = tree.leaf_add(branch["id"], title="First finished")
        second_done = tree.leaf_add(branch["id"], title="Second finished")
        open_leaf = tree.leaf_add(branch["id"], title="Still open")
        clock.advance(minutes=1)
        latest_done = tree.leaf_add(branch["id"], title="Latest finished")
        for leaf, wait in ((first_done, 1), (second_done, 1), (latest_done, 1)):
            clock.advance(minutes=wait)
            claim = tree.leaf_claim(leaf["id"])
            tree.leaf_finish(
                leaf["id"],
                claim_id=claim["claim_id"],
                fence=claim["fence"],
                outcome="done",
            )

    async def scenario() -> None:
        server = build_server(workspace=workspace, actor="alice")

        async def call(name: str, **arguments: Any) -> Any:
            return await server.call_tool(name, arguments)

        closed = _success(await call("leaf_list", sort="closed", limit=2))["data"]
        assert closed["sort"] == "closed"
        assert [item["id"] for item in closed["leaves"]] == [
            latest_done["id"],
            second_done["id"],
        ]
        assert closed["total_matches"] == 4
        assert closed["truncated"] is True
        assert all(item["closed_at"] is not None for item in closed["leaves"])
        mismatch = _error(
            await call("leaf_list", limit=2, cursor=closed["next_cursor"]),
            "INVALID_ARGUMENT",
        )
        assert mismatch["error"]["details"] == {"field": "cursor"}
        resumed = _success(
            await call(
                "leaf_list",
                sort="closed",
                limit=3,
                cursor=closed["next_cursor"],
            )
        )["data"]
        assert resumed["sort"] == "closed"
        assert resumed["limit"] == 3
        assert [item["id"] for item in resumed["leaves"]] == [first_done["id"], open_leaf["id"]]
        assert resumed["leaves"][0]["closed_at"] is not None
        assert resumed["leaves"][1]["closed_at"] is None
        assert resumed["next_cursor"] is None

        ascending = _success(
            await call(
                "leaf_list",
                sort="closed_asc",
                status="done",
                limit=1,
                include_details=True,
            )
        )["data"]
        assert ascending["sort"] == "closed_asc"
        assert [item["id"] for item in ascending["leaves"]] == [first_done["id"]]
        assert ascending["total_matches"] == 3
        assert ascending["status_counts"] == {
            "open": 0,
            "in_progress": 0,
            "blocked": 0,
            "done": 3,
            "dropped": 0,
        }
        assert "done_criteria" in ascending["leaves"][0]
        assert ascending["next_cursor"]
        all_ascending = _success(await call("leaf_list", sort="closed_asc"))["data"]
        assert [item["id"] for item in all_ascending["leaves"]] == [
            first_done["id"],
            second_done["id"],
            latest_done["id"],
            open_leaf["id"],
        ]
        assert all_ascending["leaves"][-1]["closed_at"] is None
        mismatch = _error(
            await call(
                "leaf_list",
                sort="closed",
                status="done",
                limit=2,
                cursor=ascending["next_cursor"],
            ),
            "INVALID_ARGUMENT",
        )
        assert mismatch["error"]["details"] == {"field": "cursor"}
        resumed_ascending = _success(
            await call(
                "leaf_list",
                sort="closed_asc",
                status="done",
                limit=2,
                cursor=ascending["next_cursor"],
            )
        )["data"]
        assert [item["id"] for item in resumed_ascending["leaves"]] == [
            second_done["id"],
            latest_done["id"],
        ]
        assert resumed_ascending["next_cursor"] is None

    _run(scenario())


def test_leaf_list_title_contains_through_mcp(tmp_path: Path) -> None:
    workspace, root_id = _init_workspace(tmp_path)
    db_path = workspace / ".task-tree" / "tree.db"
    with TaskTree.open(db_path, actor="seed") as tree:
        branch = tree.branch_add(root_id, title="Firmware queue")
        first = tree.leaf_add(branch["id"], title="Firmware Update Planner")
        second = tree.leaf_add(branch["id"], title="Review firmware update checklist")
        unrelated = tree.leaf_add(branch["id"], title="Unrelated task")
        wide = tree.leaf_add(branch["id"], title="ＦＩＲＭＷＡＲＥ Straße")
        parent_only = tree.branch_add(root_id, title="Parent-only keyword")
        child_other = tree.leaf_add(parent_only["id"], title="Other leaf")

    async def scenario() -> None:
        server = build_server(workspace=workspace, actor="mcp-title-reader")

        async def call(name: str, **arguments: Any) -> Any:
            return await server.call_tool(name, arguments)

        first_page = _success(
            await call("leaf_list", title_contains="  firmware UPDATE  ", limit=1)
        )["data"]
        assert first_page["filters"]["title_contains"] == "firmware UPDATE"
        assert first_page["total_matches"] == 2
        assert [item["id"] for item in first_page["leaves"]] == [first["id"]]
        assert first_page["truncated"] is True
        assert first_page["leaves"][0]["parent_title"] == "Firmware queue"

        mismatch = _error(
            await call(
                "leaf_list",
                title_contains="firmware",
                limit=5,
                cursor=first_page["next_cursor"],
            ),
            "INVALID_ARGUMENT",
        )
        assert mismatch["error"]["details"]["field"] == "cursor"
        resumed = _success(
            await call(
                "leaf_list",
                title_contains="ＦＩＲＭＷＡＲＥ update",
                limit=5,
                cursor=first_page["next_cursor"],
            )
        )["data"]
        assert resumed["filters"]["title_contains"] == "ＦＩＲＭＷＡＲＥ update"
        assert [item["id"] for item in resumed["leaves"]] == [second["id"]]
        assert resumed["next_cursor"] is None

        folded = _success(await call("leaf_list", title_contains="STRASSE"))["data"]
        assert [item["id"] for item in folded["leaves"]] == [wide["id"]]
        assert unrelated["id"] not in {item["id"] for item in folded["leaves"]}
        parent_keyword = _success(await call("leaf_list", title_contains="Parent-only keyword"))[
            "data"
        ]
        assert parent_keyword["total_matches"] == 0
        assert child_other["id"] not in {item["id"] for item in parent_keyword["leaves"]}
        for invalid in ("", "   "):
            error = _error(await call("leaf_list", title_contains=invalid), "INVALID_ARGUMENT")
            assert error["error"]["details"]["field"] == "title_contains"

    _run(scenario())


def test_leaf_list_parent_title_contains_through_mcp(tmp_path: Path) -> None:
    workspace, root_id = _init_workspace(tmp_path)
    db_path = workspace / ".task-tree" / "tree.db"
    with TaskTree.open(db_path, actor="seed") as tree:
        alpha = tree.branch_add(root_id, title="Firmware Core")
        first = tree.leaf_add(alpha["id"], title="Ready alpha leaf")
        nested = tree.branch_add(alpha["id"], title="Nested Lab")
        nested_leaf = tree.leaf_add(nested["id"], title="Firmware nested leaf")
        beta = tree.branch_add(root_id, title="Firmware Beta")
        second = tree.leaf_add(beta["id"], title="Blocked beta leaf")
        tree.leaf_block(second["id"], reason="Waiting")
        garden = tree.branch_add(root_id, title="Garden")
        garden_leaf = tree.leaf_add(garden["id"], title="Firmware in leaf title only")
        legacy = tree.branch_add(root_id, title="Legacy Firmware")
        archived = tree.leaf_add(legacy["id"], title="Archived parent match")
        tree.branch_archive(legacy["id"])
    with sqlite3.connect(db_path) as conn:
        before_counts = {
            table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            for table in ("nodes", "claims", "outputs", "sediments", "events")
        }

    async def scenario() -> None:
        server = build_server(workspace=workspace, actor="mcp-parent-title-reader")

        async def call(name: str, **arguments: Any) -> Any:
            return await server.call_tool(name, arguments)

        filtered = _success(await call("leaf_list", parent_title_contains="  firmware  "))["data"]
        assert filtered["filters"]["parent_title_contains"] == "firmware"
        assert filtered["filters"]["title_contains"] is None
        assert filtered["total_matches"] == 2
        assert filtered["status_counts"] == {
            "open": 1,
            "in_progress": 0,
            "blocked": 1,
            "done": 0,
            "dropped": 0,
        }
        assert [item["id"] for item in filtered["leaves"]] == [first["id"], second["id"]]
        for item in filtered["leaves"]:
            assert item["id"] not in {
                nested_leaf["id"],
                garden_leaf["id"],
                archived["id"],
            }
            assert "brief" not in item
            assert "done_criteria" not in item

        folded = _success(await call("leaf_list", parent_title_contains="ＦＩＲＭＷＡＲＥ"))["data"]
        assert [item["id"] for item in folded["leaves"]] == [first["id"], second["id"]]
        included = _success(
            await call(
                "leaf_list",
                parent_title_contains="firmware",
                include_archived=True,
            )
        )["data"]
        assert [item["id"] for item in included["leaves"]] == [
            first["id"],
            second["id"],
            archived["id"],
        ]
        combined = _success(
            await call(
                "leaf_list",
                parent_title_contains="firmware",
                title_contains="BLOCKED",
            )
        )["data"]
        assert combined["filters"]["parent_title_contains"] == "firmware"
        assert combined["filters"]["title_contains"] == "BLOCKED"
        assert [item["id"] for item in combined["leaves"]] == [second["id"]]
        nested_only = _success(
            await call(
                "leaf_list",
                parent_title_contains="firmware",
                branch_id=nested["id"],
            )
        )["data"]
        assert nested_only["leaves"] == []
        assert nested_only["total_matches"] == 0
        direct_nested = _success(await call("leaf_list", parent_title_contains="NESTED LAB"))[
            "data"
        ]
        assert [item["id"] for item in direct_nested["leaves"]] == [nested_leaf["id"]]

        first_page = _success(await call("leaf_list", parent_title_contains="firmware", limit=1))[
            "data"
        ]
        assert [item["id"] for item in first_page["leaves"]] == [first["id"]]
        assert first_page["total_matches"] == 2
        assert first_page["truncated"] is True
        mismatch = _error(
            await call("leaf_list", cursor=first_page["next_cursor"]),
            "INVALID_ARGUMENT",
        )
        assert mismatch["error"]["details"]["field"] == "cursor"
        mismatch = _error(
            await call(
                "leaf_list",
                parent_title_contains="beta",
                cursor=first_page["next_cursor"],
            ),
            "INVALID_ARGUMENT",
        )
        assert mismatch["error"]["details"]["field"] == "cursor"
        resumed = _success(
            await call(
                "leaf_list",
                parent_title_contains="  ＦＩＲＭＷＡＲＥ  ",
                limit=2,
                cursor=first_page["next_cursor"],
                include_details=True,
            )
        )["data"]
        assert resumed["filters"]["parent_title_contains"] == "ＦＩＲＭＷＡＲＥ"
        assert [item["id"] for item in resumed["leaves"]] == [second["id"]]
        assert resumed["total_matches"] == 2
        assert resumed["status_counts"] == first_page["status_counts"]
        assert resumed["truncated"] is False
        assert resumed["next_cursor"] is None

        for invalid in ("", "   ", "firmware\nbeta", "firmware\x00beta"):
            error = _error(
                await call("leaf_list", parent_title_contains=invalid),
                "INVALID_ARGUMENT",
            )
            assert error["error"]["details"]["field"] == "parent_title_contains"

    _run(scenario())
    with sqlite3.connect(db_path) as conn:
        assert {
            table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            for table in ("nodes", "claims", "outputs", "sediments", "events")
        } == before_counts


def test_leaf_list_title_sort_through_mcp(tmp_path: Path) -> None:
    workspace, root_id = _init_workspace(tmp_path)
    db_path = workspace / ".task-tree" / "tree.db"
    with TaskTree.open(db_path, actor="seed") as tree:
        branch = tree.branch_add(root_id, title="Title sorting queue")
        zeta = tree.leaf_add(branch["id"], title="zeta")
        wide_alpha = tree.leaf_add(branch["id"], title="ＡＬＰＨＡ")
        alpha = tree.leaf_add(branch["id"], title="alpha")
        punctuation = tree.leaf_add(branch["id"], title="! alpha")
        numeric = tree.leaf_add(branch["id"], title="10 tasks")

    async def scenario() -> None:
        server = build_server(workspace=workspace, actor="mcp-title-sort-reader")

        async def call(name: str, **arguments: Any) -> Any:
            return await server.call_tool(name, arguments)

        first_page = _success(await call("leaf_list", sort="title", limit=2))["data"]
        assert first_page["sort"] == "title"
        assert first_page["total_matches"] == 5
        assert [item["id"] for item in first_page["leaves"]] == [
            punctuation["id"],
            numeric["id"],
        ]
        assert first_page["truncated"] is True
        mismatch = _error(
            await call("leaf_list", limit=2, cursor=first_page["next_cursor"]),
            "INVALID_ARGUMENT",
        )
        assert mismatch["error"]["details"]["field"] == "cursor"
        resumed = _success(
            await call(
                "leaf_list",
                sort="title",
                limit=3,
                cursor=first_page["next_cursor"],
            )
        )["data"]
        assert resumed["sort"] == "title"
        assert [item["id"] for item in resumed["leaves"]] == [
            wide_alpha["id"],
            alpha["id"],
            zeta["id"],
        ]
        titles = {item["id"]: item["title"] for item in resumed["leaves"]}
        assert titles[wide_alpha["id"]] == "ＡＬＰＨＡ"
        assert titles[alpha["id"]] == "alpha"
        assert resumed["next_cursor"] is None

        filtered = _success(await call("leaf_list", sort="title", title_contains="ALPHA"))["data"]
        assert [item["id"] for item in filtered["leaves"]] == [
            punctuation["id"],
            wide_alpha["id"],
            alpha["id"],
        ]
        invalid = _error(await call("leaf_list", sort="alphabetical"), "INVALID_ARGUMENT")
        assert invalid["error"]["details"]["tool"] == "leaf_list"

    _run(scenario())


def test_leaf_list_updated_asc_through_mcp(tmp_path: Path) -> None:
    workspace, root_id = _init_workspace(tmp_path)

    class SeedClock:
        def __init__(self) -> None:
            self.current = datetime.now(timezone.utc)

        def now(self) -> datetime:
            return self.current

        def advance(self, **delta: float) -> None:
            self.current += timedelta(**delta)

    clock = SeedClock()
    db_path = workspace / ".task-tree" / "tree.db"
    with TaskTree.open(db_path, actor="seed", clock=clock) as tree:
        branch = tree.branch_add(root_id, title="Staleness ordering")
        oldest = tree.leaf_add(branch["id"], title="Oldest open")
        tie = tree.leaf_add(branch["id"], title="Same-time open")
        clock.advance(minutes=1)
        middle = tree.leaf_add(branch["id"], title="Middle done")
        clock.advance(minutes=1)
        latest = tree.leaf_add(branch["id"], title="Latest claimed")
        tree.leaf_claim(latest["id"])
        clock.advance(minutes=1)
        done_claim = tree.leaf_claim(middle["id"])
        tree.leaf_finish(
            middle["id"],
            claim_id=done_claim["claim_id"],
            fence=done_claim["fence"],
            outcome="done",
        )

    async def scenario() -> None:
        server = build_server(workspace=workspace, actor="mcp-oldest-reader")

        async def call(name: str, **arguments: Any) -> Any:
            return await server.call_tool(name, arguments)

        created = _success(await call("leaf_list"))["data"]
        assert [item["id"] for item in created["leaves"]] == [
            oldest["id"],
            tie["id"],
            middle["id"],
            latest["id"],
        ]
        first_page = _success(await call("leaf_list", sort="updated_asc", limit=2))["data"]
        assert first_page["sort"] == "updated_asc"
        assert first_page["total_matches"] == 4
        assert [item["id"] for item in first_page["leaves"]] == [oldest["id"], tie["id"]]
        assert first_page["truncated"] is True
        mismatch = _error(
            await call("leaf_list", limit=2, cursor=first_page["next_cursor"]),
            "INVALID_ARGUMENT",
        )
        assert mismatch["error"]["details"] == {"field": "cursor"}
        resumed = _success(
            await call(
                "leaf_list",
                sort="updated_asc",
                limit=3,
                cursor=first_page["next_cursor"],
            )
        )["data"]
        assert resumed["sort"] == "updated_asc"
        assert [item["id"] for item in resumed["leaves"]] == [latest["id"], middle["id"]]
        assert resumed["leaves"][0]["active_claim"] is not None
        assert resumed["leaves"][1]["effective_status"] == "done"
        assert resumed["next_cursor"] is None

        filtered = _success(
            await call("leaf_list", sort="updated_asc", status="open", unclaimed=True)
        )["data"]
        assert [item["id"] for item in filtered["leaves"]] == [oldest["id"], tie["id"]]
        invalid = _error(await call("leaf_list", sort="oldest"), "INVALID_ARGUMENT")
        assert invalid["error"]["details"]["tool"] == "leaf_list"

    _run(scenario())


def test_leaf_list_unclaimed_through_mcp(tmp_path: Path) -> None:
    workspace, root_id = _init_workspace(tmp_path)
    db_path = workspace / ".task-tree" / "tree.db"
    with TaskTree.open(db_path, actor="seed") as tree:
        branch = tree.branch_add(root_id, title="Shared queue")
        first = tree.leaf_add(branch["id"], title="First available")
        second = tree.leaf_add(branch["id"], title="Second available")
        claimed = tree.leaf_add(branch["id"], title="Actively claimed")
        tree.leaf_claim(claimed["id"])

    async def scenario() -> None:
        server = build_server(workspace=workspace, actor="mcp-unclaimed-reader")

        async def call(name: str, **arguments: Any) -> Any:
            return await server.call_tool(name, arguments)

        default_view = _success(await call("leaf_list"))["data"]
        assert default_view["filters"]["unclaimed"] is False
        assert [item["id"] for item in default_view["leaves"]] == [
            first["id"],
            second["id"],
            claimed["id"],
        ]
        available = _success(await call("leaf_list", unclaimed=True))["data"]
        assert available["filters"]["unclaimed"] is True
        assert available["total_matches"] == 2
        assert [item["id"] for item in available["leaves"]] == [first["id"], second["id"]]
        assert all(item["active_claim"] is None for item in available["leaves"])
        explicit_false = _success(await call("leaf_list", unclaimed=False))["data"]
        assert explicit_false["filters"]["unclaimed"] is False
        assert [item["id"] for item in explicit_false["leaves"]] == [
            first["id"],
            second["id"],
            claimed["id"],
        ]

        first_page = _success(await call("leaf_list", unclaimed=True, limit=1))["data"]
        assert [item["id"] for item in first_page["leaves"]] == [first["id"]]
        assert first_page["truncated"] is True
        for replacement in ({}, {"unclaimed": False}):
            mismatch = _error(
                await call(
                    "leaf_list",
                    limit=1,
                    cursor=first_page["next_cursor"],
                    **replacement,
                ),
                "INVALID_ARGUMENT",
            )
            assert mismatch["error"]["details"] == {"field": "cursor"}
        resumed = _success(
            await call(
                "leaf_list",
                unclaimed=True,
                limit=2,
                cursor=first_page["next_cursor"],
            )
        )["data"]
        assert [item["id"] for item in resumed["leaves"]] == [second["id"]]
        assert resumed["next_cursor"] is None

    _run(scenario())


def test_leaf_list_claimable_through_mcp(tmp_path: Path) -> None:
    workspace, root_id = _init_workspace(tmp_path)
    db_path = workspace / ".task-tree" / "tree.db"
    with TaskTree.open(db_path, actor="seed") as tree:
        branch = tree.branch_add(root_id, title="Shared executable queue")
        first = tree.leaf_add(branch["id"], title="First claimable")
        second = tree.leaf_add(branch["id"], title="Second claimable")
        claimed = tree.leaf_add(branch["id"], title="Actively claimed")
        tree.leaf_claim(claimed["id"])
        blocked = tree.leaf_add(branch["id"], title="Blocked without a claim")
        tree.leaf_block(blocked["id"], reason="Waiting for a decision")
        done = tree.leaf_add(branch["id"], title="Done without a claim")
        done_claim = tree.leaf_claim(done["id"])
        tree.leaf_finish(
            done["id"],
            claim_id=done_claim["claim_id"],
            fence=done_claim["fence"],
            outcome="done",
        )
        archived_branch = tree.branch_add(root_id, title="Archived queue")
        archived = tree.leaf_add(archived_branch["id"], title="Open archived by ancestor")
        tree.branch_archive(archived_branch["id"])
    with sqlite3.connect(db_path) as conn:
        counts = {
            table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            for table in ("nodes", "claims", "outputs", "sediments", "events")
        }

    async def scenario() -> None:
        server = build_server(workspace=workspace, actor="mcp-claimable-reader")

        async def call(name: str, **arguments: Any) -> Any:
            return await server.call_tool(name, arguments)

        default_view = _success(await call("leaf_list"))["data"]
        assert default_view["filters"]["claimable"] is False
        assert [item["id"] for item in default_view["leaves"]] == [
            first["id"],
            second["id"],
            claimed["id"],
            blocked["id"],
            done["id"],
        ]
        explicit_false = _success(await call("leaf_list", claimable=False))["data"]
        assert explicit_false == default_view
        unclaimed = _success(await call("leaf_list", unclaimed=True))["data"]
        assert unclaimed["filters"]["claimable"] is False
        assert [item["id"] for item in unclaimed["leaves"]] == [
            first["id"],
            second["id"],
            blocked["id"],
            done["id"],
        ]

        available = _success(await call("leaf_list", claimable=True))["data"]
        assert available["filters"]["claimable"] is True
        assert available["filters"]["unclaimed"] is False
        assert available["total_matches"] == 2
        assert [item["id"] for item in available["leaves"]] == [first["id"], second["id"]]
        assert all(item["effective_status"] == "open" for item in available["leaves"])
        assert all(item["active_claim"] is None for item in available["leaves"])
        assert archived["id"] not in json.dumps(available)
        assert "claim_id" not in json.dumps(available)
        assert '"fence"' not in json.dumps(available)

        same = _success(await call("leaf_list", claimable=True, unclaimed=True))["data"]
        assert same["leaves"] == available["leaves"]
        filtered = _success(await call("leaf_list", claimable=True, status="open"))["data"]
        assert filtered["leaves"] == available["leaves"]
        contradictory = _success(await call("leaf_list", claimable=True, status="blocked"))["data"]
        assert contradictory["leaves"] == []
        archive_inclusive = _success(
            await call("leaf_list", claimable=True, include_archived=True)
        )["data"]
        assert archive_inclusive["filters"]["include_archived"] is True
        assert archive_inclusive["leaves"] == available["leaves"]

        first_page = _success(await call("leaf_list", claimable=True, limit=1))["data"]
        assert [item["id"] for item in first_page["leaves"]] == [first["id"]]
        assert first_page["truncated"] is True
        for replacement in ({}, {"claimable": False}, {"claimable": True, "status": "blocked"}):
            mismatch = _error(
                await call(
                    "leaf_list",
                    limit=1,
                    cursor=first_page["next_cursor"],
                    **replacement,
                ),
                "INVALID_ARGUMENT",
            )
            assert mismatch["error"]["details"] == {"field": "cursor"}
        resumed = _success(
            await call(
                "leaf_list",
                claimable=True,
                limit=2,
                cursor=first_page["next_cursor"],
                include_details=True,
            )
        )["data"]
        assert [item["id"] for item in resumed["leaves"]] == [second["id"]]
        assert "brief" in resumed["leaves"][0]
        assert "done_criteria" in resumed["leaves"][0]
        assert resumed["next_cursor"] is None

    _run(scenario())
    with sqlite3.connect(db_path) as conn:
        after = {
            table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            for table in ("nodes", "claims", "outputs", "sediments", "events")
        }
    assert after == counts


def test_leaf_list_created_window_through_mcp(tmp_path: Path) -> None:
    workspace, root_id = _init_workspace(tmp_path)

    class SeedClock:
        def __init__(self) -> None:
            self.current = datetime.now(timezone.utc)

        def now(self) -> datetime:
            return self.current

        def advance(self, **delta: float) -> None:
            self.current += timedelta(**delta)

    clock = SeedClock()
    db_path = workspace / ".task-tree" / "tree.db"
    with TaskTree.open(db_path, actor="seed", clock=clock) as tree:
        branch = tree.branch_add(root_id, title="Creation window")
        old = tree.leaf_add(branch["id"], title="Old open")
        clock.advance(minutes=1)
        fresh = tree.leaf_add(branch["id"], title="Fresh open")
        clock.advance(minutes=1)
        done = tree.leaf_add(branch["id"], title="Done after creation")
        claim = tree.leaf_claim(done["id"])
        tree.leaf_finish(
            done["id"], claim_id=claim["claim_id"], fence=claim["fence"], outcome="done"
        )
        clock.advance(minutes=1)
        later = tree.leaf_add(branch["id"], title="Claimed later")
        clock.advance(seconds=10)
        tree.leaf_claim(later["id"])
    with sqlite3.connect(db_path) as conn:
        counts = {
            table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            for table in ("nodes", "claims", "outputs", "sediments", "events")
        }

    async def scenario() -> None:
        server = build_server(workspace=workspace, actor="mcp-created-reader")

        async def call(name: str, **arguments: Any) -> Any:
            return await server.call_tool(name, arguments)

        baseline = _success(await call("leaf_list", sort="created"))["data"]
        by_id = {item["id"]: item for item in baseline["leaves"]}
        t0 = by_id[old["id"]]["created_at"]
        t1 = by_id[fresh["id"]]["created_at"]
        t2 = by_id[done["id"]]["created_at"]
        t3 = by_id[later["id"]]["created_at"]
        assert t0 < t1 < t2 < t3
        assert baseline["filters"]["created_since"] is None
        assert baseline["filters"]["created_before"] is None
        assert baseline["filters"]["updated_since"] is None

        def plus_eight(timestamp: str) -> str:
            parsed = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
            return parsed.astimezone(timezone(timedelta(hours=8))).isoformat(
                timespec="milliseconds"
            )

        window = _success(
            await call(
                "leaf_list",
                created_since=plus_eight(t1),
                created_before=plus_eight(t3),
                sort="created",
            )
        )["data"]
        assert window["filters"]["created_since"] == t1
        assert window["filters"]["created_before"] == t3
        assert window["filters"]["updated_since"] is None
        assert [item["id"] for item in window["leaves"]] == [fresh["id"], done["id"]]
        assert window["total_matches"] == 2
        assert window["status_counts"]["open"] == 1
        assert window["status_counts"]["done"] == 1
        assert "claim_id" not in json.dumps(window)
        assert '"fence"' not in json.dumps(window)

        done_only = _success(
            await call(
                "leaf_list",
                created_since=t1,
                created_before=t3,
                status="done",
            )
        )["data"]
        assert [item["id"] for item in done_only["leaves"]] == [done["id"]]
        assert done_only["total_matches"] == 1
        upper_only = _success(await call("leaf_list", created_before=t2))["data"]
        assert [item["id"] for item in upper_only["leaves"]] == [old["id"], fresh["id"]]
        assert upper_only["filters"]["created_since"] is None
        lower_only = _success(await call("leaf_list", created_since=t1))["data"]
        assert [item["id"] for item in lower_only["leaves"]] == [
            fresh["id"],
            done["id"],
            later["id"],
        ]
        assert lower_only["filters"]["created_before"] is None
        assert [by_id[leaf["id"]]["created_at"] for leaf in lower_only["leaves"]] == [t1, t2, t3]
        assert by_id[later["id"]]["created_at"] < by_id[later["id"]]["updated_at"]
        empty = _success(await call("leaf_list", created_since=t2, created_before=t2))["data"]
        assert empty["leaves"] == []

        first_page = _success(
            await call(
                "leaf_list",
                created_since=t0,
                created_before=t3,
                sort="created",
                limit=1,
            )
        )["data"]
        assert [item["id"] for item in first_page["leaves"]] == [old["id"]]
        assert first_page["total_matches"] == 3
        assert first_page["truncated"] is True
        resumed = _success(
            await call(
                "leaf_list",
                created_since=plus_eight(t0),
                created_before=plus_eight(t3),
                sort="created",
                limit=2,
                cursor=first_page["next_cursor"],
            )
        )["data"]
        assert [item["id"] for item in resumed["leaves"]] == [fresh["id"], done["id"]]
        assert resumed["filters"]["created_before"] == t3
        assert resumed["next_cursor"] is None
        mismatch = _error(
            await call(
                "leaf_list",
                created_since=t1,
                created_before=t3,
                sort="created",
                limit=1,
                cursor=first_page["next_cursor"],
            ),
            "INVALID_ARGUMENT",
        )
        assert mismatch["error"]["details"] == {"field": "cursor"}

        reverse = _error(
            await call("leaf_list", created_since=t3, created_before=t1), "INVALID_ARGUMENT"
        )
        assert reverse["error"]["details"] == {"field": "created_before"}
        for field, invalid_value in (
            ("created_since", "2026-01-01T00:00:00"),
            ("created_since", "20260101T000010Z"),
            ("created_before", "9999-12-31T23:59:59-08:00"),
            ("created_before", "2026-W01-4T00:00:10Z"),
        ):
            robust = _error(await call("leaf_list", **{field: invalid_value}), "INVALID_ARGUMENT")
            assert robust["error"]["details"] == {"field": field}

        await call("leaf_list", created_since=t0, created_before=t3)

    _run(scenario())
    with sqlite3.connect(db_path) as conn:
        after = {
            table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            for table in ("nodes", "claims", "outputs", "sediments", "events")
        }
    assert after == counts


def test_leaf_list_updated_window_through_mcp(tmp_path: Path) -> None:
    workspace, root_id = _init_workspace(tmp_path)

    class SeedClock:
        def __init__(self) -> None:
            self.current = datetime.now(timezone.utc)

        def now(self) -> datetime:
            return self.current

        def advance(self, **delta: float) -> None:
            self.current += timedelta(**delta)

    clock = SeedClock()
    db_path = workspace / ".task-tree" / "tree.db"
    with TaskTree.open(db_path, actor="seed", clock=clock) as tree:
        branch = tree.branch_add(root_id, title="Recent update window")
        old = tree.leaf_add(branch["id"], title="Old open")
        clock.advance(minutes=1)
        fresh = tree.leaf_add(branch["id"], title="Fresh open")
        clock.advance(minutes=1)
        done = tree.leaf_add(branch["id"], title="Done in window")
        claim = tree.leaf_claim(done["id"])
        tree.leaf_finish(
            done["id"], claim_id=claim["claim_id"], fence=claim["fence"], outcome="done"
        )
        clock.advance(minutes=1)
        claimed = tree.leaf_add(branch["id"], title="Claimed at upper bound")
        tree.leaf_claim(claimed["id"])
    with sqlite3.connect(db_path) as conn:
        counts = {
            table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            for table in ("nodes", "claims", "outputs", "sediments", "events")
        }

    async def scenario() -> None:
        server = build_server(workspace=workspace, actor="mcp-window-reader")

        async def call(name: str, **arguments: Any) -> Any:
            return await server.call_tool(name, arguments)

        baseline = _success(await call("leaf_list", sort="updated_asc"))["data"]
        by_id = {item["id"]: item for item in baseline["leaves"]}
        t0 = by_id[old["id"]]["updated_at"]
        t1 = by_id[fresh["id"]]["updated_at"]
        t2 = by_id[done["id"]]["updated_at"]
        t3 = by_id[claimed["id"]]["updated_at"]
        assert t0 < t1 < t2 < t3
        assert baseline["filters"]["updated_since"] is None
        assert baseline["filters"]["updated_before"] is None

        def plus_eight(timestamp: str) -> str:
            parsed = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
            return parsed.astimezone(timezone(timedelta(hours=8))).isoformat(
                timespec="milliseconds"
            )

        window = _success(
            await call(
                "leaf_list",
                updated_since=plus_eight(t1),
                updated_before=plus_eight(t3),
                sort="updated_asc",
            )
        )["data"]
        assert window["filters"]["updated_since"] == t1
        assert window["filters"]["updated_before"] == t3
        assert [item["id"] for item in window["leaves"]] == [fresh["id"], done["id"]]
        assert window["total_matches"] == 2
        assert "claim_id" not in json.dumps(window)
        assert '"fence"' not in json.dumps(window)

        unclaimed = _success(
            await call(
                "leaf_list",
                updated_since=t1,
                updated_before=t3,
                unclaimed=True,
                status="open",
            )
        )["data"]
        assert [item["id"] for item in unclaimed["leaves"]] == [fresh["id"]]
        empty = _success(await call("leaf_list", updated_since=t2, updated_before=t2))["data"]
        assert empty["leaves"] == []

        first_page = _success(
            await call(
                "leaf_list",
                updated_since=t0,
                updated_before=t3,
                sort="updated_asc",
                limit=1,
            )
        )["data"]
        assert [item["id"] for item in first_page["leaves"]] == [old["id"]]
        assert first_page["truncated"] is True
        resumed = _success(
            await call(
                "leaf_list",
                updated_since=plus_eight(t0),
                updated_before=plus_eight(t3),
                sort="updated_asc",
                limit=1,
                cursor=first_page["next_cursor"],
            )
        )["data"]
        assert [item["id"] for item in resumed["leaves"]] == [fresh["id"]]
        assert resumed["filters"]["updated_before"] == t3
        mismatch = _error(
            await call(
                "leaf_list",
                updated_since=t1,
                updated_before=t3,
                sort="updated_asc",
                limit=1,
                cursor=first_page["next_cursor"],
            ),
            "INVALID_ARGUMENT",
        )
        assert mismatch["error"]["details"] == {"field": "cursor"}

        reverse = _error(
            await call("leaf_list", updated_since=t3, updated_before=t1), "INVALID_ARGUMENT"
        )
        assert reverse["error"]["details"] == {"field": "updated_before"}
        for field, invalid_value in (
            ("updated_since", "2026-01-01T00:00:00"),
            ("updated_since", "20260101T000010Z"),
            ("updated_before", "9999-12-31T23:59:59-08:00"),
        ):
            robust = _error(await call("leaf_list", **{field: invalid_value}), "INVALID_ARGUMENT")
            assert robust["error"]["details"] == {"field": field}

        await call("leaf_list", updated_since=t0, updated_before=t3)

    _run(scenario())
    with sqlite3.connect(db_path) as conn:
        after = {
            table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            for table in ("nodes", "claims", "outputs", "sediments", "events")
        }
    assert after == counts


def test_leaf_list_closed_window_through_mcp(tmp_path: Path) -> None:
    workspace, root_id = _init_workspace(tmp_path)

    class SeedClock:
        def __init__(self) -> None:
            self.current = datetime.now(timezone.utc)

        def now(self) -> datetime:
            return self.current

        def advance(self, **delta: float) -> None:
            self.current += timedelta(**delta)

    clock = SeedClock()
    db_path = workspace / ".task-tree" / "tree.db"
    with TaskTree.open(db_path, actor="seed", clock=clock) as tree:
        branch = tree.branch_add(root_id, title="Completion window")
        first = tree.leaf_add(branch["id"], title="Before window")
        second = tree.leaf_add(branch["id"], title="Done at lower bound")
        third = tree.leaf_add(branch["id"], title="Dropped inside window")
        reopened = tree.leaf_add(branch["id"], title="Finished twice")
        open_leaf = tree.leaf_add(branch["id"], title="Never finished")

        def finish(leaf: dict, outcome: str = "done") -> dict:
            claim = tree.leaf_claim(leaf["id"])
            return tree.leaf_finish(
                leaf["id"],
                claim_id=claim["claim_id"],
                fence=claim["fence"],
                outcome=outcome,
            )

        clock.advance(seconds=10)
        finish(first)
        clock.advance(seconds=10)
        finish(second)
        clock.advance(seconds=10)
        finish(reopened)
        tree.leaf_reopen(reopened["id"])
        clock.advance(seconds=10)
        finish(third, "dropped")
        clock.advance(seconds=10)
        finish(reopened)

    with sqlite3.connect(db_path) as conn:
        counts = {
            table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            for table in ("nodes", "claims", "outputs", "sediments", "events")
        }

    async def scenario() -> None:
        server = build_server(workspace=workspace, actor="mcp-closed-reader")

        async def call(name: str, **arguments: Any) -> Any:
            return await server.call_tool(name, arguments)

        baseline = _success(await call("leaf_list"))["data"]
        by_id = {item["id"]: item for item in baseline["leaves"]}
        c10 = by_id[first["id"]]["closed_at"]
        c20 = by_id[second["id"]]["closed_at"]
        c40 = by_id[third["id"]]["closed_at"]
        c50 = by_id[reopened["id"]]["closed_at"]
        assert c10 and c20 and c40 and c50
        assert c10 < c20 < c40 < c50
        assert baseline["filters"]["closed_since"] is None
        assert baseline["filters"]["closed_before"] is None
        assert by_id[open_leaf["id"]]["closed_at"] is None

        def plus_eight(timestamp: str) -> str:
            parsed = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
            return parsed.astimezone(timezone(timedelta(hours=8))).isoformat(
                timespec="milliseconds"
            )

        window = _success(
            await call(
                "leaf_list",
                closed_since=plus_eight(c20),
                closed_before=plus_eight(c50),
            )
        )["data"]
        assert window["filters"]["closed_since"] == c20
        assert window["filters"]["closed_before"] == c50
        assert window["filters"]["updated_since"] is None
        assert window["filters"]["updated_before"] is None
        assert [item["id"] for item in window["leaves"]] == [second["id"], third["id"]]
        assert window["total_matches"] == 2
        assert window["status_counts"] == {
            "open": 0,
            "in_progress": 0,
            "blocked": 0,
            "done": 1,
            "dropped": 1,
        }
        encoded = json.dumps(window)
        assert "claim_id" not in encoded
        assert '"fence"' not in encoded
        assert open_leaf["id"] not in encoded

        # The older finish event of a reopened leaf is now c50, not its former match.
        history = _success(await call("leaf_list", closed_since=c10, closed_before=c50))["data"]
        assert [item["id"] for item in history["leaves"]] == [
            first["id"],
            second["id"],
            third["id"],
        ]
        assert reopened["id"] not in {item["id"] for item in history["leaves"]}
        empty = _success(await call("leaf_list", closed_since=c40, closed_before=c40))["data"]
        assert empty["leaves"] == []
        assert empty["total_matches"] == 0

        first_page = _success(
            await call("leaf_list", closed_since=c20, closed_before="2099-01-01T00:00:00Z", limit=1)
        )["data"]
        assert [item["id"] for item in first_page["leaves"]] == [second["id"]]
        assert first_page["truncated"] is True
        resumed = _success(
            await call(
                "leaf_list",
                closed_since=plus_eight(c20),
                closed_before="2098-12-31T12:00:00-12:00",
                limit=2,
                cursor=first_page["next_cursor"],
            )
        )["data"]
        assert [item["id"] for item in resumed["leaves"]] == [third["id"], reopened["id"]]
        assert resumed["next_cursor"] is None
        assert resumed["filters"]["closed_before"] == "2099-01-01T00:00:00.000Z"
        for changed in (
            {"closed_before": "2099-01-01T00:00:00Z"},
            {"closed_since": c10, "closed_before": "2099-01-01T00:00:00Z"},
            {"closed_since": c20, "closed_before": c50},
        ):
            mismatch = _error(
                await call(
                    "leaf_list",
                    limit=1,
                    cursor=first_page["next_cursor"],
                    **changed,
                ),
                "INVALID_ARGUMENT",
            )
            assert mismatch["error"]["details"] == {"field": "cursor"}

        reverse = _error(
            await call("leaf_list", closed_since=c50, closed_before=c20), "INVALID_ARGUMENT"
        )
        assert reverse["error"]["details"] == {"field": "closed_before"}
        for field, invalid_value in (
            ("closed_since", "2026-01-01T00:00:00"),
            ("closed_since", "20260101T000010Z"),
            ("closed_before", "9999-12-31T23:59:59-08:00"),
        ):
            robust = _error(await call("leaf_list", **{field: invalid_value}), "INVALID_ARGUMENT")
            assert robust["error"]["details"] == {"field": field}
        for field, invalid_value in (("closed_since", True), ("closed_before", 123)):
            robust = _error(await call("leaf_list", **{field: invalid_value}), "INVALID_ARGUMENT")
            assert robust["error"]["details"]["tool"] == "leaf_list"
            assert robust["error"]["details"]["errors"][0]["location"] == field

        await call("leaf_list", closed_since=c10, closed_before=c50)

    _run(scenario())
    with sqlite3.connect(db_path) as conn:
        after = {
            table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            for table in ("nodes", "claims", "outputs", "sediments", "events")
        }
    assert after == counts


def test_leaf_list_lease_expiry_through_mcp(tmp_path: Path) -> None:
    workspace, root_id = _init_workspace(tmp_path)

    class SeedClock:
        def __init__(self) -> None:
            self.current = datetime.now(timezone.utc).replace(microsecond=0) - timedelta(
                seconds=100
            )

        def now(self) -> datetime:
            return self.current

        def advance(self, **delta: float) -> None:
            self.current += timedelta(**delta)

    clock = SeedClock()
    db_path = workspace / ".task-tree" / "tree.db"
    with TaskTree.open(db_path, actor="seed", clock=clock) as tree:
        branch = tree.branch_add(root_id, title="Lease expiry MCP")
        early = tree.leaf_add(branch["id"], title="Charlie early")
        boundary = tree.leaf_add(branch["id"], title="Alpha boundary")
        late = tree.leaf_add(branch["id"], title="Bravo late")
        expired = tree.leaf_add(branch["id"], title="Already expired")
        released = tree.leaf_add(branch["id"], title="Already released")
        unclaimed = tree.leaf_add(branch["id"], title="Never claimed")
        tree.leaf_claim(early["id"], lease_seconds=3600)
        tree.leaf_claim(boundary["id"], lease_seconds=7200)
        tree.leaf_claim(late["id"], lease_seconds=10800)
        tree.leaf_claim(expired["id"], lease_seconds=60)
        released_claim = tree.leaf_claim(released["id"], lease_seconds=14400)
        tree.leaf_release(
            released["id"],
            claim_id=released_claim["claim_id"],
            fence=released_claim["fence"],
        )
        clock.advance(seconds=61)

    with sqlite3.connect(db_path) as conn:
        counts = {
            table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            for table in ("nodes", "claims", "outputs", "sediments", "events")
        }
        claims_before = conn.execute(
            "SELECT id, actor, expires_at, released_at, release_reason, fence "
            "FROM claims ORDER BY id"
        ).fetchall()

    async def scenario() -> None:
        server = build_server(workspace=workspace, actor="mcp-lease-reader")

        async def call(name: str, **arguments: Any) -> Any:
            return await server.call_tool(name, arguments)

        baseline = _success(await call("leaf_list"))["data"]
        assert baseline["filters"]["lease_expires_before"] is None
        by_id = {item["id"]: item for item in baseline["leaves"]}
        assert by_id[expired["id"]]["active_claim"] is None
        assert by_id[released["id"]]["active_claim"] is None
        assert by_id[unclaimed["id"]]["active_claim"] is None
        assert {
            by_id[expired["id"]]["effective_status"],
            by_id[released["id"]]["effective_status"],
            by_id[unclaimed["id"]]["effective_status"],
        } == {"open"}
        early_expires = by_id[early["id"]]["active_claim"]["expires_at"]
        boundary_expires = by_id[boundary["id"]]["active_claim"]["expires_at"]
        late_expires = by_id[late["id"]]["active_claim"]["expires_at"]
        assert early_expires < boundary_expires < late_expires

        def plus_eight(timestamp: str) -> str:
            parsed = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
            return parsed.astimezone(timezone(timedelta(hours=8))).isoformat(
                timespec="milliseconds"
            )

        due = _success(await call("leaf_list", lease_expires_before=plus_eight(boundary_expires)))[
            "data"
        ]
        assert [item["id"] for item in due["leaves"]] == [early["id"]]
        assert due["filters"]["lease_expires_before"] == boundary_expires
        assert due["filters"]["closed_before"] is None
        assert due["total_matches"] == 1
        assert due["status_counts"] == {
            "open": 0,
            "in_progress": 1,
            "blocked": 0,
            "done": 0,
            "dropped": 0,
        }
        encoded = json.dumps(due)
        assert "claim_id" not in encoded
        assert '"fence"' not in encoded
        for hidden in (boundary["id"], late["id"], expired["id"], released["id"], unclaimed["id"]):
            assert hidden not in encoded

        late_after = late_expires[:-4] + "001Z"
        all_cutoff = plus_eight(late_after)
        all_due = _success(await call("leaf_list", lease_expires_before=all_cutoff))["data"]
        assert [item["id"] for item in all_due["leaves"]] == [
            early["id"],
            boundary["id"],
            late["id"],
        ]
        assert all_due["filters"]["lease_expires_before"] == late_after
        assert all_due["total_matches"] == 3
        assert all_due["status_counts"] == {**due["status_counts"], "in_progress": 3}

        # The cutoff AND-combines with existing filters before sorting/counts.
        def bounded(**filters: Any) -> Any:
            return call("leaf_list", lease_expires_before=all_cutoff, **filters)

        assert _success(await bounded(status="open"))["data"]["leaves"] == []
        assert _success(await bounded(status="in_progress"))["data"]["total_matches"] == 3
        assert _success(await bounded(claimed_by="seed"))["data"]["total_matches"] == 3
        assert _success(await bounded(claimed_by="someone-else"))["data"]["leaves"] == []
        assert _success(await bounded(unclaimed=True))["data"]["leaves"] == []
        assert _success(await bounded(claimable=True))["data"]["leaves"] == []
        assert [
            item["id"]
            for item in _success(await bounded(title_contains="BOUNDARY"))["data"]["leaves"]
        ] == [boundary["id"]]
        assert (
            _success(await bounded(branch_id=branch["id"], sort="title"))["data"]["total_matches"]
            == 3
        )

        first_page = _success(await bounded(sort="title", limit=1))["data"]
        assert [item["id"] for item in first_page["leaves"]] == [boundary["id"]]
        assert first_page["truncated"] is True
        assert first_page["total_matches"] == 3
        assert first_page["status_counts"] == all_due["status_counts"]
        resumed = _success(
            await call(
                "leaf_list",
                lease_expires_before=late_after,
                sort="title",
                limit=2,
                cursor=first_page["next_cursor"],
            )
        )["data"]
        assert [item["id"] for item in resumed["leaves"]] == [late["id"], early["id"]]
        assert resumed["next_cursor"] is None
        assert resumed["total_matches"] == 3
        assert resumed["filters"]["lease_expires_before"] == late_after
        for changed in (
            {"lease_expires_before": boundary_expires},
            {"lease_expires_before": None},
        ):
            mismatch = _error(
                await call(
                    "leaf_list",
                    sort="title",
                    limit=1,
                    cursor=first_page["next_cursor"],
                    **changed,
                ),
                "INVALID_ARGUMENT",
            )
            assert mismatch["error"]["details"] == {"field": "cursor"}
        for invalid in (
            "2026-01-01T00:00:00",
            "2026-01-01",
            "20260101T000000Z",
            "9999-12-31T23:59:59-08:00",
            "",
            "2026-01-01T00:00:00Z\nextra",
        ):
            robust = _error(
                await call("leaf_list", lease_expires_before=invalid), "INVALID_ARGUMENT"
            )
            assert robust["error"]["details"] == {"field": "lease_expires_before"}
        # Reads do not release expired records or renew the active leases.
        await call("leaf_list", lease_expires_before=all_cutoff)

    _run(scenario())
    with sqlite3.connect(db_path) as conn:
        assert {
            table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            for table in ("nodes", "claims", "outputs", "sediments", "events")
        } == counts
        assert (
            conn.execute(
                "SELECT id, actor, expires_at, released_at, release_reason, fence "
                "FROM claims ORDER BY id"
            ).fetchall()
            == claims_before
        )


def test_leaf_list_include_ancestor_path_through_mcp(tmp_path: Path) -> None:
    workspace, root_id = _init_workspace(tmp_path)
    db_path = workspace / ".task-tree" / "tree.db"
    with TaskTree.open(db_path, actor="seed") as tree:
        root_title = tree.node_get(root_id)["node"]["title"]
        top = tree.branch_add(root_id, title="Top / 顶层")
        nested = tree.branch_add(top["id"], title="Nested  🚀")
        deep = tree.leaf_add(
            nested["id"], title="Deep leaf", brief="deep brief", done_criteria="deep done"
        )
        shallow = tree.leaf_add(top["id"], title="Shallow leaf")
        retired = tree.branch_add(top["id"], title="Retired branch")
        archived_leaf = tree.leaf_add(retired["id"], title="Archived leaf")
        tree.branch_archive(retired["id"])
        claim = tree.leaf_claim(deep["id"])
    with sqlite3.connect(db_path) as conn:
        counts = {
            table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            for table in ("nodes", "claims", "outputs", "sediments", "events")
        }
        nodes_before = conn.execute(
            "SELECT id, parent_id, title, brief, done_criteria, updated_at FROM nodes ORDER BY id"
        ).fetchall()
        claims_before = conn.execute(
            "SELECT id, actor, expires_at, released_at, release_reason, fence FROM claims ORDER BY id"
        ).fetchall()
    root_path = [{"id": root_id, "title": root_title}]
    top_path = root_path + [{"id": top["id"], "title": top["title"]}]
    deep_path = top_path + [{"id": nested["id"], "title": nested["title"]}]
    retired_path = top_path + [{"id": retired["id"], "title": retired["title"]}]

    server = build_server(workspace=workspace, actor="mcp-path-reader")
    tools = _run(server.list_tools())
    leaf_list_tool = next(tool for tool in tools if tool.name == "leaf_list")
    path_schema = leaf_list_tool.input_schema["properties"]["include_ancestor_path"]
    assert path_schema["type"] == "boolean"
    assert path_schema["default"] is False
    assert "ancestor_path" in path_schema["description"]
    assert "Not a filter or cursor option" in path_schema["description"]
    assert "include_ancestor_path=true" in leaf_list_tool.description
    assert "unbound projection" in leaf_list_tool.description

    async def scenario() -> None:
        async def call(name: str, **arguments: Any) -> Any:
            return await server.call_tool(name, arguments)

        compact = _success(await call("leaf_list", sort="title"))["data"]
        explicit_off = _success(await call("leaf_list", sort="title", include_ancestor_path=False))[
            "data"
        ]
        projected = _success(await call("leaf_list", sort="title", include_ancestor_path=True))[
            "data"
        ]
        expected_ids = [deep["id"], shallow["id"]]
        assert [item["id"] for item in compact["leaves"]] == expected_ids
        assert explicit_off == compact
        assert all("ancestor_path" not in item for item in compact["leaves"])
        for key in (
            "project",
            "schema_version",
            "total_matches",
            "status_counts",
            "limit",
            "filters",
            "sort",
            "truncated",
            "next_cursor",
        ):
            assert projected[key] == compact[key]
        assert [item["id"] for item in projected["leaves"]] == expected_ids
        assert {item["id"]: item["ancestor_path"] for item in projected["leaves"]} == {
            deep["id"]: deep_path,
            shallow["id"]: top_path,
        }
        assert all(
            "brief" not in item and "done_criteria" not in item for item in projected["leaves"]
        )
        serialized = json.dumps(projected, ensure_ascii=False)
        assert claim["claim_id"] not in serialized
        assert '"fence"' not in serialized

        first_compact = _success(await call("leaf_list", sort="title", limit=1))["data"]
        assert _success(await call("leaf_list", sort="title", limit=1))["data"] == first_compact
        first_projected = _success(
            await call(
                "leaf_list",
                sort="title",
                limit=1,
                include_details=True,
                include_ancestor_path=True,
            )
        )["data"]
        assert [item["id"] for item in first_projected["leaves"]] == [deep["id"]]
        assert first_projected["next_cursor"] == first_compact["next_cursor"]
        first = first_projected["leaves"][0]
        assert first["brief"] == "deep brief"
        assert first["done_criteria"] == "deep done"
        assert first["ancestor_path"] == deep_path
        continuation = first_compact["next_cursor"]
        assert continuation is not None

        second_compact = _success(
            await call("leaf_list", sort="title", limit=1, cursor=continuation)
        )["data"]
        second_projected = _success(
            await call(
                "leaf_list",
                sort="title",
                limit=1,
                cursor=continuation,
                include_ancestor_path=True,
            )
        )["data"]
        assert [item["id"] for item in second_compact["leaves"]] == [shallow["id"]]
        assert "ancestor_path" not in second_compact["leaves"][0]
        assert "brief" not in second_compact["leaves"][0]
        assert [item["id"] for item in second_projected["leaves"]] == [shallow["id"]]
        assert second_projected["leaves"][0]["ancestor_path"] == top_path
        assert "brief" not in second_projected["leaves"][0]
        assert second_projected["total_matches"] == second_compact["total_matches"] == 2
        assert second_projected["status_counts"] == second_compact["status_counts"]
        assert second_projected["next_cursor"] is None
        assert second_projected["truncated"] is False

        archived = _success(
            await call(
                "leaf_list",
                status="open",
                sort="title",
                include_archived=True,
                include_ancestor_path=True,
            )
        )["data"]
        archived_by_id = {item["id"]: item for item in archived["leaves"]}
        assert set(archived_by_id) == {shallow["id"], archived_leaf["id"]}
        assert archived_by_id[shallow["id"]]["ancestor_path"] == top_path
        assert archived_by_id[archived_leaf["id"]]["archived"] is True
        assert archived_by_id[archived_leaf["id"]]["ancestor_path"] == retired_path

    _run(scenario(), timeout=30.0)
    with sqlite3.connect(db_path) as conn:
        assert {
            table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] for table in counts
        } == counts
        assert (
            conn.execute(
                "SELECT id, parent_id, title, brief, done_criteria, updated_at FROM nodes ORDER BY id"
            ).fetchall()
            == nodes_before
        )
        assert (
            conn.execute(
                "SELECT id, actor, expires_at, released_at, release_reason, fence FROM claims ORDER BY id"
            ).fetchall()
            == claims_before
        )


def test_leaf_list_created_at_survives_lifecycle_and_stays_read_only_through_mcp(
    tmp_path: Path,
) -> None:
    workspace, root_id = _init_workspace(tmp_path)
    db_path = workspace / ".task-tree" / "tree.db"
    owner = TaskTree.open(db_path, actor="owner")
    try:
        branch = owner.branch_add(root_id, title="Created time MCP")
        first = owner.leaf_add(branch["id"], title="First created leaf")
        second = owner.leaf_add(branch["id"], title="Second created leaf")
        owner.leaf_edit(first["id"], revision=first["revision"], title="Edited MCP leaf")
        claim = owner.leaf_claim(first["id"])
        owner.leaf_finish(
            first["id"],
            claim_id=claim["claim_id"],
            fence=claim["fence"],
            outcome="done",
        )
    finally:
        owner.close()
    server = build_server(workspace=workspace, actor="owner")
    with sqlite3.connect(db_path) as conn:
        stored = dict(conn.execute("SELECT id, created_at FROM nodes").fetchall())
        counts_before = {
            table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            for table in ("nodes", "claims", "outputs", "sediments", "events")
        }

    async def scenario() -> None:
        default = _success(await server.call_tool("leaf_list", {}))["data"]
        assert default["sort"] == "created"
        assert [item["id"] for item in default["leaves"]] == [first["id"], second["id"]]
        for item in default["leaves"]:
            assert item["created_at"] == stored[item["id"]]
        detailed = _success(await server.call_tool("leaf_list", {"include_details": True}))["data"]
        assert [item["created_at"] for item in detailed["leaves"]] == [
            item["created_at"] for item in default["leaves"]
        ]
        done = _success(await server.call_tool("leaf_list", {"status": "done"}))["data"]
        assert [item["id"] for item in done["leaves"]] == [first["id"]]
        assert done["leaves"][0]["created_at"] == stored[first["id"]]

    _run(scenario(), timeout=30.0)
    with sqlite3.connect(db_path) as conn:
        assert {
            table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            for table in counts_before
        } == counts_before


def test_leaf_list_lease_expiry_sort_through_mcp(tmp_path: Path) -> None:
    workspace, root_id = _init_workspace(tmp_path)

    class SeedClock:
        def __init__(self) -> None:
            self.current = datetime.now(timezone.utc).replace(microsecond=0) - timedelta(
                seconds=100
            )

        def now(self) -> datetime:
            return self.current

    clock = SeedClock()
    db_path = workspace / ".task-tree" / "tree.db"
    with TaskTree.open(db_path, actor="seed", clock=clock) as tree:
        branch = tree.branch_add(root_id, title="Lease priority MCP")
        free_first = tree.leaf_add(branch["id"], title="First free")
        late = tree.leaf_add(branch["id"], title="Late active")
        released = tree.leaf_add(branch["id"], title="Released tail")
        expired = tree.leaf_add(branch["id"], title="Expired tail")
        fast = tree.leaf_add(branch["id"], title="Fast active")
        free_last = tree.leaf_add(branch["id"], title="Last free")
        tree.leaf_claim(late["id"], lease_seconds=1800)
        released_claim = tree.leaf_claim(released["id"], lease_seconds=900)
        tree.leaf_release(
            released["id"],
            claim_id=released_claim["claim_id"],
            fence=released_claim["fence"],
        )
        tree.leaf_claim(expired["id"], lease_seconds=60)
        tree.leaf_claim(fast["id"], lease_seconds=600)

    created_order = [
        free_first["id"],
        late["id"],
        released["id"],
        expired["id"],
        fast["id"],
        free_last["id"],
    ]
    priority_order = [
        fast["id"],
        late["id"],
        free_first["id"],
        released["id"],
        expired["id"],
        free_last["id"],
    ]
    with sqlite3.connect(db_path) as conn:
        counts = {
            table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            for table in ("nodes", "claims", "outputs", "sediments", "events")
        }
        claims_before = conn.execute(
            "SELECT id, actor, expires_at, released_at, release_reason, fence "
            "FROM claims ORDER BY id"
        ).fetchall()

    async def scenario() -> None:
        server = build_server(workspace=workspace, actor="mcp-lease-priority-reader")

        async def call(name: str, **arguments: Any) -> Any:
            return await server.call_tool(name, arguments)

        baseline = _success(await call("leaf_list"))["data"]
        assert baseline["sort"] == "created"
        assert [item["id"] for item in baseline["leaves"]] == created_order
        by_id = {item["id"]: item for item in baseline["leaves"]}
        assert (
            by_id[fast["id"]]["active_claim"]["expires_at"]
            < by_id[late["id"]]["active_claim"]["expires_at"]
        )
        assert by_id[expired["id"]]["active_claim"] is None
        assert by_id[released["id"]]["active_claim"] is None

        priority = _success(await call("leaf_list", sort="lease_expires_asc"))["data"]
        assert priority["sort"] == "lease_expires_asc"
        assert [item["id"] for item in priority["leaves"]] == priority_order
        assert priority["total_matches"] == 6
        assert priority["status_counts"] == {
            "open": 4,
            "in_progress": 2,
            "blocked": 0,
            "done": 0,
            "dropped": 0,
        }
        encoded = json.dumps(priority)
        assert "claim_id" not in encoded
        assert '"fence"' not in encoded

        active_only = _success(
            await call("leaf_list", sort="lease_expires_asc", status="in_progress")
        )["data"]
        assert [item["id"] for item in active_only["leaves"]] == [fast["id"], late["id"]]
        unclaimed = _success(await call("leaf_list", sort="lease_expires_asc", unclaimed=True))[
            "data"
        ]
        assert [item["id"] for item in unclaimed["leaves"]] == [
            free_first["id"],
            released["id"],
            expired["id"],
            free_last["id"],
        ]

        first_page = _success(await call("leaf_list", sort="lease_expires_asc", limit=1))["data"]
        assert [item["id"] for item in first_page["leaves"]] == [fast["id"]]
        assert first_page["truncated"] is True
        assert first_page["next_cursor"]
        resumed = _success(
            await call(
                "leaf_list",
                sort="lease_expires_asc",
                limit=4,
                cursor=first_page["next_cursor"],
            )
        )["data"]
        assert [item["id"] for item in resumed["leaves"]] == [
            late["id"],
            free_first["id"],
            released["id"],
            expired["id"],
        ]
        assert resumed["total_matches"] == 6
        assert resumed["status_counts"] == priority["status_counts"]
        assert resumed["truncated"] is True
        assert resumed["next_cursor"]
        for different_sort in ("created", "title", "closed_asc"):
            mismatch = _error(
                await call(
                    "leaf_list",
                    sort=different_sort,
                    limit=4,
                    cursor=first_page["next_cursor"],
                ),
                "INVALID_ARGUMENT",
            )
            assert mismatch["error"]["details"] == {"field": "cursor"}
        omitted = _error(
            await call("leaf_list", limit=4, cursor=first_page["next_cursor"]),
            "INVALID_ARGUMENT",
        )
        assert omitted["error"]["details"] == {"field": "cursor"}

    _run(scenario())
    with sqlite3.connect(db_path) as conn:
        assert {
            table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            for table in ("nodes", "claims", "outputs", "sediments", "events")
        } == counts
        assert (
            conn.execute(
                "SELECT id, actor, expires_at, released_at, release_reason, fence "
                "FROM claims ORDER BY id"
            ).fetchall()
            == claims_before
        )


def test_leaf_list_created_desc_sorts_filters_pages_and_stays_read_only_through_mcp(
    tmp_path: Path,
) -> None:
    class SeedClock:
        def __init__(self) -> None:
            self.current = datetime.now(timezone.utc).replace(microsecond=0) - timedelta(
                seconds=100
            )

        def advance(self, seconds: int) -> None:
            self.current += timedelta(seconds=seconds)

        def now(self) -> datetime:
            return self.current

    clock = SeedClock()
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    initialized = TaskTree.initialize(
        workspace, actor="owner", project_name="Created descending leaves MCP", clock=clock
    )
    root_id = initialized["project"]["root_node_id"]
    db_path = workspace / ".task-tree" / "tree.db"
    with TaskTree.open(db_path, actor="seed", clock=clock) as tree:
        branch = tree.branch_add(root_id, title="Creation review MCP")
        oldest = tree.leaf_add(branch["id"], title="Zeta oldest")
        old_tie = tree.leaf_add(branch["id"], title="Alpha same old time")
        clock.advance(seconds=10)
        middle = tree.leaf_add(branch["id"], title="Middle created")
        clock.advance(seconds=10)
        newest = tree.leaf_add(branch["id"], title="Newest created")
        new_tie = tree.leaf_add(branch["id"], title="Beta same new time")
        tree.leaf_edit(oldest["id"], revision=oldest["revision"], title="Edited oldest zeta")
    expected = [newest["id"], new_tie["id"], middle["id"], oldest["id"], old_tie["id"]]
    with sqlite3.connect(db_path) as conn:
        counts = {
            table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            for table in ("nodes", "claims", "outputs", "sediments", "events")
        }
        nodes_before = conn.execute(
            "SELECT id, parent_id, title, brief, updated_at FROM nodes ORDER BY id"
        ).fetchall()

    server = build_server(workspace=workspace, actor="mcp-creation-reader")
    tools = _run(server.list_tools())
    leaf_list_tool = next(tool for tool in tools if tool.name == "leaf_list")
    sort_schema = leaf_list_tool.input_schema["properties"]["sort"]
    assert "created_desc" in sort_schema["enum"]
    assert "newest created leaves first" in sort_schema["description"]
    assert "created_desc" in leaf_list_tool.description
    assert "sort='created_desc' orders filtered" in leaf_list_tool.description

    async def scenario() -> None:
        async def call(name: str, **arguments: Any) -> Any:
            return await server.call_tool(name, arguments)

        default = _success(await call("leaf_list"))["data"]
        assert default["sort"] == "created"
        assert [item["id"] for item in default["leaves"]] == [
            oldest["id"],
            old_tie["id"],
            middle["id"],
            newest["id"],
            new_tie["id"],
        ]
        newest_first = _success(await call("leaf_list", sort="created_desc"))["data"]
        assert newest_first["sort"] == "created_desc"
        assert [item["id"] for item in newest_first["leaves"]] == expected
        by_id = {item["id"]: item for item in newest_first["leaves"]}
        assert by_id[newest["id"]]["created_at"] == by_id[new_tie["id"]]["created_at"]
        assert by_id[newest["id"]]["created_at"] > by_id[middle["id"]]["created_at"]
        assert by_id[oldest["id"]]["updated_at"] > by_id[oldest["id"]]["created_at"]
        assert newest_first["total_matches"] == 5
        assert newest_first["status_counts"] == default["status_counts"]

        filtered = _success(
            await call(
                "leaf_list",
                sort="created_desc",
                branch_id=branch["id"],
                title_contains="oldest",
            )
        )["data"]
        assert [item["id"] for item in filtered["leaves"]] == [oldest["id"]]
        assert filtered["total_matches"] == 1
        first_page = _success(await call("leaf_list", sort="created_desc", limit=2))["data"]
        assert [item["id"] for item in first_page["leaves"]] == expected[:2]
        cursor = first_page["next_cursor"]
        assert cursor
        resumed = _success(await call("leaf_list", sort="created_desc", limit=3, cursor=cursor))[
            "data"
        ]
        assert [item["id"] for item in resumed["leaves"]] == expected[2:]
        assert resumed["sort"] == "created_desc"
        assert resumed["total_matches"] == 5
        assert resumed["next_cursor"] is None
        for other_sort in ("created", "updated", "title", "lease_expires_asc"):
            mismatch = _error(
                await call("leaf_list", sort=other_sort, limit=2, cursor=cursor),
                "INVALID_ARGUMENT",
            )
            assert mismatch["error"]["details"] == {"field": "cursor"}
        filtered_mismatch = _error(
            await call(
                "leaf_list",
                sort="created_desc",
                title_contains="oldest",
                limit=2,
                cursor=cursor,
            ),
            "INVALID_ARGUMENT",
        )
        assert filtered_mismatch["error"]["details"] == {"field": "cursor"}

    _run(scenario(), timeout=30.0)
    with sqlite3.connect(db_path) as conn:
        assert {
            table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] for table in counts
        } == counts
        assert (
            conn.execute(
                "SELECT id, parent_id, title, brief, updated_at FROM nodes ORDER BY id"
            ).fetchall()
            == nodes_before
        )


def test_leaf_list_lease_expiry_sort_places_finished_claims_in_tail_through_mcp(
    tmp_path: Path,
) -> None:
    workspace, root_id = _init_workspace(tmp_path)

    class SeedClock:
        def __init__(self) -> None:
            self.current = datetime.now(timezone.utc).replace(microsecond=0) - timedelta(
                seconds=100
            )

        def now(self) -> datetime:
            return self.current

    clock = SeedClock()
    db_path = workspace / ".task-tree" / "tree.db"
    with TaskTree.open(db_path, actor="seed", clock=clock) as tree:
        branch = tree.branch_add(root_id, title="Finished lease priority MCP")
        done_leaf = tree.leaf_add(branch["id"], title="Done tail")
        dropped_leaf = tree.leaf_add(branch["id"], title="Dropped tail")
        free_leaf = tree.leaf_add(branch["id"], title="Free tail")
        active_leaf = tree.leaf_add(branch["id"], title="Active first")
        done_claim = tree.leaf_claim(done_leaf["id"], lease_seconds=300)
        tree.leaf_finish(
            done_leaf["id"],
            claim_id=done_claim["claim_id"],
            fence=done_claim["fence"],
            outcome="done",
        )
        dropped_claim = tree.leaf_claim(dropped_leaf["id"], lease_seconds=240)
        tree.leaf_finish(
            dropped_leaf["id"],
            claim_id=dropped_claim["claim_id"],
            fence=dropped_claim["fence"],
            outcome="dropped",
        )
        tree.leaf_claim(active_leaf["id"], lease_seconds=600)
    with sqlite3.connect(db_path) as conn:
        counts = {
            table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            for table in ("nodes", "claims", "outputs", "sediments", "events")
        }
        claims_before = conn.execute(
            "SELECT id, actor, expires_at, released_at, release_reason, fence "
            "FROM claims ORDER BY id"
        ).fetchall()

    async def scenario() -> None:
        server = build_server(workspace=workspace, actor="mcp-finished-lease-reader")
        priority = _success(await server.call_tool("leaf_list", {"sort": "lease_expires_asc"}))[
            "data"
        ]
        assert priority["sort"] == "lease_expires_asc"
        assert [item["id"] for item in priority["leaves"]] == [
            active_leaf["id"],
            done_leaf["id"],
            dropped_leaf["id"],
            free_leaf["id"],
        ]
        assert priority["total_matches"] == 4
        assert priority["status_counts"] == {
            "open": 1,
            "in_progress": 1,
            "blocked": 0,
            "done": 1,
            "dropped": 1,
        }
        by_id = {item["id"]: item for item in priority["leaves"]}
        assert by_id[done_leaf["id"]]["effective_status"] == "done"
        assert by_id[dropped_leaf["id"]]["effective_status"] == "dropped"
        assert by_id[done_leaf["id"]]["active_claim"] is None
        assert by_id[dropped_leaf["id"]]["active_claim"] is None
        assert by_id[free_leaf["id"]]["active_claim"] is None
        assert by_id[active_leaf["id"]]["active_claim"] is not None
        encoded = json.dumps(priority)
        assert "claim_id" not in encoded
        assert '"fence"' not in encoded

    _run(scenario())
    with sqlite3.connect(db_path) as conn:
        assert {
            table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            for table in ("nodes", "claims", "outputs", "sediments", "events")
        } == counts
        assert (
            conn.execute(
                "SELECT id, actor, expires_at, released_at, release_reason, fence "
                "FROM claims ORDER BY id"
            ).fetchall()
            == claims_before
        )


def test_closed_at_terminal_readback_through_real_stdio(tmp_path: Path) -> None:
    workspace, root_id = _init_workspace(tmp_path)

    async def scenario() -> None:
        parameters = StdioServerParameters(
            command=sys.executable,
            args=[
                "-m",
                "task_tree",
                "mcp",
                "--workspace",
                str(workspace),
                "--actor",
                "mcp-closed-at",
            ],
            cwd=str(workspace),
            env=_stdio_environment(),
        )
        async with (
            stdio_client(parameters) as (read_stream, write_stream),
            ClientSession(read_stream, write_stream, read_timeout_seconds=15.0) as session,
        ):
            await session.initialize()
            listed = await session.list_tools()
            tools = {tool.name: tool for tool in listed.tools}
            assert list(tools) == EXPECTED_TOOL_NAMES
            assert "closed_at" in tools["leaf_list"].description
            assert "title_contains" in tools["leaf_list"].description
            assert "closed_since/closed_before" in tools["leaf_list"].description
            leaf_properties = tools["leaf_list"].input_schema["properties"]
            assert leaf_properties["closed_since"]["default"] is None
            assert leaf_properties["closed_before"]["default"] is None
            assert "closed_at" in tools["node_get"].description

            async def call(name: str, **arguments: Any) -> Any:
                return await session.call_tool(name, arguments)

            branch = _success(await call("branch_add", parent_id=root_id, title="MCP delivery"))[
                "data"
            ]
            leaf = _success(
                await call("leaf_add", parent_id=branch["id"], title="Finished over stdio")
            )["data"]
            before = _success(await call("node_get", node_id=leaf["id"]))["data"]
            assert before["closed_at"] is None
            claim = _success(await call("leaf_claim", leaf_id=leaf["id"]))["data"]
            finished = _success(
                await call(
                    "leaf_finish",
                    leaf_id=leaf["id"],
                    claim_id=claim["claim_id"],
                    fence=claim["fence"],
                    outcome="done",
                    closing_note="MCP-PRIVATE-NOTE",
                )
            )["data"]
            finished_at = finished["closed_at"]

            detail = _success(await call("node_get", node_id=leaf["id"]))["data"]
            assert detail["effective_status"] == "done"
            assert detail["closed_at"] == finished_at
            assert "closed_at" not in detail["node"]
            listed_done = _success(await call("leaf_list", status="done"))["data"]
            assert [(item["id"], item["closed_at"]) for item in listed_done["leaves"]] == [
                (leaf["id"], finished_at)
            ]
            listed_closed = _success(await call("leaf_list", sort="closed"))["data"]
            assert listed_closed["sort"] == "closed"
            assert [(item["id"], item["closed_at"]) for item in listed_closed["leaves"]] == [
                (leaf["id"], finished_at)
            ]
            windowed = _success(
                await call(
                    "leaf_list",
                    closed_since=finished_at,
                    closed_before="9999-12-31T23:59:59Z",
                )
            )["data"]
            assert [item["id"] for item in windowed["leaves"]] == [leaf["id"]]
            assert windowed["filters"]["closed_since"] == finished_at
            assert windowed["filters"]["closed_before"] == "9999-12-31T23:59:59.000Z"
            filtered = _success(await call("leaf_list", title_contains="FINISHED over"))["data"]
            assert [item["id"] for item in filtered["leaves"]] == [leaf["id"]]
            serialized = json.dumps([detail, listed_done])
            assert claim["claim_id"] not in serialized
            assert '"fence"' not in serialized
            assert '"closing_note"' not in serialized
            assert "MCP-PRIVATE-NOTE" not in serialized

            _success(await call("leaf_reopen", leaf_id=leaf["id"]))
            reopened = _success(await call("node_get", node_id=leaf["id"]))["data"]
            assert reopened["effective_status"] == "open"
            assert reopened["closed_at"] is None
            reopened_queue = _success(await call("leaf_list", status="open"))["data"]
            assert (
                next(item for item in reopened_queue["leaves"] if item["id"] == leaf["id"])[
                    "closed_at"
                ]
                is None
            )
            reopened_closed = _success(await call("leaf_list", sort="closed"))["data"]
            assert reopened_closed["sort"] == "closed"
            assert [(item["id"], item["closed_at"]) for item in reopened_closed["leaves"]] == [
                (leaf["id"], None)
            ]
            reopened_window = _success(
                await call("leaf_list", closed_before="9999-12-31T23:59:59Z")
            )["data"]
            assert reopened_window["leaves"] == []
            assert reopened_window["total_matches"] == 0

    _run(scenario())


def test_leaf_list_include_details_through_real_stdio(tmp_path: Path) -> None:
    workspace, root_id = _init_workspace(tmp_path)
    submitted_brief = "\n  第一行  \n\n  第二行\t结束\n尾行 😀\u2028仍是说明\n"
    submitted_criteria = "\n  条件 A  \n  条件 B\n"

    async def scenario() -> None:
        parameters = StdioServerParameters(
            command=sys.executable,
            args=[
                "-m",
                "task_tree",
                "mcp",
                "--workspace",
                str(workspace),
                "--actor",
                "mcp-details-stdio",
            ],
            cwd=str(workspace),
            env=_stdio_environment(),
        )
        async with (
            stdio_client(parameters) as (read_stream, write_stream),
            ClientSession(read_stream, write_stream, read_timeout_seconds=15.0) as session,
        ):
            await session.initialize()
            listed = await session.list_tools()
            leaf_list_tool = next(tool for tool in listed.tools if tool.name == "leaf_list")
            assert leaf_list_tool.input_schema["properties"]["include_details"]["default"] is False
            assert "status_counts" in leaf_list_tool.description

            async def call(name: str, **arguments: Any) -> Any:
                return await session.call_tool(name, arguments)

            branch = _success(await call("branch_add", parent_id=root_id, title="MCP details"))[
                "data"
            ]
            sparse = _success(
                await call("leaf_add", parent_id=branch["id"], title="alpha sparse over stdio")
            )["data"]
            rich = _success(
                await call(
                    "leaf_add",
                    parent_id=branch["id"],
                    title="beta detailed over stdio",
                    brief=submitted_brief,
                    done_criteria=submitted_criteria,
                )
            )["data"]
            stored = _success(await call("node_get", node_id=rich["id"]))["data"]["node"]
            assert stored["brief"] == submitted_brief.strip()
            assert stored["done_criteria"] == submitted_criteria.strip()

            compact = _success(await call("leaf_list", sort="title", limit=1))["data"]
            explicit_false = _success(
                await call("leaf_list", sort="title", limit=1, include_details=False)
            )["data"]
            detailed = _success(
                await call("leaf_list", sort="title", limit=1, include_details=True)
            )["data"]
            assert explicit_false == compact
            assert [item["id"] for item in compact["leaves"]] == [sparse["id"]]
            assert [item["id"] for item in detailed["leaves"]] == [sparse["id"]]
            assert "brief" not in compact["leaves"][0]
            assert "done_criteria" not in compact["leaves"][0]
            assert detailed["leaves"][0]["brief"] == ""
            assert detailed["leaves"][0]["done_criteria"] is None
            assert detailed["next_cursor"] == compact["next_cursor"]
            all_open = {
                "open": 2,
                "in_progress": 0,
                "blocked": 0,
                "done": 0,
                "dropped": 0,
            }
            assert compact["status_counts"] == explicit_false["status_counts"] == all_open
            assert detailed["status_counts"] == all_open
            continuation = compact["next_cursor"]
            assert continuation is not None

            second_compact = _success(
                await call("leaf_list", sort="title", limit=1, cursor=continuation)
            )["data"]
            second_detailed = _success(
                await call(
                    "leaf_list",
                    sort="title",
                    limit=1,
                    cursor=continuation,
                    include_details=True,
                )
            )["data"]
            assert [item["id"] for item in second_compact["leaves"]] == [rich["id"]]
            assert [item["id"] for item in second_detailed["leaves"]] == [rich["id"]]
            assert "brief" not in second_compact["leaves"][0]
            assert "done_criteria" not in second_compact["leaves"][0]
            assert second_detailed["leaves"][0]["brief"] == stored["brief"]
            assert second_detailed["leaves"][0]["done_criteria"] == stored["done_criteria"]
            assert second_detailed["total_matches"] == second_compact["total_matches"] == 2
            assert second_compact["status_counts"] == second_detailed["status_counts"] == all_open
            assert second_detailed["next_cursor"] is None

    _run(scenario(), timeout=60.0)


def test_leaf_list_claimed_filter_and_cursor_through_mcp(tmp_path: Path) -> None:
    workspace, root_id = _init_workspace(tmp_path)
    db_path = workspace / ".task-tree" / "tree.db"
    owner = TaskTree.open(db_path, actor="owner")
    try:
        branch = owner.branch_add(root_id, title="MCP current claims")
        first = owner.leaf_add(branch["id"], title="First MCP claim")
        second = owner.leaf_add(branch["id"], title="Second MCP claim")
        released = owner.leaf_add(branch["id"], title="Released MCP claim")
        idle = owner.leaf_add(branch["id"], title="Idle MCP leaf")
        owner.leaf_claim(first["id"], lease_seconds=600)
        owner.leaf_claim(second["id"], lease_seconds=900)
        released_claim = owner.leaf_claim(released["id"], lease_seconds=600)
        owner.leaf_release(
            released["id"],
            claim_id=released_claim["claim_id"],
            fence=released_claim["fence"],
        )
    finally:
        owner.close()
    server = build_server(workspace=workspace, actor="owner")

    with sqlite3.connect(db_path) as conn:
        counts_before = {
            table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            for table in ("nodes", "claims", "outputs", "sediments", "events")
        }

    async def scenario() -> None:
        selected = _success(await server.call_tool("leaf_list", {"claimed": True}))["data"]
        assert [item["id"] for item in selected["leaves"]] == [first["id"], second["id"]]
        assert selected["filters"]["claimed"] is True
        assert selected["filters"]["unclaimed"] is False
        assert selected["total_matches"] == 2
        assert selected["status_counts"] == {
            "open": 0,
            "in_progress": 2,
            "blocked": 0,
            "done": 0,
            "dropped": 0,
        }
        assert all(item["active_claim"] is not None for item in selected["leaves"])
        serialized = json.dumps(selected)
        assert "claim_id" not in serialized
        assert '"fence"' not in serialized
        baseline = _success(await server.call_tool("leaf_list", {}))["data"]
        explicit_false = _success(await server.call_tool("leaf_list", {"claimed": False}))["data"]
        assert baseline == explicit_false
        assert baseline["filters"]["claimed"] is False
        assert [item["id"] for item in baseline["leaves"]] == [
            first["id"],
            second["id"],
            released["id"],
            idle["id"],
        ]
        by_actor = _success(
            await server.call_tool("leaf_list", {"claimed": True, "claimed_by": "owner"})
        )["data"]
        assert [item["id"] for item in by_actor["leaves"]] == [first["id"], second["id"]]
        conflict = _error(
            await server.call_tool("leaf_list", {"claimed": True, "unclaimed": True}),
            "INVALID_ARGUMENT",
        )
        assert conflict["error"]["details"] == {"field": "claimed"}
        first_page = _success(await server.call_tool("leaf_list", {"claimed": True, "limit": 1}))[
            "data"
        ]
        assert [item["id"] for item in first_page["leaves"]] == [first["id"]]
        assert first_page["total_matches"] == 2
        assert first_page["truncated"] is True
        cursor = first_page["next_cursor"]
        assert cursor is not None
        second_page = _success(
            await server.call_tool("leaf_list", {"claimed": True, "limit": 1, "cursor": cursor})
        )["data"]
        assert [item["id"] for item in second_page["leaves"]] == [second["id"]]
        assert second_page["total_matches"] == 2
        assert second_page["next_cursor"] is None
        mismatch = _error(
            await server.call_tool("leaf_list", {"limit": 1, "cursor": cursor}),
            "INVALID_ARGUMENT",
        )
        assert mismatch["error"]["details"] == {"field": "cursor"}

    _run(scenario(), timeout=30.0)
    with sqlite3.connect(db_path) as conn:
        assert {
            table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            for table in counts_before
        } == counts_before


def test_leaf_list_parent_title_sort_filters_pages_and_stays_read_only_through_mcp(
    tmp_path: Path,
) -> None:
    workspace, root_id = _init_workspace(tmp_path)
    db_path = workspace / ".task-tree" / "tree.db"
    owner = TaskTree.open(db_path, actor="owner")
    try:
        zeta = owner.branch_add(root_id, title="Zeta parent")
        zeta_first = owner.leaf_add(zeta["id"], title="zeta first", brief="stored zeta brief")
        wide = owner.branch_add(root_id, title="ＡＬＰＨＡ")
        wide_leaf = owner.leaf_add(wide["id"], title="wide alpha leaf")
        alpha = owner.branch_add(root_id, title="alpha")
        alpha_leaf = owner.leaf_add(alpha["id"], title="plain alpha leaf")
        punctuation = owner.branch_add(root_id, title="! Group")
        punctuated = owner.leaf_add(punctuation["id"], title="punctuation leaf")
        zeta_second = owner.leaf_add(zeta["id"], title="zeta second")
        chinese = owner.branch_add(root_id, title="任务组")
        chinese_leaf = owner.leaf_add(chinese["id"], title="中文叶")
        nested = owner.branch_add(zeta["id"], title="nested alpha child")
        nested_leaf = owner.leaf_add(nested["id"], title="nested leaf")
        owner.leaf_claim(zeta_first["id"])
        rejected_claim = owner.leaf_claim(punctuated["id"])
        owner.leaf_finish(
            punctuated["id"],
            claim_id=rejected_claim["claim_id"],
            fence=rejected_claim["fence"],
            outcome="done",
        )
        dropped_claim = owner.leaf_claim(chinese_leaf["id"])
        owner.leaf_finish(
            chinese_leaf["id"],
            claim_id=dropped_claim["claim_id"],
            fence=dropped_claim["fence"],
            outcome="dropped",
        )
    finally:
        owner.close()
    server = build_server(workspace=workspace, actor="owner")

    created_order = [
        zeta_first["id"],
        wide_leaf["id"],
        alpha_leaf["id"],
        punctuated["id"],
        zeta_second["id"],
        chinese_leaf["id"],
        nested_leaf["id"],
    ]
    grouped = [
        punctuated["id"],
        wide_leaf["id"],
        alpha_leaf["id"],
        nested_leaf["id"],
        zeta_first["id"],
        zeta_second["id"],
        chinese_leaf["id"],
    ]
    with sqlite3.connect(db_path) as conn:
        counts_before = {
            table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            for table in ("nodes", "claims", "outputs", "sediments", "events")
        }
        nodes_before = conn.execute(
            "SELECT id, parent_id, title, brief, updated_at FROM nodes ORDER BY id"
        ).fetchall()
        claims_before = conn.execute(
            "SELECT id, actor, expires_at, released_at, release_reason, fence "
            "FROM claims ORDER BY id"
        ).fetchall()

    async def scenario() -> None:
        baseline = _success(await server.call_tool("leaf_list", {}))["data"]
        assert baseline["sort"] == "created"
        assert [item["id"] for item in baseline["leaves"]] == created_order
        created_first_page = _success(await server.call_tool("leaf_list", {"limit": 1}))["data"]
        assert created_first_page["sort"] == "created"
        assert created_first_page["next_cursor"] is not None
        selected = _success(await server.call_tool("leaf_list", {"sort": "parent_title"}))["data"]
        assert selected["sort"] == "parent_title"
        assert selected["total_matches"] == 7
        assert [item["id"] for item in selected["leaves"]] == grouped
        assert selected["status_counts"] == {
            "open": 4,
            "in_progress": 1,
            "blocked": 0,
            "done": 1,
            "dropped": 1,
        }
        by_id = {item["id"]: item for item in selected["leaves"]}
        assert by_id[wide_leaf["id"]]["parent_title"] == "ＡＬＰＨＡ"
        assert by_id[nested_leaf["id"]]["parent_title"] == "nested alpha child"
        assert by_id[zeta_first["id"]]["active_claim"] is not None
        serialized = json.dumps(selected)
        assert "claim_id" not in serialized
        assert '"fence"' not in serialized

        open_only = _success(
            await server.call_tool("leaf_list", {"sort": "parent_title", "status": "open"})
        )["data"]
        assert [item["id"] for item in open_only["leaves"]] == [
            wide_leaf["id"],
            alpha_leaf["id"],
            nested_leaf["id"],
            zeta_second["id"],
        ]
        open_first = _success(
            await server.call_tool(
                "leaf_list",
                {"sort": "parent_title", "status": "open", "limit": 2},
            )
        )["data"]
        assert [item["id"] for item in open_first["leaves"]] == [
            wide_leaf["id"],
            alpha_leaf["id"],
        ]
        assert open_first["total_matches"] == 4
        assert open_first["status_counts"] == {
            "open": 4,
            "in_progress": 0,
            "blocked": 0,
            "done": 0,
            "dropped": 0,
        }
        assert open_first["next_cursor"] is not None
        open_second = _success(
            await server.call_tool(
                "leaf_list",
                {
                    "sort": "parent_title",
                    "status": "open",
                    "limit": 2,
                    "cursor": open_first["next_cursor"],
                },
            )
        )["data"]
        assert [item["id"] for item in open_second["leaves"]] == [
            nested_leaf["id"],
            zeta_second["id"],
        ]
        assert open_second["total_matches"] == 4
        assert open_second["status_counts"] == open_first["status_counts"]
        assert open_second["next_cursor"] is None
        claimed = _success(
            await server.call_tool(
                "leaf_list", {"sort": "parent_title", "claimed": True, "limit": 1}
            )
        )["data"]
        assert [item["id"] for item in claimed["leaves"]] == [zeta_first["id"]]
        in_branch = _success(
            await server.call_tool("leaf_list", {"sort": "parent_title", "branch_id": zeta["id"]})
        )["data"]
        assert [item["id"] for item in in_branch["leaves"]] == [
            nested_leaf["id"],
            zeta_first["id"],
            zeta_second["id"],
        ]

        first_page = _success(
            await server.call_tool("leaf_list", {"sort": "parent_title", "limit": 3})
        )["data"]
        assert [item["id"] for item in first_page["leaves"]] == grouped[:3]
        assert all(
            "brief" not in item and "done_criteria" not in item for item in first_page["leaves"]
        )
        cursor = first_page["next_cursor"]
        assert cursor is not None
        second_page = _success(
            await server.call_tool(
                "leaf_list",
                {
                    "sort": "parent_title",
                    "limit": 3,
                    "cursor": cursor,
                    "include_details": True,
                },
            )
        )["data"]
        assert [item["id"] for item in second_page["leaves"]] == grouped[3:6]
        assert second_page["total_matches"] == 7
        assert second_page["status_counts"] == selected["status_counts"]
        assert second_page["leaves"][1]["brief"] == "stored zeta brief"
        assert second_page["leaves"][1]["done_criteria"] is None
        third_page = _success(
            await server.call_tool(
                "leaf_list",
                {"sort": "parent_title", "limit": 3, "cursor": second_page["next_cursor"]},
            )
        )["data"]
        assert [item["id"] for item in third_page["leaves"]] == grouped[6:]
        assert third_page["truncated"] is False
        assert third_page["next_cursor"] is None

        mismatch = _error(
            await server.call_tool("leaf_list", {"sort": "created", "limit": 3, "cursor": cursor}),
            "INVALID_ARGUMENT",
        )
        assert mismatch["error"]["details"] == {"field": "cursor"}
        reverse_mismatch = _error(
            await server.call_tool(
                "leaf_list",
                {
                    "sort": "parent_title",
                    "limit": 1,
                    "cursor": created_first_page["next_cursor"],
                },
            ),
            "INVALID_ARGUMENT",
        )
        assert reverse_mismatch["error"]["details"] == {"field": "cursor"}
        invalid = _error(
            await server.call_tool("leaf_list", {"sort": "PARENT_TITLE"}),
            "INVALID_ARGUMENT",
        )
        assert invalid["error"]["details"]["tool"] == "leaf_list"
        assert invalid["error"]["details"]["errors"][0]["location"] == "sort"
        assert "parent_title" in invalid["error"]["details"]["errors"][0]["message"]

    _run(scenario(), timeout=30.0)
    with sqlite3.connect(db_path) as conn:
        assert {
            table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            for table in counts_before
        } == counts_before
        assert (
            conn.execute(
                "SELECT id, parent_id, title, brief, updated_at FROM nodes ORDER BY id"
            ).fetchall()
            == nodes_before
        )
        assert (
            conn.execute(
                "SELECT id, actor, expires_at, released_at, release_reason, fence "
                "FROM claims ORDER BY id"
            ).fetchall()
            == claims_before
        )
