from __future__ import annotations

import sqlite3

import pytest

from task_tree import ErrorCode, TaskTreeError


def expect_error(code, fn, *args, **kwargs):
    with pytest.raises(TaskTreeError) as caught:
        fn(*args, **kwargs)
    assert caught.value.code == code
    return caught.value


def test_hierarchy_overview_bfs_counts_and_child_summary(tree, root_id, clock):
    plan = tree.branch_add(root_id, title="  Plan  ", brief="  main branch  ")
    leaf_b = tree.leaf_add(root_id, title="Cross-cutting leaf", done_criteria="tests pass")
    leaf_a = tree.leaf_add(plan["id"], title="Child leaf")

    assert plan["title"] == "Plan"
    assert plan["brief"] == "main branch"
    assert plan["kind"] == "branch"
    assert leaf_b["title"] == "Cross-cutting leaf"
    assert leaf_b["done_criteria"] == "tests pass"
    assert leaf_b["status"] == "open"
    assert leaf_b["effective_status"] == "open"
    assert leaf_b["origin"] == "adhoc"
    assert leaf_a["parent_id"] == plan["id"]

    overview = tree.tree_overview()
    assert [node["id"] for node in overview["nodes"]] == [
        root_id,
        plan["id"],
        leaf_b["id"],
        leaf_a["id"],
    ]
    assert [node["depth"] for node in overview["nodes"]] == [0, 1, 1, 2]
    assert overview["total_visible_nodes"] == 4
    assert overview["truncated"] is False
    assert overview["truncated_reasons"] == []
    assert overview["next_cursor"] is None
    assert overview["leaf_status_counts"] == {
        "open": 2,
        "in_progress": 0,
        "blocked": 0,
        "done": 0,
        "dropped": 0,
    }
    by_id = {node["id"]: node for node in overview["nodes"]}
    assert by_id[root_id]["child_count"] == 2
    assert by_id[root_id]["effective_status"] is None
    assert by_id[plan["id"]]["child_count"] == 1

    detail = tree.node_get(plan["id"], children_limit=1)
    assert detail["node"]["id"] == plan["id"]
    assert detail["children"]["items"][0]["id"] == leaf_a["id"]
    assert detail["children"]["truncated"] is False
    assert detail["active_claim"] is None


def test_node_get_returns_root_to_parent_ancestors(tree, root_id):
    branch = tree.branch_add(root_id, title="Context branch")
    nested = tree.branch_add(branch["id"], title="Nested branch")
    leaf = tree.leaf_add(nested["id"], title="Nested leaf")

    root_detail = tree.node_get(root_id)
    assert root_detail["ancestors"] == []
    assert set(root_detail) == {
        "node",
        "effective_status",
        "closed_at",
        "active_claim",
        "source_update",
        "ancestors",
        "children",
        "documents",
        "outputs",
        "sediments",
    }

    detail = tree.node_get(leaf["id"])
    assert detail["node"]["parent_id"] == nested["id"]
    assert detail["ancestors"] == [
        {
            "id": root_id,
            "kind": "branch",
            "title": "Test project",
            "archived_at": None,
            "summary_document": None,
        },
        {
            "id": branch["id"],
            "kind": "branch",
            "title": "Context branch",
            "archived_at": None,
            "summary_document": None,
        },
        {
            "id": nested["id"],
            "kind": "branch",
            "title": "Nested branch",
            "archived_at": None,
            "summary_document": None,
        },
    ]


def test_node_get_ancestors_include_current_summary_metadata_without_body(tree, root_id):
    root_document = tree.doc_create(
        root_id,
        title="Root guidance draft",
        content="First root body",
        role="summary",
    )["document"]
    tree.doc_revise(
        root_document["id"],
        base_revision=1,
        title="Root guidance",
        content="Current root body",
    )
    branch = tree.branch_add(root_id, title="Context branch")
    branch_document = tree.doc_create(
        branch["id"],
        title="Branch guide",
        content="Branch body",
        role="summary",
    )["document"]
    nested = tree.branch_add(branch["id"], title="Nested branch")
    tree.doc_create(
        nested["id"],
        title="Nested material only",
        content="This is not a summary.",
        role="material",
    )
    leaf = tree.leaf_add(nested["id"], title="Nested leaf")

    ancestors = tree.node_get(leaf["id"])["ancestors"]
    assert [item["id"] for item in ancestors] == [root_id, branch["id"], nested["id"]]
    assert all(
        set(item) == {"id", "kind", "title", "archived_at", "summary_document"}
        for item in ancestors
    )
    root_metadata = tree.node_get(root_id)["documents"]["items"][0]
    branch_metadata = tree.node_get(branch["id"])["documents"]["items"][0]
    assert ancestors[0]["summary_document"] == root_metadata
    assert ancestors[0]["summary_document"]["id"] == root_document["id"]
    assert ancestors[0]["summary_document"]["title"] == "Root guidance"
    assert ancestors[0]["summary_document"]["current_revision"] == 2
    assert "content" not in ancestors[0]["summary_document"]
    assert ancestors[1]["summary_document"] == branch_metadata
    assert ancestors[1]["summary_document"]["id"] == branch_document["id"]
    assert ancestors[1]["summary_document"]["current_revision"] == 1
    assert ancestors[2]["summary_document"] is None


def test_node_get_ancestors_report_archive_only_on_archived_branch(tree, root_id):
    branch = tree.branch_add(root_id, title="Archived ancestor")
    summary = tree.doc_create(
        branch["id"],
        title="Archived guide",
        content="Only readable with include_archived.",
        role="summary",
    )["document"]
    nested = tree.branch_add(branch["id"], title="Nested branch")
    leaf = tree.leaf_add(nested["id"], title="Leaf below archive")
    archived = tree.branch_archive(branch["id"])

    with pytest.raises(TaskTreeError) as exc_info:
        tree.node_get(leaf["id"])
    assert exc_info.value.code == ErrorCode.ARCHIVED

    ancestors = tree.node_get(leaf["id"], include_archived=True)["ancestors"]
    assert [item["id"] for item in ancestors] == [root_id, branch["id"], nested["id"]]
    assert [item["archived_at"] for item in ancestors] == [
        None,
        archived["archived_at"],
        None,
    ]
    assert ancestors[0]["summary_document"] is None
    assert ancestors[1]["summary_document"]["id"] == summary["id"]
    assert ancestors[2]["summary_document"] is None
    with pytest.raises(TaskTreeError) as doc_exc:
        tree.doc_get(summary["id"])
    assert doc_exc.value.code == ErrorCode.ARCHIVED
    readable = tree.doc_get(summary["id"], include_archived=True)
    assert readable["revision"]["content"] == "Only readable with include_archived."


def test_overview_depth_and_node_limit_pagination(tree, root_id):
    plan = tree.branch_add(root_id, title="Plan")
    leaf_b = tree.leaf_add(root_id, title="B")
    leaf_a = tree.leaf_add(plan["id"], title="A")

    shallow = tree.tree_overview(max_depth=1)
    assert [n["id"] for n in shallow["nodes"]] == [root_id, plan["id"], leaf_b["id"]]
    assert shallow["total_visible_nodes"] == 3
    assert shallow["truncated"] is True
    assert "max_depth" in shallow["truncated_reasons"]

    page1 = tree.tree_overview(limit=2)
    assert [n["id"] for n in page1["nodes"]] == [root_id, plan["id"]]
    assert page1["total_visible_nodes"] == 4
    assert page1["truncated"] is True
    assert "max_nodes" in page1["truncated_reasons"]
    assert page1["next_cursor"] is not None
    page2 = tree.tree_overview(limit=2, cursor=page1["next_cursor"])
    assert [n["id"] for n in page2["nodes"]] == [leaf_b["id"], leaf_a["id"]]
    assert page2["truncated"] is False
    assert page2["next_cursor"] is None
    assert page2["total_visible_nodes"] == 4

    combined = tree.tree_overview(max_depth=1, limit=1)
    assert [n["id"] for n in combined["nodes"]] == [root_id]
    assert set(combined["truncated_reasons"]) == {"max_depth", "max_nodes"}
    second = tree.tree_overview(max_depth=1, limit=1, cursor=combined["next_cursor"])
    assert [n["id"] for n in second["nodes"]] == [plan["id"]]
    assert second["truncated"] is True
    assert set(second["truncated_reasons"]) == {"max_depth", "max_nodes"}

    # A cursor only addresses already-visible nodes; it cannot resurrect depth-hidden nodes.
    final = tree.tree_overview(max_depth=1, limit=1, cursor=second["next_cursor"])
    assert [n["id"] for n in final["nodes"]] == [leaf_b["id"]]
    assert final["truncated"] is True
    assert final["truncated_reasons"] == ["max_depth"]
    assert final["next_cursor"] is None


@pytest.mark.parametrize("bad", [0, 11, True, -1, "2"])
def test_overview_rejects_out_of_range_parameters(tree, bad):
    field = "limit"
    if bad == 11:
        field = "max_depth"
    elif bad == "2":
        field = "limit"
    with pytest.raises(TaskTreeError) as caught:
        if bad == 11:
            tree.tree_overview(max_depth=bad)
        else:
            tree.tree_overview(limit=bad)
    assert caught.value.code == ErrorCode.INVALID_ARGUMENT
    assert caught.value.details["field"] == field
    with pytest.raises(TaskTreeError) as caught_depth:
        tree.tree_overview(max_depth=-1)
    assert caught_depth.value.details["field"] == "max_depth"


def test_branch_and_leaf_validation(tree, root_id, db_path):
    err = expect_error(
        ErrorCode.NOT_FOUND,
        tree.branch_add,
        "00000000-0000-0000-0000-000000000000",
        title="x",
    )
    assert err.details["entity"] == "node"
    err = expect_error(ErrorCode.INVALID_ARGUMENT, tree.branch_add, root_id, title="   ")
    assert err.details["field"] == "title"
    err = expect_error(ErrorCode.INVALID_ARGUMENT, tree.branch_add, root_id, title="x" * 501)
    assert err.details["field"] == "title"
    err = expect_error(
        ErrorCode.INVALID_ARGUMENT,
        tree.branch_add,
        root_id,
        title="x",
        brief="b" * 10001,
    )
    assert err.details["field"] == "brief"
    err = expect_error(
        ErrorCode.INVALID_ARGUMENT, tree.branch_add, root_id, title="x\nwith newline"
    )
    assert err.details["field"] == "title"
    err = expect_error(
        ErrorCode.INVALID_ARGUMENT,
        tree.branch_add,
        root_id,
        title="x",
        brief="bad\x00brief",
    )
    assert err.details["field"] == "brief"
    expect_error(ErrorCode.INVALID_ARGUMENT, tree.branch_add, "x", title="y")

    leaf = tree.leaf_add(root_id, title="Leaf")
    err = expect_error(ErrorCode.INVALID_NODE_KIND, tree.branch_add, leaf["id"], title="Under leaf")
    assert err.details["expected"] == "branch"
    err = expect_error(ErrorCode.INVALID_NODE_KIND, tree.leaf_add, leaf["id"], title="Under leaf")
    assert err.details["expected"] == "branch"
    err = expect_error(
        ErrorCode.INVALID_ARGUMENT,
        tree.leaf_add,
        root_id,
        title="Origin",
        origin="magic",
    )
    assert err.details["field"] == "origin"
    err = expect_error(
        ErrorCode.INVALID_ARGUMENT,
        tree.leaf_add,
        root_id,
        title="Adhoc with anchor",
        anchor="Section 1",
    )
    assert err.details["field"] == "origin"
    err = expect_error(
        ErrorCode.INVALID_ARGUMENT,
        tree.leaf_add,
        root_id,
        title="Doc",
        origin="document",
    )
    assert err.details["field"] == "document_id"

    nodes = tree.tree_overview(limit=100)["nodes"]
    assert len(nodes) == 2
    # Failed writes leave no partially created rows or events.
    with sqlite3.connect(db_path) as conn:
        assert conn.execute("SELECT COUNT(*) FROM nodes").fetchone()[0] == 2
        assert conn.execute("SELECT COUNT(*) FROM events").fetchone()[0] == 2


def test_leaf_edit_is_optimistic_and_only_records_changed_fields(tree, root_id, db_path, clock):
    leaf = tree.leaf_add(root_id, title="Draft", brief="old")
    clock.advance(minutes=1)

    updated = tree.leaf_edit(
        leaf["id"],
        revision=leaf["revision"],
        title="  Final  ",
        brief="  new brief  ",
        done_criteria="  verified on Windows  ",
    )
    assert updated["revision"] == leaf["revision"] + 1
    assert updated["title"] == "Final"
    assert updated["brief"] == "new brief"
    assert updated["done_criteria"] == "verified on Windows"
    assert updated["updated_at"] != leaf["updated_at"]

    err = expect_error(
        ErrorCode.NODE_REVISION_CONFLICT,
        tree.leaf_edit,
        leaf["id"],
        revision=leaf["revision"],
        title="Stale",
    )
    assert err.details["current_revision"] == 2
    assert err.details["provided_revision"] == 1
    expect_error(
        ErrorCode.INVALID_ARGUMENT,
        tree.leaf_edit,
        leaf["id"],
        revision=2,
        title="Final",
    )
    expect_error(ErrorCode.INVALID_ARGUMENT, tree.leaf_edit, leaf["id"], revision=2)
    expect_error(ErrorCode.INVALID_ARGUMENT, tree.leaf_edit, leaf["id"], revision=0, title="x")
    expect_error(
        ErrorCode.NOT_FOUND,
        tree.leaf_edit,
        "00000000-0000-0000-0000-000000000000",
        revision=1,
        title="x",
    )

    cleared = tree.leaf_edit(leaf["id"], revision=2, done_criteria=None)
    assert cleared["revision"] == 3
    assert cleared["done_criteria"] is None
    expect_error(ErrorCode.INVALID_NODE_KIND, tree.leaf_edit, root_id, revision=1, title="x")

    with sqlite3.connect(db_path) as conn:
        row = conn.execute(
            "SELECT actor FROM events WHERE type='leaf.edited' ORDER BY seq DESC LIMIT 1"
        ).fetchone()
        assert row[0] == "owner"
        payload = conn.execute(
            "SELECT payload_json FROM events WHERE type='leaf.edited' ORDER BY seq DESC LIMIT 1"
        ).fetchone()[0]
        assert '"done_criteria"' in payload and '"title"' not in payload


def test_block_reopen_and_fencing(tree, root_id, clock):
    leaf = tree.leaf_add(root_id, title="Work")
    blocked = tree.leaf_block(leaf["id"], reason="waiting for credentials")
    assert blocked["effective_status"] == "blocked"
    assert blocked["blocked_reason"] == "waiting for credentials"
    assert blocked["revision"] == leaf["revision"] + 1

    expect_error(ErrorCode.INVALID_STATE, tree.leaf_block, leaf["id"], reason="again")
    expect_error(ErrorCode.NOT_CLAIMABLE, tree.leaf_claim, leaf["id"])
    err = expect_error(ErrorCode.INVALID_ARGUMENT, tree.leaf_block, leaf["id"], reason=" ")
    assert err.details["field"] == "reason"

    reopened = tree.leaf_reopen(leaf["id"])
    assert reopened["effective_status"] == "open"
    assert reopened["blocked_reason"] is None
    assert reopened["revision"] == blocked["revision"] + 1
    expect_error(ErrorCode.INVALID_STATE, tree.leaf_reopen, leaf["id"])

    tree.leaf_claim(leaf["id"])
    err = expect_error(
        ErrorCode.HAS_ACTIVE_CLAIM,
        tree.leaf_block,
        leaf["id"],
        reason="blocked while active",
    )
    assert err.details["held_by"] == "owner"
    expect_error(ErrorCode.INVALID_STATE, tree.leaf_reopen, leaf["id"])


def test_promote_leaf_to_branch_preserves_history_after_release_and_allows_children(
    tree, root_id, db_path, clock
):
    leaf = tree.leaf_add(root_id, title="Becomes a branch", brief="scope", done_criteria="legacy")
    claim = tree.leaf_claim(leaf["id"], lease_seconds=300)
    output = tree.output_add(
        leaf["id"],
        claim_id=claim["claim_id"],
        fence=claim["fence"],
        kind="report",
        title="Findings",
        summary="Saved evidence",
        ref="docs/report.md",
    )
    doc = tree.doc_create(leaf["id"], title="Leaf notes", content="Kept forever")
    source = tree.sediment_add(
        root_id,
        source_node_id=leaf["id"],
        summary="Useful before promotion",
        source_output_id=output["id"],
    )
    clock.advance(seconds=10)
    tree.leaf_release(leaf["id"], claim_id=claim["claim_id"], fence=claim["fence"])
    clock.advance(seconds=10)
    promoted = tree.leaf_promote(leaf["id"])

    assert promoted["id"] == leaf["id"]
    assert promoted["kind"] == "branch"
    assert promoted["parent_id"] == root_id
    assert promoted["effective_status"] is None
    assert promoted["promoted_at"] is not None
    assert promoted["revision"] == leaf["revision"] + 1
    detail = tree.node_get(leaf["id"])
    assert detail["node"]["kind"] == "branch"
    assert detail["node"]["promoted_at"] is not None
    assert detail["active_claim"] is None
    assert [d["id"] for d in detail["documents"]["items"]] == [doc["document"]["id"]]
    assert [o["id"] for o in detail["outputs"]["items"]] == [output["id"]]
    assert detail["outputs"]["items"][0]["summary"] == "Saved evidence"
    assert tree.doc_get(doc["document"]["id"])["revision"]["content"] == "Kept forever"

    child = tree.branch_add(leaf["id"], title="New sub-branch")
    child_leaf = tree.leaf_add(leaf["id"], title="New child leaf")
    assert child["parent_id"] == leaf["id"]
    assert child_leaf["parent_id"] == leaf["id"]
    overview = tree.tree_overview()
    assert overview["leaf_status_counts"]["open"] == 1
    by_id = {n["id"]: n for n in overview["nodes"]}
    assert by_id[leaf["id"]]["child_count"] == 2

    # Finished claim remains auditable but can never write again.
    expect_error(
        ErrorCode.FENCE_STALE,
        tree.output_add,
        leaf["id"],
        claim_id=claim["claim_id"],
        fence=claim["fence"],
        kind="note",
        title="x",
    )
    expect_error(
        ErrorCode.FENCE_STALE,
        tree.leaf_finish,
        leaf["id"],
        claim_id=claim["claim_id"],
        fence=claim["fence"],
        outcome="done",
    )
    expect_error(ErrorCode.INVALID_NODE_KIND, tree.leaf_promote, leaf["id"])
    assert tree.tree_overview()["leaf_status_counts"]["done"] == 0
    with sqlite3.connect(db_path) as conn:
        row = conn.execute(
            "SELECT release_reason, released_at FROM claims WHERE id = ?",
            (claim["claim_id"],),
        ).fetchone()
        assert row[0] == "released"
        assert row[1] is not None
        assert (
            conn.execute("SELECT fence_seq FROM nodes WHERE id = ?", (leaf["id"],)).fetchone()[0]
            == claim["fence"]
        )
        assert (
            conn.execute("SELECT COUNT(*) FROM sediments WHERE id = ?", (source["id"],)).fetchone()[
                0
            ]
            == 1
        )


def test_promote_closes_expired_claim_without_changing_fence_seq(tree, root_id, db_path, clock):
    leaf = tree.leaf_add(root_id, title="Idle work")
    claim = tree.leaf_claim(leaf["id"], lease_seconds=60)
    clock.advance(seconds=60)  # expiry boundary counts as expired
    assert tree.node_get(leaf["id"])["node"]["effective_status"] == "open"
    assert tree.node_get(leaf["id"])["active_claim"] is None
    promoted = tree.leaf_promote(leaf["id"])
    assert promoted["kind"] == "branch"
    with sqlite3.connect(db_path) as conn:
        assert (
            conn.execute("SELECT fence_seq FROM nodes WHERE id = ?", (leaf["id"],)).fetchone()[0]
            == claim["fence"]
        )
        row = conn.execute(
            "SELECT released_at, release_reason FROM claims WHERE id = ?",
            (claim["claim_id"],),
        ).fetchone()
        assert row[0] is not None and row[1] == "expired"
    # Old claim on a now-branch is a stale fence, not an apparently usable credential.
    expect_error(
        ErrorCode.FENCE_STALE,
        tree.leaf_finish,
        leaf["id"],
        claim_id=claim["claim_id"],
        fence=claim["fence"],
        outcome="done",
    )


def test_promote_does_not_allow_archived_nodes(tree, root_id, db_path):
    branch = tree.branch_add(root_id, title="Archive parent")
    leaf = tree.leaf_add(branch["id"], title="Will be archived")
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            "UPDATE nodes SET archived_at = ? WHERE id = ?",
            ("2026-01-01T00:00:00.000Z", branch["id"]),
        )
    with pytest.raises(TaskTreeError) as caught:
        tree.leaf_promote(leaf["id"])
    assert caught.value.code == ErrorCode.ARCHIVED


def test_ids_are_uuid4_and_unknown_leaf_is_not_found(tree, root_id):
    leaf = tree.leaf_add(root_id, title="x")
    assert leaf["id"] != root_id
    assert len(leaf["id"]) == 36
    assert leaf["id"][14] == "4"
    expect_error(ErrorCode.NOT_FOUND, tree.node_get, "00000000-0000-0000-0000-000000000000")
    expect_error(ErrorCode.NOT_FOUND, tree.doc_get, "00000000-0000-0000-0000-000000000000")


def test_overview_branch_scope_relative_depth_counts_activity_and_pagination(tree, root_id, clock):
    branch = tree.branch_add(root_id, title="Focused branch")
    first_leaf = tree.leaf_add(branch["id"], title="First scoped leaf")
    nested = tree.branch_add(branch["id"], title="Nested branch")
    deep_leaf = tree.leaf_add(nested["id"], title="Deep scoped leaf")
    outside = tree.leaf_add(root_id, title="Outside leaf")

    whole = tree.tree_overview(max_depth=4)
    assert whole["branch_id"] is None
    assert [node["id"] for node in whole["nodes"]] == [
        root_id,
        branch["id"],
        outside["id"],
        first_leaf["id"],
        nested["id"],
        deep_leaf["id"],
    ]
    assert whole["total_visible_nodes"] == 6
    assert whole["leaf_status_counts"]["open"] == 3

    scoped = tree.tree_overview(branch_id=branch["id"], max_depth=3)
    assert scoped["branch_id"] == branch["id"]
    assert [node["id"] for node in scoped["nodes"]] == [
        branch["id"],
        first_leaf["id"],
        nested["id"],
        deep_leaf["id"],
    ]
    assert [node["depth"] for node in scoped["nodes"]] == [0, 1, 1, 2]
    scoped_by_id = {node["id"]: node for node in scoped["nodes"]}
    assert scoped_by_id[branch["id"]]["parent_id"] == root_id
    assert scoped_by_id[branch["id"]]["child_count"] == 2
    assert scoped_by_id[nested["id"]]["child_count"] == 1
    assert scoped["total_visible_nodes"] == 4
    assert scoped["leaf_status_counts"] == {
        "open": 2,
        "in_progress": 0,
        "blocked": 0,
        "done": 0,
        "dropped": 0,
    }
    assert scoped["truncated"] is False
    assert scoped["next_cursor"] is None

    shallow = tree.tree_overview(branch_id=branch["id"], max_depth=1)
    assert [node["id"] for node in shallow["nodes"]] == [
        branch["id"],
        first_leaf["id"],
        nested["id"],
    ]
    assert shallow["total_visible_nodes"] == 3
    assert shallow["leaf_status_counts"]["open"] == 1
    assert shallow["truncated_reasons"] == ["max_depth"]

    claim = tree.leaf_claim(deep_leaf["id"])
    active = tree.tree_overview(branch_id=branch["id"], max_depth=3)
    active_by_id = {node["id"]: node for node in active["nodes"]}
    assert active_by_id[deep_leaf["id"]]["active_claim"] == {
        "actor": claim["actor"],
        "expires_at": claim["expires_at"],
    }
    # Activity rises through the focused branch without exposing the outside leaf.
    assert active_by_id[deep_leaf["id"]]["last_activity_at"] is not None
    assert (
        active_by_id[nested["id"]]["last_activity_at"]
        == active_by_id[deep_leaf["id"]]["last_activity_at"]
    )
    assert (
        active_by_id[branch["id"]]["last_activity_at"]
        == active_by_id[deep_leaf["id"]]["last_activity_at"]
    )
    assert active_by_id[branch["id"]]["dormant"] is False
    assert active["leaf_status_counts"]["in_progress"] == 1
    assert active["leaf_status_counts"]["open"] == 1
    assert outside["id"] not in active_by_id

    first_page = tree.tree_overview(branch_id=branch["id"], max_depth=3, limit=2)
    assert [node["id"] for node in first_page["nodes"]] == [branch["id"], first_leaf["id"]]
    assert first_page["total_visible_nodes"] == 4
    assert first_page["truncated_reasons"] == ["max_nodes"]
    second_page = tree.tree_overview(
        branch_id=branch["id"],
        max_depth=3,
        limit=2,
        cursor=first_page["next_cursor"],
    )
    assert [node["id"] for node in second_page["nodes"]] == [nested["id"], deep_leaf["id"]]
    assert [node["depth"] for node in second_page["nodes"]] == [1, 2]
    assert second_page["total_visible_nodes"] == 4
    assert second_page["next_cursor"] is None
    assert second_page["truncated"] is False


@pytest.mark.parametrize("bad", ["", "not-a-uuid", 123, True])
def test_overview_rejects_invalid_branch_id(tree, root_id, bad):
    tree.branch_add(root_id, title="Existing branch")
    err = expect_error(ErrorCode.INVALID_ARGUMENT, tree.tree_overview, branch_id=bad)
    assert err.details["field"] == "branch_id"


def test_overview_branch_scope_rejects_wrong_kind_missing_and_archived(tree, root_id):
    branch = tree.branch_add(root_id, title="Will be archived")
    leaf = tree.leaf_add(branch["id"], title="Child leaf")

    missing = "00000000-0000-0000-0000-000000000000"
    err = expect_error(ErrorCode.NOT_FOUND, tree.tree_overview, branch_id=missing)
    assert err.details == {"entity": "node", "id": missing}

    err = expect_error(ErrorCode.INVALID_NODE_KIND, tree.tree_overview, branch_id=leaf["id"])
    assert err.details == {
        "field": "branch_id",
        "node_id": leaf["id"],
        "kind": "leaf",
        "expected": "branch",
    }

    tree.branch_archive(branch["id"])
    err = expect_error(ErrorCode.ARCHIVED, tree.tree_overview, branch_id=branch["id"])
    assert err.details == {"node_id": branch["id"]}
    archived = tree.tree_overview(branch_id=branch["id"], include_archived=True)
    assert [node["id"] for node in archived["nodes"]] == [branch["id"], leaf["id"]]
    assert all(node["archived"] is True for node in archived["nodes"])
    assert tree.tree_overview()["nodes"][0]["id"] == root_id
    assert leaf["id"] not in {node["id"] for node in tree.tree_overview()["nodes"]}


def test_overview_focus_accepts_depth_zero_as_branch_header(tree, root_id):
    branch = tree.branch_add(root_id, title="Summary branch")
    child = tree.leaf_add(branch["id"], title="Child not expanded at zero")
    tree.branch_add(branch["id"], title="Nested not expanded at zero")

    header = tree.tree_overview(branch_id=branch["id"], max_depth=0)
    assert header["branch_id"] == branch["id"]
    assert header["max_depth"] == 0
    assert [node["id"] for node in header["nodes"]] == [branch["id"]]
    assert header["nodes"][0]["depth"] == 0
    assert header["nodes"][0]["child_count"] == 2
    assert header["total_visible_nodes"] == 1
    assert all(value == 0 for value in header["leaf_status_counts"].values())
    assert header["truncated_reasons"] == ["max_depth"]
    assert child["id"] not in {node["id"] for node in header["nodes"]}

    err = expect_error(ErrorCode.INVALID_ARGUMENT, tree.tree_overview, max_depth=0)
    assert err.details["field"] == "max_depth"
    expect_error(
        ErrorCode.INVALID_ARGUMENT,
        tree.tree_overview,
        branch_id=branch["id"],
        max_depth=-1,
    )


def test_overview_cursor_is_bound_to_its_focus(tree, root_id):
    from task_tree.core.service import _encode_cursor

    branch_a = tree.branch_add(root_id, title="Branch A")
    branch_b = tree.branch_add(root_id, title="Branch B")
    for branch in (branch_a, branch_b):
        tree.leaf_add(branch["id"], title="First child")
        tree.leaf_add(branch["id"], title="Second child")

    whole = tree.tree_overview(limit=1)
    focused = tree.tree_overview(branch_id=branch_a["id"], limit=1)
    other = tree.tree_overview(branch_id=branch_b["id"], limit=1)
    assert whole["next_cursor"] is not None
    assert focused["next_cursor"] is not None
    assert other["next_cursor"] is not None

    for cursor, scope in (
        (whole["next_cursor"], branch_a["id"]),
        (focused["next_cursor"], None),
        (focused["next_cursor"], branch_b["id"]),
    ):
        kwargs = {"limit": 1, "cursor": cursor}
        if scope is not None:
            kwargs["branch_id"] = scope
        err = expect_error(ErrorCode.INVALID_ARGUMENT, tree.tree_overview, **kwargs)
        assert err.details == {"field": "cursor"}

    # UUIDs are normalized before binding, so an upper-case spelling is the
    # same focus and can safely resume the same snapshot.
    resumed = tree.tree_overview(
        branch_id=branch_a["id"].upper(), limit=1, cursor=focused["next_cursor"]
    )
    assert len(resumed["nodes"]) == 1
    assert resumed["nodes"][0]["id"] != focused["nodes"][0]["id"]

    # A v0.29.0 cursor has no focus claim and is not accepted as a bound token.
    legacy = _encode_cursor(1)
    err = expect_error(
        ErrorCode.INVALID_ARGUMENT,
        tree.tree_overview,
        branch_id=branch_a["id"],
        cursor=legacy,
    )
    assert err.details == {"field": "cursor"}


def test_overview_recent_sort_uses_whole_subtree_activity_and_stable_ties(tree, root_id, clock):
    clock.advance(minutes=1)
    alpha = tree.branch_add(root_id, title="Alpha")
    clock.advance(minutes=1)
    beta = tree.branch_add(root_id, title="Beta")
    clock.advance(minutes=1)
    gamma = tree.branch_add(root_id, title="Gamma")

    clock.advance(minutes=1)
    alpha_child = tree.branch_add(alpha["id"], title="Alpha child")
    created = tree.tree_overview(max_depth=3)
    assert created["sort"] == "created"
    assert [node["id"] for node in created["nodes"]] == [
        root_id,
        alpha["id"],
        beta["id"],
        gamma["id"],
        alpha_child["id"],
    ]

    # The newest activity is two levels below Alpha. The whole-subtree
    # timestamp moves Alpha ahead of its younger siblings without moving the
    # descendants out of their parent-first breadth-first traversal.
    recent = tree.tree_overview(max_depth=3, sort="recent")
    assert recent["sort"] == "recent"
    assert [node["id"] for node in recent["nodes"]] == [
        root_id,
        alpha["id"],
        gamma["id"],
        beta["id"],
        alpha_child["id"],
    ]
    assert [node["depth"] for node in recent["nodes"]] == [0, 1, 1, 1, 2]
    assert recent["leaf_status_counts"] == created["leaf_status_counts"]
    assert recent["total_visible_nodes"] == created["total_visible_nodes"]

    clock.advance(minutes=1)
    alpha_leaf = tree.leaf_add(alpha_child["id"], title="Alpha deep leaf")
    clock.advance(minutes=1)
    beta_leaf = tree.leaf_add(beta["id"], title="Beta leaf")
    recent = tree.tree_overview(max_depth=3, sort="recent")
    assert [node["id"] for node in recent["nodes"]] == [
        root_id,
        beta["id"],
        alpha["id"],
        gamma["id"],
        beta_leaf["id"],
        alpha_child["id"],
        alpha_leaf["id"],
    ]

    clock.advance(minutes=1)
    tree.leaf_claim(alpha_leaf["id"])
    claimed = tree.tree_overview(max_depth=3, sort="recent")
    assert [node["id"] for node in claimed["nodes"][:4]] == [
        root_id,
        alpha["id"],
        beta["id"],
        gamma["id"],
    ]
    assert claimed["leaf_status_counts"]["in_progress"] == 1

    clock.advance(minutes=1)
    tree.doc_create(gamma["id"], title="Gamma notes", content="# Notes\n\nLate document.")
    documented = tree.tree_overview(max_depth=3, sort="recent")
    assert [node["id"] for node in documented["nodes"]] == [
        root_id,
        gamma["id"],
        alpha["id"],
        beta["id"],
        alpha_child["id"],
        beta_leaf["id"],
        alpha_leaf["id"],
    ]

    # Equal whole-subtree timestamps keep creation order among siblings.
    clock.advance(minutes=1)
    delta = tree.leaf_add(root_id, title="Delta leaf")
    epsilon = tree.leaf_add(root_id, title="Epsilon leaf")
    tied = tree.tree_overview(max_depth=3, sort="recent")
    assert [node["id"] for node in tied["nodes"]] == [
        root_id,
        delta["id"],
        epsilon["id"],
        gamma["id"],
        alpha["id"],
        beta["id"],
        alpha_child["id"],
        beta_leaf["id"],
        alpha_leaf["id"],
    ]
    assert [node["id"] for node in tree.tree_overview(max_depth=3)["nodes"]] == [
        root_id,
        alpha["id"],
        beta["id"],
        gamma["id"],
        delta["id"],
        epsilon["id"],
        alpha_child["id"],
        beta_leaf["id"],
        alpha_leaf["id"],
    ]

    focused = tree.tree_overview(branch_id=alpha["id"], max_depth=3, sort="recent")
    assert focused["branch_id"] == alpha["id"]
    assert [node["id"] for node in focused["nodes"]] == [
        alpha["id"],
        alpha_child["id"],
        alpha_leaf["id"],
    ]
    assert focused["leaf_status_counts"]["in_progress"] == 1

    pages = []
    cursor = None
    while True:
        arguments = {"max_depth": 3, "sort": "recent", "limit": 3}
        if cursor is not None:
            arguments["cursor"] = cursor
        page = tree.tree_overview(**arguments)
        pages.append(page)
        cursor = page["next_cursor"]
        if cursor is None:
            break
    assert len(pages) == 3
    assert [node["id"] for page in pages for node in page["nodes"]] == [
        node["id"] for node in tied["nodes"]
    ]
    assert all(page["sort"] == "recent" for page in pages)
    assert all(page["total_visible_nodes"] == tied["total_visible_nodes"] for page in pages)
    assert all(page["leaf_status_counts"] == tied["leaf_status_counts"] for page in pages)

    created_page = tree.tree_overview(max_depth=3, limit=2)
    recent_page = tree.tree_overview(max_depth=3, sort="recent", limit=2)
    for call in (
        lambda: tree.tree_overview(max_depth=3, limit=2, cursor=recent_page["next_cursor"]),
        lambda: tree.tree_overview(
            max_depth=3, sort="recent", limit=2, cursor=created_page["next_cursor"]
        ),
    ):
        err = expect_error(ErrorCode.INVALID_ARGUMENT, call)
        assert err.details == {"field": "cursor"}


def test_overview_recent_sort_non_root_siblings_explicit_created_and_read_only(
    tree, root_id, clock, db_path
):
    parent = tree.branch_add(root_id, title="Parent")
    clock.advance(minutes=1)
    quiet = tree.branch_add(parent["id"], title="Older quiet sibling")
    clock.advance(minutes=1)
    busy = tree.branch_add(parent["id"], title="Younger busy sibling")
    clock.advance(minutes=1)
    grandchild = tree.leaf_add(busy["id"], title="Recent nested work")

    default = tree.tree_overview(max_depth=4)
    explicit = tree.tree_overview(max_depth=4, sort="created")
    assert explicit["sort"] == default["sort"] == "created"
    assert [node["id"] for node in default["nodes"]] == [
        root_id,
        parent["id"],
        quiet["id"],
        busy["id"],
        grandchild["id"],
    ]
    assert [node["id"] for node in explicit["nodes"]] == [node["id"] for node in default["nodes"]]

    # Only the busy non-root sibling's whole subtree has later activity.
    recent = tree.tree_overview(max_depth=4, sort="recent")
    assert [node["id"] for node in recent["nodes"]] == [
        root_id,
        parent["id"],
        busy["id"],
        quiet["id"],
        grandchild["id"],
    ]
    assert [node["depth"] for node in recent["nodes"]] == [0, 1, 2, 2, 3]
    assert recent["total_visible_nodes"] == default["total_visible_nodes"]
    assert recent["leaf_status_counts"] == default["leaf_status_counts"]

    with sqlite3.connect(db_path) as connection:
        events_before = connection.execute("SELECT COUNT(*) FROM events").fetchone()[0]
    created_page = tree.tree_overview(max_depth=4, limit=2)
    created_resumed = tree.tree_overview(max_depth=4, limit=3, cursor=created_page["next_cursor"])
    assert created_resumed["sort"] == "created"
    assert [node["id"] for node in created_page["nodes"] + created_resumed["nodes"]] == [
        node["id"] for node in default["nodes"]
    ]
    explicit_page = tree.tree_overview(max_depth=4, sort="created", limit=2)
    explicit_resumed = tree.tree_overview(
        max_depth=4, sort="created", limit=3, cursor=explicit_page["next_cursor"]
    )
    assert [node["id"] for node in explicit_page["nodes"] + explicit_resumed["nodes"]] == [
        node["id"] for node in default["nodes"]
    ]
    recent_first = tree.tree_overview(max_depth=4, sort="recent", limit=2)
    recent_rest = tree.tree_overview(
        max_depth=4, sort="recent", limit=3, cursor=recent_first["next_cursor"]
    )
    assert [node["id"] for node in recent_first["nodes"] + recent_rest["nodes"]] == [
        node["id"] for node in recent["nodes"]
    ]
    with sqlite3.connect(db_path) as connection:
        assert connection.execute("SELECT COUNT(*) FROM events").fetchone()[0] == events_before
    assert tree.tree_overview(max_depth=4, sort="recent")["nodes"] == recent["nodes"]


@pytest.mark.parametrize("bad_sort", ["", "newest", "CREATED", None, 1, True])
def test_overview_rejects_invalid_sort(tree, bad_sort):
    err = expect_error(ErrorCode.INVALID_ARGUMENT, tree.tree_overview, sort=bad_sort)
    assert err.details["field"] == "sort"


def test_overview_subtree_leaf_status_counts_cover_visible_subtrees(tree, root_id, db_path):
    alpha = tree.branch_add(root_id, title="Active delivery")
    open_leaf = tree.leaf_add(alpha["id"], title="Ready")
    active_leaf = tree.leaf_add(alpha["id"], title="Running")
    tree.leaf_claim(active_leaf["id"])
    nested = tree.branch_add(alpha["id"], title="Nested work")
    done_leaf = tree.leaf_add(nested["id"], title="Finished")
    done_claim = tree.leaf_claim(done_leaf["id"])
    tree.leaf_finish(
        done_leaf["id"],
        claim_id=done_claim["claim_id"],
        fence=done_claim["fence"],
        outcome="done",
    )
    blocked_leaf = tree.leaf_add(nested["id"], title="Waiting")
    tree.leaf_block(blocked_leaf["id"], reason="waiting for review")
    archived = tree.branch_add(alpha["id"], title="Archived work")
    archived_leaf = tree.leaf_add(archived["id"], title="Archived ready leaf")
    tree.branch_archive(archived["id"])
    beta = tree.branch_add(root_id, title="Closed delivery")
    dropped_leaf = tree.leaf_add(beta["id"], title="Abandoned")
    dropped_claim = tree.leaf_claim(dropped_leaf["id"])
    tree.leaf_finish(
        dropped_leaf["id"],
        claim_id=dropped_claim["claim_id"],
        fence=dropped_claim["fence"],
        outcome="dropped",
    )

    def expected(**values):
        counts = {status: 0 for status in ("open", "in_progress", "blocked", "done", "dropped")}
        counts.update(values)
        return counts

    expected_visible = {
        root_id: expected(open=1, in_progress=1, blocked=1, done=1, dropped=1),
        alpha["id"]: expected(open=1, in_progress=1, blocked=1, done=1),
        nested["id"]: expected(blocked=1, done=1),
        open_leaf["id"]: expected(open=1),
        active_leaf["id"]: expected(in_progress=1),
        done_leaf["id"]: expected(done=1),
        blocked_leaf["id"]: expected(blocked=1),
        beta["id"]: expected(dropped=1),
        dropped_leaf["id"]: expected(dropped=1),
    }
    with sqlite3.connect(db_path) as connection:
        events_before = connection.execute("SELECT COUNT(*) FROM events").fetchone()[0]

    whole = tree.tree_overview(max_depth=5)
    assert {node["id"]: node["subtree_leaf_status_counts"] for node in whole["nodes"]} == (
        expected_visible
    )
    assert whole["scope_leaf_status_counts"] == expected_visible[root_id]
    assert archived["id"] not in {node["id"] for node in whole["nodes"]}
    assert archived_leaf["id"] not in {node["id"] for node in whole["nodes"]}

    shallow = tree.tree_overview(max_depth=1)
    assert [node["id"] for node in shallow["nodes"]] == [root_id, alpha["id"], beta["id"]]
    assert shallow["leaf_status_counts"] == expected()
    assert shallow["scope_leaf_status_counts"] == expected_visible[root_id]
    shallow_by_id = {node["id"]: node for node in shallow["nodes"]}
    assert shallow_by_id[root_id]["subtree_leaf_status_counts"] == expected_visible[root_id]
    assert shallow_by_id[alpha["id"]]["subtree_leaf_status_counts"] == expected_visible[alpha["id"]]
    assert shallow_by_id[beta["id"]]["subtree_leaf_status_counts"] == expected_visible[beta["id"]]

    focused = tree.tree_overview(branch_id=alpha["id"], max_depth=0)
    assert [node["id"] for node in focused["nodes"]] == [alpha["id"]]
    assert focused["leaf_status_counts"] == expected()
    assert focused["scope_leaf_status_counts"] == expected_visible[alpha["id"]]
    assert focused["nodes"][0]["subtree_leaf_status_counts"] == expected_visible[alpha["id"]]
    assert focused["truncated_reasons"] == ["max_depth"]

    paged: dict[str, dict[str, int]] = {}
    cursor = None
    while True:
        arguments = {"max_depth": 5, "limit": 2, "sort": "recent"}
        if cursor is not None:
            arguments["cursor"] = cursor
        page = tree.tree_overview(**arguments)
        assert page["scope_leaf_status_counts"] == expected_visible[root_id]
        paged.update({node["id"]: node["subtree_leaf_status_counts"] for node in page["nodes"]})
        cursor = page["next_cursor"]
        if cursor is None:
            break
    assert paged == expected_visible
    with_archived = tree.tree_overview(max_depth=5, include_archived=True)
    archived_counts = {
        node["id"]: node["subtree_leaf_status_counts"] for node in with_archived["nodes"]
    }
    assert archived_counts[archived["id"]] == expected(open=1)
    assert archived_counts[archived_leaf["id"]] == expected(open=1)
    assert archived_counts[alpha["id"]] == expected(open=2, in_progress=1, blocked=1, done=1)
    assert archived_counts[root_id] == expected(open=2, in_progress=1, blocked=1, done=1, dropped=1)
    assert with_archived["scope_leaf_status_counts"] == expected(
        open=2, in_progress=1, blocked=1, done=1, dropped=1
    )

    with sqlite3.connect(db_path) as connection:
        assert connection.execute("SELECT COUNT(*) FROM events").fetchone()[0] == events_before


def test_overview_subtree_counts_follow_claim_expiry_release_reopen_and_promotion(
    tree, root_id, clock
):
    branch = tree.branch_add(root_id, title="Changing delivery")
    leaf = tree.leaf_add(branch["id"], title="Changing leaf")

    def expected(**values):
        counts = {status: 0 for status in ("open", "in_progress", "blocked", "done", "dropped")}
        counts.update(values)
        return counts

    def read_counts():
        overview = tree.tree_overview(max_depth=5)
        return {node["id"]: node["subtree_leaf_status_counts"] for node in overview["nodes"]}

    tree.leaf_claim(leaf["id"], lease_seconds=60)
    in_progress = expected(in_progress=1)
    counts = read_counts()
    assert counts[root_id] == counts[branch["id"]] == counts[leaf["id"]] == in_progress

    clock.advance(seconds=60)
    expired_counts = read_counts()
    open_counts = expected(open=1)
    assert (
        expired_counts[root_id]
        == expired_counts[branch["id"]]
        == expired_counts[leaf["id"]]
        == open_counts
    )
    assert tree.node_get(leaf["id"])["node"]["effective_status"] == "open"

    second = tree.leaf_claim(leaf["id"], lease_seconds=120)
    tree.leaf_release(leaf["id"], claim_id=second["claim_id"], fence=second["fence"])
    released_counts = read_counts()
    assert (
        released_counts[root_id]
        == released_counts[branch["id"]]
        == released_counts[leaf["id"]]
        == open_counts
    )

    third = tree.leaf_claim(leaf["id"], lease_seconds=120)
    tree.leaf_finish(
        leaf["id"],
        claim_id=third["claim_id"],
        fence=third["fence"],
        outcome="done",
    )
    done_counts = read_counts()
    done = expected(done=1)
    assert done_counts[root_id] == done_counts[branch["id"]] == done_counts[leaf["id"]] == done

    tree.leaf_reopen(leaf["id"])
    reopened_counts = read_counts()
    assert (
        reopened_counts[root_id]
        == reopened_counts[branch["id"]]
        == reopened_counts[leaf["id"]]
        == open_counts
    )

    fourth = tree.leaf_claim(leaf["id"], lease_seconds=120)
    tree.leaf_release(leaf["id"], claim_id=fourth["claim_id"], fence=fourth["fence"])
    promoted = tree.leaf_promote(leaf["id"])
    assert promoted["kind"] == "branch"
    promoted_counts = read_counts()
    empty = expected()
    assert promoted_counts[root_id] == promoted_counts[branch["id"]] == empty
    assert promoted_counts[leaf["id"]] == empty

    child = tree.leaf_add(leaf["id"], title="New child leaf")
    child_counts = read_counts()
    assert child_counts[root_id] == child_counts[branch["id"]] == open_counts
    assert child_counts[leaf["id"]] == open_counts
    assert child_counts[child["id"]] == open_counts


@pytest.mark.parametrize(
    "bad_statuses",
    ["open", "", [], (), {}, [""], ["OPEN"], ["done", "unknown"], [1], True],
)
def test_overview_rejects_invalid_leaf_statuses(tree, bad_statuses):
    err = expect_error(
        ErrorCode.INVALID_ARGUMENT,
        tree.tree_overview,
        leaf_statuses=bad_statuses,
    )
    assert err.details["field"] == "leaf_statuses"


def test_overview_filters_nodes_by_whole_subtree_leaf_statuses(tree, root_id, db_path):
    alpha = tree.branch_add(root_id, title="Active delivery")
    open_leaf = tree.leaf_add(alpha["id"], title="Ready")
    active_leaf = tree.leaf_add(alpha["id"], title="Running")
    tree.leaf_claim(active_leaf["id"])
    nested = tree.branch_add(alpha["id"], title="Nested work")
    done_leaf = tree.leaf_add(nested["id"], title="Finished")
    done_claim = tree.leaf_claim(done_leaf["id"])
    tree.leaf_finish(
        done_leaf["id"],
        claim_id=done_claim["claim_id"],
        fence=done_claim["fence"],
        outcome="done",
    )
    blocked_leaf = tree.leaf_add(nested["id"], title="Waiting")
    tree.leaf_block(blocked_leaf["id"], reason="waiting for review")
    archived = tree.branch_add(alpha["id"], title="Archived work")
    archived_leaf = tree.leaf_add(archived["id"], title="Archived ready leaf")
    tree.branch_archive(archived["id"])
    beta = tree.branch_add(root_id, title="Closed delivery")
    dropped_leaf = tree.leaf_add(beta["id"], title="Abandoned")
    dropped_claim = tree.leaf_claim(dropped_leaf["id"])
    tree.leaf_finish(
        dropped_leaf["id"],
        claim_id=dropped_claim["claim_id"],
        fence=dropped_claim["fence"],
        outcome="dropped",
    )
    gamma = tree.branch_add(root_id, title="Empty theme")

    def ids(result):
        return [node["id"] for node in result["nodes"]]

    def zero_counts(**values):
        counts = {status: 0 for status in ("open", "in_progress", "blocked", "done", "dropped")}
        counts.update(values)
        return counts

    with sqlite3.connect(db_path) as connection:
        events_before = connection.execute("SELECT COUNT(*) FROM events").fetchone()[0]

    unfiltered = tree.tree_overview(max_depth=5)
    assert unfiltered["leaf_statuses"] == []
    full_scope = zero_counts(open=1, in_progress=1, blocked=1, done=1, dropped=1)
    assert unfiltered["scope_leaf_status_counts"] == full_scope
    assert gamma["id"] in ids(unfiltered)
    assert archived_leaf["id"] not in ids(unfiltered)

    running = tree.tree_overview(max_depth=5, leaf_statuses=["in_progress"])
    assert ids(running) == [root_id, alpha["id"], active_leaf["id"]]
    assert running["leaf_status_counts"] == zero_counts(in_progress=1)
    assert running["scope_leaf_status_counts"] == full_scope
    assert running["total_visible_nodes"] == 3
    assert running["leaf_statuses"] == ["in_progress"]
    running_alpha = running["nodes"][1]
    assert running_alpha["subtree_leaf_status_counts"] == zero_counts(
        open=1, in_progress=1, blocked=1, done=1
    )

    done = tree.tree_overview(max_depth=5, leaf_statuses=["done"])
    assert ids(done) == [root_id, alpha["id"], nested["id"], done_leaf["id"]]
    assert done["leaf_status_counts"] == zero_counts(done=1)
    assert {node["id"]: node["depth"] for node in done["nodes"]} == {
        root_id: 0,
        alpha["id"]: 1,
        nested["id"]: 2,
        done_leaf["id"]: 3,
    }

    open_or_blocked = tree.tree_overview(max_depth=5, leaf_statuses=["blocked", "open", "open"])
    assert ids(open_or_blocked) == [
        root_id,
        alpha["id"],
        open_leaf["id"],
        nested["id"],
        blocked_leaf["id"],
    ]
    assert open_or_blocked["leaf_statuses"] == ["open", "blocked"]
    assert open_or_blocked["leaf_status_counts"] == zero_counts(open=1, blocked=1)
    assert archived_leaf["id"] not in ids(open_or_blocked)
    for excluded in (beta["id"], dropped_leaf["id"], gamma["id"], archived["id"]):
        assert excluded not in ids(open_or_blocked)

    with_archived = tree.tree_overview(max_depth=5, leaf_statuses=["open"], include_archived=True)
    assert ids(with_archived) == [
        root_id,
        alpha["id"],
        open_leaf["id"],
        archived["id"],
        archived_leaf["id"],
    ]
    assert with_archived["leaf_status_counts"] == zero_counts(open=2)
    assert with_archived["scope_leaf_status_counts"] == zero_counts(
        open=2, in_progress=1, blocked=1, done=1, dropped=1
    )
    archived_branch = next(node for node in with_archived["nodes"] if node["id"] == archived["id"])
    assert archived_branch["archived"] is True
    assert archived_branch["subtree_leaf_status_counts"] == zero_counts(open=1)

    shallow_open = tree.tree_overview(max_depth=1, leaf_statuses=["open"])
    assert ids(shallow_open) == [root_id, alpha["id"]]
    assert shallow_open["leaf_status_counts"] == zero_counts()
    assert shallow_open["scope_leaf_status_counts"] == full_scope
    assert shallow_open["total_visible_nodes"] == 2
    assert shallow_open["truncated_reasons"] == ["max_depth"]
    assert shallow_open["next_cursor"] is None

    shallow_dropped = tree.tree_overview(max_depth=1, leaf_statuses=["dropped"])
    assert ids(shallow_dropped) == [root_id, beta["id"]]
    assert shallow_dropped["truncated_reasons"] == ["max_depth"]

    focused_open = tree.tree_overview(branch_id=alpha["id"], max_depth=0, leaf_statuses=["open"])
    assert ids(focused_open) == [alpha["id"]]
    assert focused_open["leaf_status_counts"] == zero_counts()
    assert focused_open["scope_leaf_status_counts"] == zero_counts(
        open=1, in_progress=1, blocked=1, done=1
    )
    assert focused_open["truncated_reasons"] == ["max_depth"]

    no_match = tree.tree_overview(branch_id=beta["id"], leaf_statuses=["open"])
    assert no_match["nodes"] == []
    assert no_match["total_visible_nodes"] == 0
    assert no_match["leaf_status_counts"] == zero_counts()
    assert no_match["scope_leaf_status_counts"] == zero_counts(dropped=1)
    assert no_match["truncated"] is False
    assert no_match["next_cursor"] is None

    collected = []
    cursor = None
    while True:
        arguments = {
            "max_depth": 5,
            "limit": 2,
            "sort": "recent",
            "leaf_statuses": ["open", "blocked"],
        }
        if cursor is not None:
            arguments["cursor"] = cursor
        page = tree.tree_overview(**arguments)
        assert page["leaf_status_counts"] == zero_counts(open=1, blocked=1)
        assert page["scope_leaf_status_counts"] == full_scope
        collected.extend(page["nodes"])
        cursor = page["next_cursor"]
        if cursor is None:
            break
    assert [node["id"] for node in collected] == ids(open_or_blocked)

    first = tree.tree_overview(max_depth=5, limit=1, leaf_statuses=["open", "blocked"])
    assert first["next_cursor"] is not None
    for changed in ([], None, ["open"], ["done"], ["blocked", "open", "done"]):
        err = expect_error(
            ErrorCode.INVALID_ARGUMENT,
            tree.tree_overview,
            max_depth=5,
            limit=1,
            cursor=first["next_cursor"],
            leaf_statuses=changed,
        )
        assert err.details["field"] == ("leaf_statuses" if changed == [] else "cursor")
    reordered = tree.tree_overview(
        max_depth=5,
        limit=1,
        cursor=first["next_cursor"],
        leaf_statuses=["blocked", "open", "open"],
    )
    assert reordered["leaf_statuses"] == ["open", "blocked"]

    with sqlite3.connect(db_path) as connection:
        assert connection.execute("SELECT COUNT(*) FROM events").fetchone()[0] == events_before
