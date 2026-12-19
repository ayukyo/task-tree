from __future__ import annotations

import sqlite3

import pytest

from task_tree import ErrorCode, TaskTree, TaskTreeError


def _expect_error(callable_, code: ErrorCode) -> TaskTreeError:
    with pytest.raises(TaskTreeError) as caught:
        callable_()
    assert caught.value.code == code
    return caught.value


def _overview(tree: TaskTree, **kwargs):
    kwargs.setdefault("max_depth", 10)
    kwargs.setdefault("limit", 100)
    return tree.tree_overview(**kwargs)


def _claim_leaf(tree: TaskTree, parent_id: str, title: str):
    leaf = tree.leaf_add(parent_id, title=title)
    claim = tree.leaf_claim(leaf["id"])
    return leaf, claim


def test_branch_archive_hides_subtree_and_direct_restore_does_not_bypass_ancestor(
    tree: TaskTree, root_id: str, clock, db_path
) -> None:
    branch_a = tree.branch_add(root_id, title="Archive A")
    branch_b = tree.branch_add(branch_a["id"], title="Archive B")
    leaf = tree.leaf_add(branch_b["id"], title="Archived unicorn leaf")
    sibling = tree.leaf_add(root_id, title="Visible sibling")

    archived_b = tree.branch_archive(branch_b["id"])
    assert archived_b["archived_at"] == "2026-01-01T00:00:00.000Z"
    assert archived_b["revision"] == 2

    clock.advance(seconds=1)
    archived_again = tree.branch_archive(branch_b["id"])
    assert archived_again == archived_b

    tree.branch_archive(branch_a["id"])
    default_view = _overview(tree)
    assert {item["id"] for item in default_view["nodes"]} == {root_id, sibling["id"]}
    assert default_view["total_visible_nodes"] == 2
    assert tree.search("unicorn")["total_matches"] == 0

    full_view = _overview(tree, include_archived=True)
    by_id = {item["id"]: item for item in full_view["nodes"]}
    assert set(by_id) == {root_id, branch_a["id"], branch_b["id"], leaf["id"], sibling["id"]}
    assert by_id[root_id]["archived"] is False
    assert by_id[branch_a["id"]]["archived"] is True
    assert by_id[branch_b["id"]]["archived"] is True
    assert by_id[leaf["id"]]["archived"] is True
    assert by_id[leaf["id"]]["depth"] == 3
    assert by_id[sibling["id"]]["archived"] is False
    archived_matches = tree.search("unicorn", include_archived=True)
    assert [item["id"] for item in archived_matches["items"]] == [leaf["id"]]

    restored_b = tree.branch_restore(branch_b["id"])
    assert restored_b["archived_at"] is None
    assert tree.node_get(branch_b["id"], include_archived=True)["node"]["archived_at"] is None
    still_hidden = _overview(tree)
    assert branch_b["id"] not in {item["id"] for item in still_hidden["nodes"]}
    with_archived = _overview(tree, include_archived=True)
    effective = {item["id"]: item["archived"] for item in with_archived["nodes"]}
    assert effective[branch_b["id"]] is True
    assert effective[leaf["id"]] is True

    tree.branch_restore(branch_a["id"])
    visible_again = _overview(tree)
    assert {item["id"] for item in visible_again["nodes"]} == {
        root_id,
        branch_a["id"],
        branch_b["id"],
        leaf["id"],
        sibling["id"],
    }
    assert tree.search("unicorn")["total_matches"] == 1
    assert tree.branch_restore(branch_b["id"])["archived_at"] is None

    with sqlite3.connect(db_path) as conn:
        archived_events = conn.execute(
            "SELECT COUNT(*) FROM events WHERE type = 'branch.archived' AND entity_id = ?",
            (branch_b["id"],),
        ).fetchone()[0]
        restored_events = conn.execute(
            "SELECT COUNT(*) FROM events WHERE type = 'branch.restored' AND entity_id = ?",
            (branch_b["id"],),
        ).fetchone()[0]
    assert archived_events == 1
    assert restored_events == 1


def test_branch_archive_guards_trunk_kind_and_active_claims(
    tree: TaskTree, root_id: str, clock
) -> None:
    err = _expect_error(lambda: tree.branch_archive(root_id), ErrorCode.INVALID_ARGUMENT)
    assert err.details["node_id"] == root_id

    branch = tree.branch_add(root_id, title="Guarded branch")
    nested = tree.branch_add(branch["id"], title="Nested branch")
    leaf, claim = _claim_leaf(tree, nested["id"], "Claimed leaf")
    leaf_before = tree.node_get(leaf["id"])["node"]

    err = _expect_error(lambda: tree.branch_archive(leaf["id"]), ErrorCode.INVALID_NODE_KIND)
    assert err.details == {"node_id": leaf["id"], "kind": "leaf", "expected": "branch"}

    for target in (branch["id"], nested["id"]):
        err = _expect_error(
            lambda target=target: tree.branch_archive(target), ErrorCode.HAS_ACTIVE_CLAIM
        )
        assert err.details["node_id"] == target
        assert err.details["leaf_id"] == leaf["id"]
        assert err.details["held_by"] == "owner"
        assert err.details["expires_at"] == claim["expires_at"]
        assert tree.node_get(target)["node"]["archived_at"] is None

    clock.advance(seconds=1801)
    archived = tree.branch_archive(branch["id"])
    assert archived["id"] == branch["id"]
    assert archived["archived_at"] is not None
    assert (
        tree.node_get(leaf["id"], include_archived=True)["node"]["revision"]
        == leaf_before["revision"]
    )
    assert tree.node_get(nested["id"], include_archived=True)["node"]["archived_at"] is None
    with pytest.raises(TaskTreeError) as caught:
        tree.branch_archive(nested["id"])
    assert caught.value.code == ErrorCode.ARCHIVED

    err = _expect_error(
        lambda: tree.branch_restore(root_id),
        ErrorCode.INVALID_ARGUMENT,
    )
    assert err.details["node_id"] == root_id
    err = _expect_error(
        lambda: tree.branch_restore(leaf["id"]),
        ErrorCode.INVALID_NODE_KIND,
    )
    assert err.details["expected"] == "branch"


def test_dormant_uses_whole_subtree_activity_and_active_claim(
    tree: TaskTree, root_id: str, clock
) -> None:
    branch = tree.branch_add(root_id, title="Maintenance branch")
    nested = tree.branch_add(branch["id"], title="Nested maintenance")
    leaf = tree.leaf_add(nested["id"], title="Maintenance leaf")
    other_branch = tree.branch_add(root_id, title="Quiet branch")
    tree.leaf_add(other_branch["id"], title="Quiet leaf")

    clock.advance(hours=31 * 24)
    aged = _overview(tree)
    aged_by_id = {item["id"]: item for item in aged["nodes"]}
    assert aged_by_id[root_id]["dormant"] is False
    assert aged_by_id[branch["id"]]["dormant"] is True
    assert aged_by_id[nested["id"]]["dormant"] is True
    assert aged_by_id[other_branch["id"]]["dormant"] is True
    assert aged_by_id[leaf["id"]]["dormant"] is False
    assert aged["dormant_after_days"] == 30

    claim = tree.leaf_claim(leaf["id"], lease_seconds=600)
    shallow = _overview(tree, max_depth=1)
    shallow_by_id = {item["id"]: item for item in shallow["nodes"]}
    assert nested["id"] not in shallow_by_id
    assert shallow_by_id[branch["id"]]["dormant"] is False
    assert shallow_by_id[branch["id"]]["last_activity_at"] == claim["acquired_at"]
    assert shallow_by_id[other_branch["id"]]["dormant"] is True
    assert "max_depth" in shallow["truncated_reasons"]

    during_work = _overview(tree)
    during_by_id = {item["id"]: item for item in during_work["nodes"]}
    assert during_by_id[branch["id"]]["dormant"] is False
    assert during_by_id[nested["id"]]["dormant"] is False
    assert during_by_id[other_branch["id"]]["dormant"] is True

    tree.leaf_release(leaf["id"], claim_id=claim["claim_id"], fence=claim["fence"])
    clock.advance(hours=29 * 24)
    recent = _overview(tree)
    recent_by_id = {item["id"]: item for item in recent["nodes"]}
    assert recent_by_id[branch["id"]]["dormant"] is False
    assert recent_by_id[nested["id"]]["dormant"] is False

    clock.advance(hours=24)
    boundary = _overview(tree)
    boundary_by_id = {item["id"]: item for item in boundary["nodes"]}
    assert boundary_by_id[branch["id"]]["dormant"] is True
    assert boundary_by_id[nested["id"]]["dormant"] is True
    assert boundary_by_id[other_branch["id"]]["dormant"] is True

    custom = _overview(tree, dormant_after_days=40)
    custom_by_id = {item["id"]: item for item in custom["nodes"]}
    assert custom["dormant_after_days"] == 40
    assert custom_by_id[branch["id"]]["dormant"] is False
    assert custom_by_id[nested["id"]]["dormant"] is False
    assert custom_by_id[other_branch["id"]]["dormant"] is True


def test_node_get_reports_source_document_drift_without_changing_leaf(
    tree: TaskTree, root_id: str, clock
) -> None:
    plan = tree.branch_add(root_id, title="Plan")
    doc = tree.doc_create(
        plan["id"],
        title="Requirements",
        content="Requirement text",
    )
    document_id = doc["document"]["id"]
    leaf = tree.leaf_add(
        plan["id"],
        title="Implement requirement",
        origin="document",
        document_id=document_id,
        anchor="R1",
    )

    detail = tree.node_get(leaf["id"])
    assert detail["source_update"] == {
        "document_id": document_id,
        "anchored_revision": 1,
        "latest_revision": 1,
        "latest_title": "Requirements",
        "latest_revision_created_at": "2026-01-01T00:00:00.000Z",
        "stale": False,
    }
    assert detail["node"]["source"] == {
        "origin": "document",
        "document_id": document_id,
        "revision_no": 1,
        "anchor": "R1",
    }

    adhoc = tree.leaf_add(plan["id"], title="Ad hoc work")
    assert tree.node_get(adhoc["id"])["source_update"] is None
    assert tree.node_get(plan["id"])["source_update"] is None

    clock.advance(seconds=30)
    revised = tree.doc_revise(
        document_id,
        base_revision=1,
        title="Requirements v2",
        content="Requirement text, revised",
        note="scope clarification",
    )
    assert revised["document"]["id"] == document_id
    assert revised["revision"]["revision_no"] == 2
    detail = tree.node_get(leaf["id"])
    assert detail["source_update"] == {
        "document_id": document_id,
        "anchored_revision": 1,
        "latest_revision": 2,
        "latest_title": "Requirements v2",
        "latest_revision_created_at": revised["revision"]["created_at"],
        "stale": True,
    }
    assert detail["node"]["source"]["revision_no"] == 1
    assert detail["node"]["source"]["anchor"] == "R1"
    assert detail["effective_status"] == "open"


def _seed_searchable_tree(tree: TaskTree, root_id: str):
    branch = tree.branch_add(
        root_id,
        title="Zebra branch",
        brief="rocket guidance",
    )
    leaf = tree.leaf_add(branch["id"], title="Build guidance")
    claim = tree.leaf_claim(leaf["id"])
    output = tree.output_add(
        leaf["id"],
        claim_id=claim["claim_id"],
        fence=claim["fence"],
        kind="benchmark",
        title="Latency benchmark",
        summary="Falcon latency reduced",
        ref="https://example.test/falcon",
    )
    finished = tree.leaf_finish(
        leaf["id"],
        claim_id=claim["claim_id"],
        fence=claim["fence"],
        outcome="done",
        closing_note="benchmark complete",
    )
    assert finished["outcome"] == "done"
    sediment = tree.sediment_add(
        root_id,
        source_node_id=leaf["id"],
        summary="Otter conclusion is reusable",
        source_output_id=output["id"],
    )
    doc = tree.doc_create(
        branch["id"],
        title="Design guide",
        content="Unicorn architecture notes",
    )
    revised = tree.doc_revise(
        doc["document"]["id"],
        base_revision=1,
        title="Design guide",
        content="Phoenix architecture notes",
    )
    return {
        "branch": branch,
        "leaf": leaf,
        "output": output,
        "sediment": sediment,
        "document": doc["document"],
        "revision": revised["revision"],
    }


def test_search_covers_nodes_latest_documents_outputs_and_sediments(
    tree: TaskTree, root_id: str
) -> None:
    data = _seed_searchable_tree(tree, root_id)

    node_result = tree.search("ROCKET")
    assert node_result["total_matches"] == 1
    node_item = node_result["items"][0]
    assert node_item["type"] == "node"
    assert node_item["id"] == data["branch"]["id"]
    assert node_item["node_id"] == data["branch"]["id"]
    assert node_item["title"] == "Zebra branch"
    assert node_item["archived"] is False
    assert "rocket" in node_item["snippet"].casefold()

    doc_result = tree.search("phoenix")
    assert doc_result["total_matches"] == 1
    doc_item = doc_result["items"][0]
    assert doc_item["type"] == "document"
    assert doc_item["id"] == data["document"]["id"]
    assert doc_item["node_id"] == data["branch"]["id"]
    assert doc_item["title"] == "Design guide"
    assert doc_item["role"] == "material"
    assert doc_item["revision_no"] == 2
    assert doc_item["revision_id"] == data["revision"]["id"]
    assert doc_item["created_at"] == data["revision"]["created_at"]
    assert "phoenix" in doc_item["snippet"].casefold()
    assert tree.search("unicorn")["total_matches"] == 0

    output_result = tree.search("FALCON")
    assert output_result["total_matches"] == 1
    output_item = output_result["items"][0]
    assert output_item["type"] == "output"
    assert output_item["id"] == data["output"]["id"]
    assert output_item["node_id"] == data["leaf"]["id"]
    assert output_item["title"] == "Latency benchmark"
    assert output_item["output_kind"] == "benchmark"
    assert "falcon" in output_item["snippet"].casefold()

    sediment_result = tree.search("otter")
    assert sediment_result["total_matches"] == 1
    sediment_item = sediment_result["items"][0]
    assert sediment_item["type"] == "sediment"
    assert sediment_item["id"] == data["sediment"]["id"]
    assert sediment_item["node_id"] == root_id
    assert sediment_item["source_node_id"] == data["leaf"]["id"]
    assert sediment_item["title"] is None
    assert "otter" in sediment_item["snippet"].casefold()


def test_search_is_casefold_safe_and_snippets_are_bounded(tree: TaskTree, root_id: str) -> None:
    tree.branch_add(root_id, title="Orchard", brief="ÄPFEL Kiste")
    long_text = ("a" * 500) + " needle_unique_token " + ("b" * 500)
    tree.doc_create(root_id, title="Long document", content=long_text)

    unicode_matches = tree.search("äpfel")
    assert [item["type"] for item in unicode_matches["items"]] == ["node"]
    assert "ÄPFEL" in unicode_matches["items"][0]["snippet"]

    long_matches = tree.search("NEEDLE_UNIQUE_TOKEN")
    assert long_matches["total_matches"] == 1
    snippet = long_matches["items"][0]["snippet"]
    assert len(snippet) <= 200
    assert "\n" not in snippet
    assert "needle_unique_token" in snippet.casefold()


def test_search_paginates_without_gaps_or_duplicates(tree: TaskTree, root_id: str) -> None:
    created_ids = {
        tree.leaf_add(root_id, title=f"Shared needle item {index}")["id"] for index in range(5)
    }

    full = tree.search("shared needle", limit=50)
    assert full["total_matches"] == 5
    assert full["truncated"] is False
    assert full["next_cursor"] is None
    expected_order = [item["id"] for item in full["items"]]
    assert set(expected_order) == created_ids

    seen: list[str] = []
    cursor = None
    for expected_count, expected_truncated in ((2, True), (2, True), (1, False)):
        page = tree.search("shared needle", limit=2, cursor=cursor)
        assert page["total_matches"] == 5
        assert len(page["items"]) == expected_count
        assert page["truncated"] is expected_truncated
        seen.extend(item["id"] for item in page["items"])
        cursor = page["next_cursor"]
        assert (cursor is not None) is expected_truncated
    assert cursor is None
    assert seen == expected_order
    assert len(set(seen)) == 5


def test_search_types_filter_before_paginating_and_normalize(tree: TaskTree, root_id: str) -> None:
    branch = tree.branch_add(root_id, title="Facet needle branch")
    document = tree.doc_create(branch["id"], title="Facet needle document", content="details")
    leaf = tree.leaf_add(branch["id"], title="Facet needle leaf")
    claim = tree.leaf_claim(leaf["id"])
    output = tree.output_add(
        leaf["id"],
        claim_id=claim["claim_id"],
        fence=claim["fence"],
        kind="note",
        title="Facet needle output",
        summary="notes",
    )
    sediment = tree.sediment_add(
        root_id,
        source_node_id=leaf["id"],
        summary="Facet needle sediment",
        source_output_id=output["id"],
    )

    everything = tree.search("facet needle", limit=50)
    assert everything["types"] == ["node", "document", "output", "sediment"]
    assert [item["type"] for item in everything["items"]] == [
        "node",
        "node",
        "document",
        "output",
        "sediment",
    ]

    picked = tree.search("facet needle", types=("sediment", "document", "document"), limit=1)
    assert picked["types"] == ["document", "sediment"]
    assert picked["total_matches"] == 2
    assert picked["truncated"] is True
    assert [item["id"] for item in picked["items"]] == [document["document"]["id"]]
    rest = tree.search(
        "facet needle",
        types=("document", "sediment"),
        limit=1,
        cursor=picked["next_cursor"],
    )
    assert rest["types"] == ["document", "sediment"]
    assert rest["total_matches"] == 2
    assert rest["truncated"] is False
    assert [item["id"] for item in rest["items"]] == [sediment["id"]]

    only_output = tree.search("facet needle", types=["output"])
    assert only_output["types"] == ["output"]
    assert only_output["total_matches"] == 1
    assert only_output["items"][0]["id"] == output["id"]
    assert tree.search("facet needle", types=["sediment", "node"])["total_matches"] == 3
    assert tree.search("facet needle", types=["document"])["types"] == ["document"]


@pytest.mark.parametrize(
    "bad_types",
    [[], ["unknown"], ["node", "unknown"], "node", [1], {"node": True}, ("node", None)],
)
def test_search_rejects_invalid_types(tree: TaskTree, bad_types) -> None:
    err = _expect_error(
        lambda: tree.search("anything", types=bad_types),
        ErrorCode.INVALID_ARGUMENT,
    )
    assert err.details["field"] == "types"


def test_search_branch_scope_filters_all_result_types_before_pagination(
    tree: TaskTree, root_id: str
) -> None:
    branch = tree.branch_add(root_id, title="Scope needle branch")
    nested = tree.branch_add(branch["id"], title="Nested alpha")
    leaf = tree.leaf_add(branch["id"], title="Scope needle branch leaf")
    nested_leaf = tree.leaf_add(nested["id"], title="Scope needle nested leaf")
    claim = tree.leaf_claim(nested_leaf["id"])
    document = tree.doc_create(
        nested["id"], title="Scope needle nested guide", content="nested alpha"
    )
    output = tree.output_add(
        nested_leaf["id"],
        claim_id=claim["claim_id"],
        fence=claim["fence"],
        kind="note",
        title="Scope needle nested output",
        summary="nested alpha",
    )
    sediment = tree.sediment_add(
        branch["id"],
        source_node_id=nested_leaf["id"],
        summary="Scope needle branch lesson",
        source_output_id=output["id"],
    )
    outside = tree.branch_add(root_id, title="Scope needle outside")
    outside_leaf = tree.leaf_add(outside["id"], title="Scope needle outside leaf")

    everything = tree.search("scope needle", limit=50)
    assert everything["branch_id"] is None
    assert everything["total_matches"] == 8
    assert outside_leaf["id"] in {item["id"] for item in everything["items"]}

    scoped = tree.search("scope needle", branch_id=branch["id"], limit=50)
    assert scoped["branch_id"] == branch["id"]
    assert scoped["total_matches"] == 6
    assert [item["id"] for item in scoped["items"]] == [
        branch["id"],
        leaf["id"],
        nested_leaf["id"],
        document["document"]["id"],
        output["id"],
        sediment["id"],
    ]

    nested_result = tree.search("scope needle", branch_id=nested["id"], limit=50)
    assert nested_result["total_matches"] == 3
    assert [item["type"] for item in nested_result["items"]] == ["node", "document", "output"]
    assert nested_result["items"][0]["id"] == nested_leaf["id"]
    assert sediment["id"] not in {item["id"] for item in nested_result["items"]}

    only_documents = tree.search(
        "scope needle", branch_id=branch["id"], types=("document",), limit=1
    )
    assert only_documents["branch_id"] == branch["id"]
    assert only_documents["types"] == ["document"]
    assert only_documents["total_matches"] == 1
    assert only_documents["items"][0]["id"] == document["document"]["id"]
    assert (
        tree.search("scope needle", branch_id=nested["id"], types=("sediment",))["total_matches"]
        == 0
    )

    seen: list[str] = []
    cursor = None
    while True:
        page = tree.search("scope needle", branch_id=branch["id"], limit=2, cursor=cursor)
        assert page["total_matches"] == scoped["total_matches"]
        assert page["branch_id"] == branch["id"]
        seen.extend(item["id"] for item in page["items"])
        cursor = page["next_cursor"]
        if cursor is None:
            assert page["truncated"] is False
            break
        assert page["truncated"] is True
    assert seen == [item["id"] for item in scoped["items"]]

    root_scoped = tree.search("scope needle", branch_id=root_id, limit=50)
    assert root_scoped["branch_id"] == root_id
    assert root_scoped["items"] == everything["items"]
    assert root_scoped["total_matches"] == everything["total_matches"]

    archived_branch = tree.branch_add(root_id, title="Scope needle archived branch")
    archived_leaf = tree.leaf_add(archived_branch["id"], title="Scope needle archived leaf")
    tree.branch_archive(archived_branch["id"])
    error = _expect_error(
        lambda: tree.search("scope needle", branch_id=archived_branch["id"]),
        ErrorCode.ARCHIVED,
    )
    assert error.details["node_id"] == archived_branch["id"]
    archived_scope = tree.search(
        "scope needle", branch_id=archived_branch["id"], include_archived=True
    )
    assert archived_scope["total_matches"] == 2
    assert {item["id"] for item in archived_scope["items"]} == {
        archived_branch["id"],
        archived_leaf["id"],
    }
    assert all(item["archived"] for item in archived_scope["items"])
    assert archived_scope["total_matches"] == 2


@pytest.mark.parametrize("bad_branch_id", ["not-a-uuid", 123, True])
def test_search_rejects_invalid_branch_scope_id(tree: TaskTree, bad_branch_id) -> None:
    err = _expect_error(
        lambda: tree.search("anything", branch_id=bad_branch_id),
        ErrorCode.INVALID_ARGUMENT,
    )
    assert err.details["field"] == "branch_id"


def test_search_rejects_missing_or_leaf_branch_scope(tree: TaskTree, root_id: str) -> None:
    leaf = tree.leaf_add(root_id, title="Scope leaf")
    err = _expect_error(
        lambda: tree.search("anything", branch_id=leaf["id"]),
        ErrorCode.INVALID_NODE_KIND,
    )
    assert err.details["field"] == "branch_id"
    assert err.details["node_id"] == leaf["id"]
    err = _expect_error(
        lambda: tree.search("anything", branch_id="00000000-0000-4000-8000-000000000000"),
        ErrorCode.NOT_FOUND,
    )
    assert err.details["entity"] == "node"


@pytest.mark.parametrize("bad_query", ["", "   ", "q" * 201, "line\nbreak", "nul\x00char"])
def test_search_rejects_invalid_queries(tree: TaskTree, bad_query: str) -> None:
    err = _expect_error(lambda: tree.search(bad_query), ErrorCode.INVALID_ARGUMENT)
    assert err.details["field"] == "query"


@pytest.mark.parametrize("bad_limit", [0, 51, -1, True])
def test_search_rejects_invalid_limit(tree: TaskTree, bad_limit) -> None:
    err = _expect_error(
        lambda: tree.search("anything", limit=bad_limit),
        ErrorCode.INVALID_ARGUMENT,
    )
    assert err.details["field"] == "limit"


def test_search_rejects_invalid_archive_flag_and_cursor(tree: TaskTree) -> None:
    err = _expect_error(
        lambda: tree.search("anything", include_archived="yes"),
        ErrorCode.INVALID_ARGUMENT,
    )
    assert err.details["field"] == "include_archived"
    err = _expect_error(
        lambda: tree.search("anything", cursor="not-a-cursor"),
        ErrorCode.INVALID_ARGUMENT,
    )
    assert err.details["field"] == "cursor"


@pytest.mark.parametrize("bad_days", [0, -1, 3651, True, "30"])
def test_overview_rejects_invalid_dormant_threshold(tree: TaskTree, bad_days) -> None:
    err = _expect_error(
        lambda: tree.tree_overview(dormant_after_days=bad_days),
        ErrorCode.INVALID_ARGUMENT,
    )
    assert err.details["field"] == "dormant_after_days"


def test_overview_rejects_non_boolean_archive_flag(tree: TaskTree) -> None:
    err = _expect_error(
        lambda: tree.tree_overview(include_archived=1),
        ErrorCode.INVALID_ARGUMENT,
    )
    assert err.details["field"] == "include_archived"


def test_output_idempotency_replays_conflicts_scopes_and_survives_finish_and_reopen(
    tree: TaskTree, root_id: str, clock, db_path
) -> None:
    leaf, claim = _claim_leaf(tree, root_id, "Idempotent output leaf")
    request = {
        "claim_id": claim["claim_id"],
        "fence": claim["fence"],
        "kind": "finding",
        "title": "Race finding",
        "summary": "details",
        "ref": "docs/race.md",
        "idempotency_key": "output-retry-1",
    }
    first = tree.output_add(leaf["id"], **request)
    assert first["id"]
    clock.advance(seconds=5)
    replay = tree.output_add(leaf["id"], **request)
    assert replay == first

    conflict = _expect_error(
        lambda: tree.output_add(leaf["id"], **{**request, "title": "Different title"}),
        ErrorCode.IDEMPOTENCY_CONFLICT,
    )
    assert conflict.details == {
        "operation": "output_add",
        "idempotency_key": "output-retry-1",
    }
    assert tree.output_add(leaf["id"], **request) == first

    second = tree.output_add(
        leaf["id"],
        **{**request, "title": "Second output", "idempotency_key": "output-retry-2"},
    )
    assert second["id"] != first["id"]

    def counts() -> tuple[int, int, int]:
        with sqlite3.connect(db_path) as conn:
            outputs = conn.execute("SELECT COUNT(*) FROM outputs").fetchone()[0]
            events = conn.execute(
                "SELECT COUNT(*) FROM events WHERE type = 'output.created'"
            ).fetchone()[0]
            keys = conn.execute("SELECT COUNT(*) FROM idempotency_keys").fetchone()[0]
        return outputs, events, keys

    assert counts() == (2, 2, 2)
    tree.leaf_finish(
        leaf["id"],
        claim_id=claim["claim_id"],
        fence=claim["fence"],
        outcome="done",
    )
    assert counts() == (2, 2, 2)

    reopened = TaskTree.open(db_path, actor="owner", clock=clock)
    try:
        assert reopened.output_add(leaf["id"], **request) == first
        conflict_after_finish = _expect_error(
            lambda: reopened.output_add(
                leaf["id"],
                **{**request, "summary": "different after finish"},
            ),
            ErrorCode.IDEMPOTENCY_CONFLICT,
        )
        assert conflict_after_finish.details["operation"] == "output_add"
        _expect_error(
            lambda: reopened.output_add(
                leaf["id"],
                **{**request, "idempotency_key": "new-key-after-finish"},
            ),
            ErrorCode.FENCE_STALE,
        )
        assert counts() == (2, 2, 2)
    finally:
        reopened.close()

    other = TaskTree.open(db_path, actor="other", clock=clock)
    try:
        other_leaf, other_claim = _claim_leaf(other, root_id, "Other actor leaf")
        other_result = other.output_add(
            other_leaf["id"],
            claim_id=other_claim["claim_id"],
            fence=other_claim["fence"],
            kind="finding",
            title="Race finding",
            summary="details",
            ref="docs/race.md",
            idempotency_key="output-retry-1",
        )
        assert other_result["id"] != first["id"]
        assert other_result["created_by"] == "other"
        assert total_output_rows(db_path) == 3
    finally:
        other.close()

    assert counts() == (3, 3, 3)


def total_output_rows(db_path) -> int:
    with sqlite3.connect(db_path) as conn:
        return conn.execute("SELECT COUNT(*) FROM outputs").fetchone()[0]


def test_sediment_idempotency_replays_conflicts_and_has_its_own_operation_scope(
    tree: TaskTree, root_id: str, db_path
) -> None:
    branch = tree.branch_add(root_id, title="Consolidation")
    doc = tree.doc_create(branch["id"], title="Design", content="design body")
    leaf = tree.leaf_add(
        branch["id"],
        title="Implement",
        origin="document",
        document_id=doc["document"]["id"],
    )
    claim = tree.leaf_claim(leaf["id"])
    output = tree.output_add(
        leaf["id"],
        claim_id=claim["claim_id"],
        fence=claim["fence"],
        kind="finding",
        title="Finding",
    )
    request = {
        "source_node_id": leaf["id"],
        "summary": "Reusable lesson",
        "source_output_id": output["id"],
        "idempotency_key": "sediment-retry-1",
    }
    first = tree.sediment_add(root_id, **request)
    replay = tree.sediment_add(root_id, **request)
    assert replay == first
    conflict = _expect_error(
        lambda: tree.sediment_add(root_id, **{**request, "summary": "Other lesson"}),
        ErrorCode.IDEMPOTENCY_CONFLICT,
    )
    assert conflict.details == {
        "operation": "sediment_add",
        "idempotency_key": "sediment-retry-1",
    }
    assert tree.sediment_add(root_id, **request) == first

    reused_across_operations = tree.output_add(
        leaf["id"],
        claim_id=claim["claim_id"],
        fence=claim["fence"],
        kind="note",
        title="Same key in another operation",
        idempotency_key="sediment-retry-1",
    )
    assert reused_across_operations["id"] != first["id"]
    assert (
        tree.output_add(
            leaf["id"],
            claim_id=claim["claim_id"],
            fence=claim["fence"],
            kind="note",
            title="Same key in another operation",
            idempotency_key="sediment-retry-1",
        )
        == reused_across_operations
    )

    with sqlite3.connect(db_path) as conn:
        assert conn.execute("SELECT COUNT(*) FROM sediments").fetchone()[0] == 1
        assert conn.execute("SELECT COUNT(*) FROM outputs").fetchone()[0] == 2
        records = conn.execute(
            "SELECT operation, key FROM idempotency_keys ORDER BY operation"
        ).fetchall()
    assert records == [("output_add", "sediment-retry-1"), ("sediment_add", "sediment-retry-1")]


def test_idempotency_keys_are_validated_for_both_write_operations(
    tree: TaskTree, root_id: str
) -> None:
    leaf, claim = _claim_leaf(tree, root_id, "Validation leaf")
    output = tree.output_add(
        leaf["id"],
        claim_id=claim["claim_id"],
        fence=claim["fence"],
        kind="finding",
        title="Source output",
    )
    bad_keys = ["", "   ", "k" * 129, "line\nbreak", "nul\x00key"]
    for bad_key in bad_keys:
        err = _expect_error(
            lambda bad_key=bad_key: tree.output_add(
                leaf["id"],
                claim_id=claim["claim_id"],
                fence=claim["fence"],
                kind="note",
                title="Invalid key",
                idempotency_key=bad_key,
            ),
            ErrorCode.INVALID_ARGUMENT,
        )
        assert err.details["field"] == "idempotency_key"
        err = _expect_error(
            lambda bad_key=bad_key: tree.sediment_add(
                root_id,
                source_node_id=leaf["id"],
                summary="Invalid key",
                source_output_id=output["id"],
                idempotency_key=bad_key,
            ),
            ErrorCode.INVALID_ARGUMENT,
        )
        assert err.details["field"] == "idempotency_key"

    longest_key = "k" * 128
    accepted = tree.output_add(
        leaf["id"],
        claim_id=claim["claim_id"],
        fence=claim["fence"],
        kind="note",
        title="Longest valid key",
        idempotency_key=longest_key,
    )
    assert accepted["title"] == "Longest valid key"


def test_idempotency_records_are_immutable(tree: TaskTree, root_id: str, db_path) -> None:
    leaf, claim = _claim_leaf(tree, root_id, "Immutable key leaf")
    tree.output_add(
        leaf["id"],
        claim_id=claim["claim_id"],
        fence=claim["fence"],
        kind="note",
        title="Recorded",
        idempotency_key="immutable-key",
    )

    for sql in (
        "UPDATE idempotency_keys SET result_json = '{}'",
        "DELETE FROM idempotency_keys",
    ):
        with (
            sqlite3.connect(db_path) as conn,
            pytest.raises(sqlite3.IntegrityError, match="idempotency records"),
        ):
            conn.execute(sql)
