from __future__ import annotations

import base64
import json
import sqlite3

import pytest

from task_tree import ErrorCode, TaskTree, TaskTreeError


def _expect_error(callable_, code: ErrorCode) -> TaskTreeError:
    with pytest.raises(TaskTreeError) as caught:
        callable_()
    assert caught.value.code == code
    return caught.value


def _ids(result) -> list[str]:
    return [item["id"] for item in result["leaves"]]


def test_leaf_list_filters_effective_status_claimant_and_branch_scope(
    tree: TaskTree, root_id: str, clock, db_path
) -> None:
    branch_a = tree.branch_add(root_id, title="Branch A")
    nested = tree.branch_add(branch_a["id"], title="Nested A")
    branch_b = tree.branch_add(root_id, title="Branch B")

    open_leaf = tree.leaf_add(branch_a["id"], title="Ready leaf")
    owner_leaf = tree.leaf_add(nested["id"], title="Owner active leaf")
    owner_claim = tree.leaf_claim(owner_leaf["id"])
    alice_leaf = tree.leaf_add(branch_b["id"], title="Alice active leaf")
    alice_tree = TaskTree.open(db_path, actor="alice", clock=clock)
    try:
        alice_claim = alice_tree.leaf_claim(alice_leaf["id"])
    finally:
        alice_tree.close()
    blocked_leaf = tree.leaf_add(nested["id"], title="Blocked leaf")
    tree.leaf_block(blocked_leaf["id"], reason="Waiting for hardware")
    done_leaf = tree.leaf_add(branch_a["id"], title="Finished leaf")
    done_claim = tree.leaf_claim(done_leaf["id"])
    tree.leaf_finish(
        done_leaf["id"],
        claim_id=done_claim["claim_id"],
        fence=done_claim["fence"],
        outcome="done",
    )
    dropped_leaf = tree.leaf_add(branch_b["id"], title="Dropped leaf")
    dropped_claim = tree.leaf_claim(dropped_leaf["id"])
    tree.leaf_finish(
        dropped_leaf["id"],
        claim_id=dropped_claim["claim_id"],
        fence=dropped_claim["fence"],
        outcome="dropped",
    )
    expired_leaf = tree.leaf_add(branch_b["id"], title="Expired claim leaf")
    tree.leaf_claim(expired_leaf["id"], lease_seconds=60)
    clock.advance(seconds=61)

    with sqlite3.connect(db_path) as conn:
        event_count = conn.execute("SELECT COUNT(*) FROM events").fetchone()[0]

    all_leaves = tree.leaf_list()
    assert _ids(all_leaves) == [
        open_leaf["id"],
        owner_leaf["id"],
        alice_leaf["id"],
        blocked_leaf["id"],
        done_leaf["id"],
        dropped_leaf["id"],
        expired_leaf["id"],
    ]
    assert all_leaves["schema_version"] == 3
    assert all_leaves["limit"] == 50
    assert all_leaves["total_matches"] == 7
    assert all_leaves["truncated"] is False
    assert all_leaves["next_cursor"] is None
    assert all_leaves["filters"] == {
        "status": None,
        "statuses": [],
        "claimed_by": None,
        "claimed": False,
        "unclaimed": False,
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
    by_id = {item["id"]: item for item in all_leaves["leaves"]}
    assert set(by_id[open_leaf["id"]]) == {
        "id",
        "parent_id",
        "parent_title",
        "title",
        "effective_status",
        "blocked_reason",
        "revision",
        "archived",
        "active_claim",
        "created_at",
        "updated_at",
        "closed_at",
    }
    assert by_id[open_leaf["id"]]["effective_status"] == "open"
    assert by_id[open_leaf["id"]]["parent_title"] == "Branch A"
    assert by_id[owner_leaf["id"]]["parent_title"] == "Nested A"
    assert by_id[open_leaf["id"]]["active_claim"] is None
    assert by_id[owner_leaf["id"]]["effective_status"] == "in_progress"
    assert by_id[owner_leaf["id"]]["active_claim"] == {
        "actor": "owner",
        "expires_at": owner_claim["expires_at"],
    }
    assert by_id[alice_leaf["id"]]["effective_status"] == "in_progress"
    assert by_id[alice_leaf["id"]]["active_claim"] == {
        "actor": "alice",
        "expires_at": alice_claim["expires_at"],
    }
    assert by_id[blocked_leaf["id"]]["effective_status"] == "blocked"
    assert by_id[blocked_leaf["id"]]["blocked_reason"] == "Waiting for hardware"
    assert by_id[done_leaf["id"]]["effective_status"] == "done"
    assert by_id[dropped_leaf["id"]]["effective_status"] == "dropped"
    assert by_id[expired_leaf["id"]]["effective_status"] == "open"
    assert by_id[expired_leaf["id"]]["active_claim"] is None
    assert by_id[expired_leaf["id"]]["archived"] is False

    serialized = json.dumps(all_leaves)
    assert "claim_id" not in serialized
    assert '"fence"' not in serialized
    assert "released_at" not in serialized

    assert _ids(tree.leaf_list(status="open")) == [open_leaf["id"], expired_leaf["id"]]
    assert _ids(tree.leaf_list(status="in_progress")) == [
        owner_leaf["id"],
        alice_leaf["id"],
    ]
    assert _ids(tree.leaf_list(status="blocked")) == [blocked_leaf["id"]]
    assert _ids(tree.leaf_list(status="done")) == [done_leaf["id"]]
    assert _ids(tree.leaf_list(status="dropped")) == [dropped_leaf["id"]]
    assert _ids(tree.leaf_list(claimed_by="owner")) == [owner_leaf["id"]]
    assert _ids(tree.leaf_list(claimed_by="alice")) == [alice_leaf["id"]]
    assert tree.leaf_list(claimed_by="nobody")["leaves"] == []

    assert _ids(tree.leaf_list(branch_id=branch_a["id"])) == [
        open_leaf["id"],
        owner_leaf["id"],
        blocked_leaf["id"],
        done_leaf["id"],
    ]
    assert _ids(tree.leaf_list(branch_id=nested["id"])) == [
        owner_leaf["id"],
        blocked_leaf["id"],
    ]
    assert _ids(tree.leaf_list(branch_id=root_id)) == _ids(all_leaves)
    assert _ids(tree.leaf_list(branch_id=branch_a["id"], status="in_progress")) == [
        owner_leaf["id"]
    ]
    assert _ids(tree.leaf_list(status="blocked", claimed_by="owner")) == []
    assert _ids(tree.leaf_list(branch_id=nested["id"], status="blocked")) == [blocked_leaf["id"]]
    active = tree.leaf_list(statuses=["blocked", "in_progress", "blocked"])
    assert _ids(active) == [owner_leaf["id"], alice_leaf["id"], blocked_leaf["id"]]
    assert active["total_matches"] == 3
    assert active["filters"]["status"] is None
    assert active["filters"]["statuses"] == ["in_progress", "blocked"]
    assert _ids(tree.leaf_list(statuses=["open", "in_progress", "blocked"])) == [
        open_leaf["id"],
        owner_leaf["id"],
        alice_leaf["id"],
        blocked_leaf["id"],
        expired_leaf["id"],
    ]
    assert _ids(
        tree.leaf_list(
            branch_id=nested["id"],
            statuses=["in_progress", "blocked"],
            claimed_by="owner",
        )
    ) == [owner_leaf["id"]]
    assert _ids(tree.leaf_list(status="blocked", claimed_by="owner")) == []
    first_page = tree.leaf_list(statuses=["blocked", "open"], limit=2)
    assert _ids(first_page) == [open_leaf["id"], blocked_leaf["id"]]
    assert first_page["total_matches"] == 3
    assert first_page["truncated"] is True
    second_page = tree.leaf_list(
        statuses=["open", "blocked"], limit=2, cursor=first_page["next_cursor"]
    )
    assert _ids(second_page) == [expired_leaf["id"]]
    assert second_page["total_matches"] == 3
    assert second_page["truncated"] is False

    leaf_kind = _expect_error(
        lambda: tree.leaf_list(branch_id=open_leaf["id"]),
        ErrorCode.INVALID_NODE_KIND,
    )
    assert leaf_kind.details == {
        "field": "branch_id",
        "node_id": open_leaf["id"],
        "kind": "leaf",
        "expected": "branch",
    }
    _expect_error(
        lambda: tree.leaf_list(branch_id="00000000-0000-0000-0000-000000000000"),
        ErrorCode.NOT_FOUND,
    )
    for invalid_call in (
        lambda: tree.leaf_list(branch_id="not-a-uuid"),
        lambda: tree.leaf_list(status="pending"),
        lambda: tree.leaf_list(statuses=[]),
        lambda: tree.leaf_list(statuses="open"),
        lambda: tree.leaf_list(statuses=["pending"]),
        lambda: tree.leaf_list(status="open", statuses=["blocked"]),
        lambda: tree.leaf_list(claimed_by="   "),
        lambda: tree.leaf_list(limit=0),
        lambda: tree.leaf_list(limit=201),
        lambda: tree.leaf_list(limit=True),
        lambda: tree.leaf_list(cursor="not-a-cursor"),
    ):
        _expect_error(invalid_call, ErrorCode.INVALID_ARGUMENT)

    with sqlite3.connect(db_path) as conn:
        assert conn.execute("SELECT COUNT(*) FROM events").fetchone()[0] == event_count


def test_leaf_list_created_desc_orders_newest_first_preserves_ties_and_binds_cursor(
    tree: TaskTree, root_id: str, clock, db_path
) -> None:
    first_branch = tree.branch_add(root_id, title="Creation review first parent")
    second_branch = tree.branch_add(root_id, title="Creation review second parent")
    retired_branch = tree.branch_add(root_id, title="Creation review archived parent")
    oldest = tree.leaf_add(first_branch["id"], title="Zeta oldest original")
    old_tie = tree.leaf_add(second_branch["id"], title="Alpha same old time")
    clock.advance(seconds=10)
    archived = tree.leaf_add(retired_branch["id"], title="Archived middle time")
    tree.branch_archive(retired_branch["id"])
    clock.advance(seconds=10)
    finished = tree.leaf_add(first_branch["id"], title="Finished middle time")
    claim = tree.leaf_claim(finished["id"])
    tree.leaf_finish(
        finished["id"],
        claim_id=claim["claim_id"],
        fence=claim["fence"],
        outcome="done",
    )
    clock.advance(seconds=10)
    newest = tree.leaf_add(first_branch["id"], title="Omega newest")
    new_tie = tree.leaf_add(second_branch["id"], title="Beta same new time")
    tree.leaf_edit(oldest["id"], revision=oldest["revision"], title="Edited oldest zeta")
    with sqlite3.connect(db_path) as conn:
        event_count = conn.execute("SELECT COUNT(*) FROM events").fetchone()[0]

    all_order = [
        newest["id"],
        new_tie["id"],
        finished["id"],
        archived["id"],
        oldest["id"],
        old_tie["id"],
    ]
    listed = tree.leaf_list(sort="created_desc", include_archived=True)
    assert listed["sort"] == "created_desc"
    assert _ids(listed) == all_order
    assert listed["total_matches"] == 6
    by_id = {item["id"]: item for item in listed["leaves"]}
    created_times = [by_id[leaf_id]["created_at"] for leaf_id in all_order]
    assert created_times[:2] == [created_times[1]] * 2
    assert created_times[0] > created_times[2] > created_times[3] > created_times[4]
    assert created_times[4:] == [created_times[4]] * 2
    assert by_id[oldest["id"]]["updated_at"] > by_id[oldest["id"]]["created_at"]
    assert by_id[finished["id"]]["effective_status"] == "done"
    assert by_id[finished["id"]]["closed_at"] is not None
    assert by_id[archived["id"]]["archived"] is True
    assert "claim_id" not in json.dumps(listed)
    assert '"fence"' not in json.dumps(listed)

    # created remains the old-to-new default; created_desc does not reverse ties.
    assert _ids(tree.leaf_list()) == [
        oldest["id"],
        old_tie["id"],
        finished["id"],
        newest["id"],
        new_tie["id"],
    ]
    assert _ids(tree.leaf_list(sort="created_desc")) == [
        newest["id"],
        new_tie["id"],
        finished["id"],
        oldest["id"],
        old_tie["id"],
    ]
    assert _ids(tree.leaf_list(sort="created_desc", branch_id=second_branch["id"])) == [
        new_tie["id"],
        old_tie["id"],
    ]
    assert _ids(tree.leaf_list(sort="created_desc", status="done")) == [finished["id"]]
    assert _ids(tree.leaf_list(sort="created_desc", title_contains="edited oldest")) == [
        oldest["id"]
    ]

    first_page = tree.leaf_list(sort="created_desc", limit=2)
    assert _ids(first_page) == [newest["id"], new_tie["id"]]
    assert first_page["sort"] == "created_desc"
    assert first_page["total_matches"] == 5
    assert first_page["truncated"] is True
    second_page = tree.leaf_list(sort="created_desc", limit=2, cursor=first_page["next_cursor"])
    assert _ids(second_page) == [finished["id"], oldest["id"]]
    assert second_page["sort"] == "created_desc"
    assert second_page["total_matches"] == 5
    third_page = tree.leaf_list(sort="created_desc", limit=2, cursor=second_page["next_cursor"])
    assert _ids(third_page) == [old_tie["id"]]
    assert third_page["truncated"] is False
    assert third_page["next_cursor"] is None

    for other_sort in ("created", "updated", "title", "lease_expires_asc"):
        mismatch = _expect_error(
            lambda selected=other_sort: tree.leaf_list(
                sort=selected, cursor=first_page["next_cursor"]
            ),
            ErrorCode.INVALID_ARGUMENT,
        )
        assert mismatch.details == {"field": "cursor"}
    filtered_mismatch = _expect_error(
        lambda: tree.leaf_list(
            sort="created_desc",
            branch_id=first_branch["id"],
            cursor=first_page["next_cursor"],
        ),
        ErrorCode.INVALID_ARGUMENT,
    )
    assert filtered_mismatch.details == {"field": "cursor"}
    with sqlite3.connect(db_path) as conn:
        assert conn.execute("SELECT COUNT(*) FROM events").fetchone()[0] == event_count


def test_leaf_list_include_ancestor_path_projects_current_page_only(
    tree: TaskTree, root_id: str, db_path
) -> None:
    root_title = tree.node_get(root_id)["node"]["title"]
    top = tree.branch_add(root_id, title="Top / 顶层")
    nested = tree.branch_add(top["id"], title="Nested  🚀")
    deep = tree.leaf_add(nested["id"], title="Deep leaf", brief="deep brief")
    shallow = tree.leaf_add(top["id"], title="Shallow leaf")
    retired = tree.branch_add(top["id"], title="Retired branch")
    archived_leaf = tree.leaf_add(retired["id"], title="Archived leaf")
    tree.branch_archive(retired["id"])
    claim = tree.leaf_claim(deep["id"])
    root_path = [{"id": root_id, "title": root_title}]
    top_path = root_path + [{"id": top["id"], "title": top["title"]}]
    deep_path = top_path + [{"id": nested["id"], "title": nested["title"]}]
    archived_path = top_path + [{"id": retired["id"], "title": retired["title"]}]

    with sqlite3.connect(db_path) as conn:
        before = {
            table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            for table in ("nodes", "claims", "outputs", "sediments", "events")
        }

    compact = tree.leaf_list(sort="title")
    projected = tree.leaf_list(sort="title", include_ancestor_path=True)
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
    assert all("ancestor_path" not in item for item in compact["leaves"])
    expected = {
        deep["id"]: deep_path,
        shallow["id"]: top_path,
    }
    assert _ids(projected) == _ids(compact) == [deep["id"], shallow["id"]]
    assert {item["id"]: item["ancestor_path"] for item in projected["leaves"]} == expected
    assert all("brief" not in item for item in projected["leaves"])
    assert {item["id"]: item["parent_title"] for item in projected["leaves"]} == {
        deep["id"]: nested["title"],
        shallow["id"]: top["title"],
    }
    assert json.loads(json.dumps(projected))["leaves"][0]["ancestor_path"] == deep_path
    assert claim["claim_id"] not in json.dumps(projected)
    assert '"fence"' not in json.dumps(projected)

    first_compact = tree.leaf_list(sort="title", limit=1)
    first_projected = tree.leaf_list(sort="title", limit=1, include_ancestor_path=True)
    assert first_projected["next_cursor"] == first_compact["next_cursor"]
    assert first_projected["truncated"] is True
    assert _ids(first_projected) == [deep["id"]]
    assert first_projected["leaves"][0]["ancestor_path"] == deep_path
    assert first_compact["leaves"][0].get("ancestor_path") is None
    cursor = first_compact["next_cursor"]
    second_compact = tree.leaf_list(sort="title", limit=1, cursor=cursor)
    second_projected = tree.leaf_list(
        sort="title", limit=1, cursor=cursor, include_ancestor_path=True
    )
    assert _ids(second_compact) == _ids(second_projected) == [shallow["id"]]
    assert second_projected["leaves"][0]["ancestor_path"] == top_path
    assert "ancestor_path" not in second_compact["leaves"][0]
    assert second_projected["total_matches"] == second_compact["total_matches"] == 2
    assert second_projected["status_counts"] == second_compact["status_counts"]
    assert second_projected["next_cursor"] is None
    assert second_projected["truncated"] is False

    combined = tree.leaf_list(sort="title", include_details=True, include_ancestor_path=True)
    combined_by_id = {item["id"]: item for item in combined["leaves"]}
    assert combined_by_id[deep["id"]]["brief"] == "deep brief"
    assert combined_by_id[deep["id"]]["done_criteria"] is None
    assert combined_by_id[deep["id"]]["ancestor_path"] == deep_path
    assert combined_by_id[shallow["id"]]["brief"] == ""
    assert combined_by_id[shallow["id"]]["done_criteria"] is None
    assert combined_by_id[shallow["id"]]["ancestor_path"] == top_path
    assert _ids(combined) == _ids(compact)

    assert _ids(tree.leaf_list(branch_id=nested["id"], include_ancestor_path=True)) == [deep["id"]]
    archived = tree.leaf_list(
        statuses=["open", "in_progress"],
        sort="title",
        include_archived=True,
        include_ancestor_path=True,
    )
    archived_by_id = {item["id"]: item for item in archived["leaves"]}
    assert archived_by_id[archived_leaf["id"]]["archived"] is True
    assert archived_by_id[archived_leaf["id"]]["ancestor_path"] == archived_path
    assert archived_by_id[deep["id"]]["ancestor_path"] == deep_path
    assert archived_by_id[shallow["id"]]["ancestor_path"] == top_path
    assert _ids(tree.leaf_list()) == [deep["id"], shallow["id"]]

    for invalid_value in ("yes", 1, 0, None, []):
        bad = _expect_error(
            lambda value=invalid_value: tree.leaf_list(include_ancestor_path=value),
            ErrorCode.INVALID_ARGUMENT,
        )
        assert bad.details == {"field": "include_ancestor_path"}

    with sqlite3.connect(db_path) as conn:
        after = {
            table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] for table in before
        }
    assert after == before


def test_leaf_list_created_at_projects_stored_creation_time_across_lifecycle(
    tree: TaskTree, root_id: str, clock, db_path
) -> None:
    branch_a = tree.branch_add(root_id, title="Original parent")
    branch_b = tree.branch_add(root_id, title="Second parent")
    first = tree.leaf_add(branch_a["id"], title="Original title")
    clock.advance(seconds=90)
    second = tree.leaf_add(branch_b["id"], title="Blocked leaf")
    tree.leaf_block(second["id"], reason="Waiting for a dependency")
    clock.advance(seconds=90)
    edited = tree.leaf_edit(first["id"], revision=first["revision"], title="Updated title")
    clock.advance(seconds=90)
    claim = tree.leaf_claim(first["id"])
    clock.advance(seconds=90)
    tree.leaf_finish(
        first["id"],
        claim_id=claim["claim_id"],
        fence=claim["fence"],
        outcome="done",
    )

    with sqlite3.connect(db_path) as conn:
        stored = dict(conn.execute("SELECT id, created_at FROM nodes").fetchall())
        event_count = conn.execute("SELECT COUNT(*) FROM events").fetchone()[0]

    assert first["created_at"] == stored[first["id"]]
    assert second["created_at"] == stored[second["id"]]
    assert edited["created_at"] == first["created_at"]
    for options in ({}, {"include_details": True}, {"status": "done"}):
        listed = tree.leaf_list(**options)
        expected_ids = (
            [first["id"]] if options.get("status") == "done" else [first["id"], second["id"]]
        )
        assert _ids(listed) == expected_ids
        by_id = {item["id"]: item for item in listed["leaves"]}
        for leaf_id in expected_ids:
            assert by_id[leaf_id]["created_at"] == stored[leaf_id]
    default = tree.leaf_list()
    by_id = {item["id"]: item for item in default["leaves"]}
    assert by_id[first["id"]]["created_at"] < by_id[second["id"]]["created_at"]
    assert by_id[first["id"]]["created_at"] < by_id[first["id"]]["updated_at"]
    assert by_id[first["id"]]["created_at"] == edited["created_at"]
    assert by_id[second["id"]]["created_at"] == second["created_at"]

    with sqlite3.connect(db_path) as conn:
        assert conn.execute("SELECT COUNT(*) FROM events").fetchone()[0] == event_count


def test_leaf_list_parent_title_contains_filters_current_direct_parents_and_binds_cursor(
    tree: TaskTree, root_id: str, db_path
) -> None:
    alpha = tree.branch_add(root_id, title="Firmware Program ＡＬＰＨＡ")
    alpha_leaf = tree.leaf_add(
        alpha["id"],
        title="Ready alpha leaf",
        brief="stored alpha brief",
        done_criteria="Keep criteria verbatim",
    )
    nested = tree.branch_add(alpha["id"], title="Nested Lab")
    nested_leaf = tree.leaf_add(nested["id"], title="Nested firmware leaf")
    beta = tree.branch_add(root_id, title="Firmware Beta")
    beta_leaf = tree.leaf_add(beta["id"], title="Blocked beta leaf")
    tree.leaf_block(beta_leaf["id"], reason="Waiting for upstream data")
    garden = tree.branch_add(root_id, title="Garden")
    garden_leaf = tree.leaf_add(garden["id"], title="Firmware in leaf title only")
    legacy = tree.branch_add(root_id, title="Legacy Firmware")
    archived_leaf = tree.leaf_add(legacy["id"], title="Archived parent match")
    tree.branch_archive(legacy["id"])
    sharp_s = tree.branch_add(root_id, title="Straße Team")
    sharp_leaf = tree.leaf_add(sharp_s["id"], title="Canonical leaf")
    chinese = tree.branch_add(root_id, title="固件任务组")
    chinese_leaf = tree.leaf_add(chinese["id"], title="中文叶")

    with sqlite3.connect(db_path) as conn:
        tables_before = {
            table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            for table in ("nodes", "claims", "outputs", "sediments", "events")
        }
        nodes_before = conn.execute(
            "SELECT id, parent_id, title, brief, updated_at FROM nodes ORDER BY id"
        ).fetchall()

    filtered = tree.leaf_list(parent_title_contains="  firmware  ")
    assert filtered["filters"]["parent_title_contains"] == "firmware"
    assert _ids(filtered) == [alpha_leaf["id"], beta_leaf["id"]]
    assert filtered["total_matches"] == 2
    assert filtered["status_counts"] == {
        "open": 1,
        "in_progress": 0,
        "blocked": 1,
        "done": 0,
        "dropped": 0,
    }
    assert filtered["sort"] == "created"
    assert all("brief" not in leaf and "done_criteria" not in leaf for leaf in filtered["leaves"])

    assert _ids(tree.leaf_list(parent_title_contains="ＦＩＲＭＷＡＲＥ")) == [
        alpha_leaf["id"],
        beta_leaf["id"],
    ]
    assert _ids(tree.leaf_list(parent_title_contains="STRASSE")) == [sharp_leaf["id"]]
    assert _ids(tree.leaf_list(parent_title_contains="straße")) == [sharp_leaf["id"]]
    assert _ids(tree.leaf_list(parent_title_contains="  FIRMWARE   program  ")) == []
    assert _ids(tree.leaf_list(parent_title_contains="firmware program")) == [alpha_leaf["id"]]
    assert _ids(tree.leaf_list(parent_title_contains="固件")) == [chinese_leaf["id"]]
    assert _ids(tree.leaf_list(parent_title_contains="alpha")) == [alpha_leaf["id"]]
    assert _ids(tree.leaf_list(parent_title_contains="firm ware")) == []
    assert tree.leaf_list(parent_title_contains="lab")["total_matches"] == 1
    assert _ids(tree.leaf_list(parent_title_contains="Nested Lab")) == [nested_leaf["id"]]

    assert _ids(tree.leaf_list(parent_title_contains="firmware", include_archived=True)) == [
        alpha_leaf["id"],
        beta_leaf["id"],
        archived_leaf["id"],
    ]
    assert _ids(
        tree.leaf_list(
            parent_title_contains="firmware",
            title_contains="BLOCKED",
        )
    ) == [beta_leaf["id"]]
    assert _ids(
        tree.leaf_list(
            parent_title_contains="firmware",
            title_contains="ready",
        )
    ) == [alpha_leaf["id"]]
    assert _ids(tree.leaf_list(parent_title_contains="firmware", status="open")) == [
        alpha_leaf["id"]
    ]
    assert _ids(tree.leaf_list(parent_title_contains="firmware", status="blocked")) == [
        beta_leaf["id"]
    ]
    assert _ids(tree.leaf_list(parent_title_contains="firmware", branch_id=alpha["id"])) == [
        alpha_leaf["id"]
    ]
    assert tree.leaf_list(parent_title_contains="firmware", branch_id=nested["id"])["leaves"] == []
    assert (
        tree.leaf_list(parent_title_contains="firmware", sort="parent_title")["sort"]
        == "parent_title"
    )
    assert _ids(tree.leaf_list(parent_title_contains="firmware", sort="parent_title")) == [
        beta_leaf["id"],
        alpha_leaf["id"],
    ]
    assert _ids(tree.leaf_list(parent_title_contains="garden")) == [garden_leaf["id"]]
    assert _ids(tree.leaf_list(title_contains="firmware", parent_title_contains=None)) == [
        nested_leaf["id"],
        garden_leaf["id"],
    ]

    first_page = tree.leaf_list(parent_title_contains="firmware", limit=1)
    assert _ids(first_page) == [alpha_leaf["id"]]
    assert first_page["truncated"] is True
    assert first_page["total_matches"] == 2
    assert first_page["status_counts"] == filtered["status_counts"]
    resumed = tree.leaf_list(
        parent_title_contains="  ＦＩＲＭＷＡＲＥ  ",
        limit=1,
        cursor=first_page["next_cursor"],
        include_details=True,
    )
    assert resumed["filters"]["parent_title_contains"] == "ＦＩＲＭＷＡＲＥ"
    assert _ids(resumed) == [beta_leaf["id"]]
    assert resumed["total_matches"] == 2
    assert resumed["status_counts"] == filtered["status_counts"]
    assert resumed["leaves"][0]["brief"] == ""
    assert resumed["truncated"] is False
    assert resumed["next_cursor"] is None

    for mismatched_call in (
        lambda: tree.leaf_list(parent_title_contains="beta", cursor=first_page["next_cursor"]),
        lambda: tree.leaf_list(cursor=first_page["next_cursor"]),
        lambda: tree.leaf_list(
            parent_title_contains="firmware",
            include_archived=True,
            cursor=first_page["next_cursor"],
        ),
        lambda: tree.leaf_list(
            parent_title_contains="firmware",
            sort="parent_title",
            cursor=first_page["next_cursor"],
        ),
    ):
        mismatch = _expect_error(mismatched_call, ErrorCode.INVALID_ARGUMENT)
        assert mismatch.details == {"field": "cursor"}
    unfiltered_page = tree.leaf_list(limit=1)
    mismatch = _expect_error(
        lambda: tree.leaf_list(
            parent_title_contains="firmware", cursor=unfiltered_page["next_cursor"]
        ),
        ErrorCode.INVALID_ARGUMENT,
    )
    assert mismatch.details == {"field": "cursor"}

    for invalid_value in ("", "   ", "firmware\nbeta", "a\tb", "a\x00b", "a\u2028b", True, 123, []):
        bad = _expect_error(
            lambda value=invalid_value: tree.leaf_list(parent_title_contains=value),
            ErrorCode.INVALID_ARGUMENT,
        )
        assert bad.details == {"field": "parent_title_contains"}
    too_long = _expect_error(
        lambda: tree.leaf_list(parent_title_contains="x" * 501),
        ErrorCode.INVALID_ARGUMENT,
    )
    assert too_long.details == {"field": "parent_title_contains"}

    with sqlite3.connect(db_path) as conn:
        assert {
            table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            for table in ("nodes", "claims", "outputs", "sediments", "events")
        } == tables_before
        assert (
            conn.execute(
                "SELECT id, parent_id, title, brief, updated_at FROM nodes ORDER BY id"
            ).fetchall()
            == nodes_before
        )


def test_leaf_list_parent_title_sort_groups_current_direct_parents_stably(
    tree: TaskTree, root_id: str, db_path
) -> None:
    zeta = tree.branch_add(root_id, title="Zeta parent")
    zeta_first = tree.leaf_add(zeta["id"], title="zeta first", brief="stored zeta brief")
    wide = tree.branch_add(root_id, title="ＡＬＰＨＡ")
    wide_leaf = tree.leaf_add(wide["id"], title="wide alpha leaf")
    alpha = tree.branch_add(root_id, title="alpha")
    alpha_leaf = tree.leaf_add(alpha["id"], title="plain alpha leaf")
    punctuation = tree.branch_add(root_id, title="! Group")
    punctuated = tree.leaf_add(punctuation["id"], title="punctuation leaf")
    zeta_second = tree.leaf_add(zeta["id"], title="zeta second")
    chinese = tree.branch_add(root_id, title="任务组")
    chinese_leaf = tree.leaf_add(chinese["id"], title="中文叶")
    nested = tree.branch_add(zeta["id"], title="nested alpha child")
    nested_leaf = tree.leaf_add(nested["id"], title="nested leaf")

    tree.leaf_claim(zeta_first["id"])
    done_claim = tree.leaf_claim(punctuated["id"])
    tree.leaf_finish(
        punctuated["id"],
        claim_id=done_claim["claim_id"],
        fence=done_claim["fence"],
        outcome="done",
    )
    dropped_claim = tree.leaf_claim(chinese_leaf["id"])
    tree.leaf_finish(
        chinese_leaf["id"],
        claim_id=dropped_claim["claim_id"],
        fence=dropped_claim["fence"],
        outcome="dropped",
    )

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
        tables_before = {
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

    assert _ids(tree.leaf_list()) == created_order
    listed = tree.leaf_list(sort="parent_title")
    assert _ids(listed) == grouped
    assert listed["sort"] == "parent_title"
    assert listed["total_matches"] == 7
    assert listed["status_counts"] == {
        "open": 4,
        "in_progress": 1,
        "blocked": 0,
        "done": 1,
        "dropped": 1,
    }
    by_id = {item["id"]: item for item in listed["leaves"]}
    assert by_id[wide_leaf["id"]]["parent_title"] == "ＡＬＰＨＡ"
    assert by_id[alpha_leaf["id"]]["parent_title"] == "alpha"
    assert by_id[nested_leaf["id"]]["parent_title"] == "nested alpha child"
    assert by_id[zeta_first["id"]]["parent_title"] == "Zeta parent"
    assert by_id[zeta_first["id"]]["active_claim"] is not None
    assert "claim_id" not in json.dumps(listed)
    assert '"fence"' not in json.dumps(listed)

    assert _ids(tree.leaf_list(sort="parent_title", status="open")) == [
        wide_leaf["id"],
        alpha_leaf["id"],
        nested_leaf["id"],
        zeta_second["id"],
    ]
    open_first = tree.leaf_list(sort="parent_title", status="open", limit=2)
    assert _ids(open_first) == [wide_leaf["id"], alpha_leaf["id"]]
    assert open_first["total_matches"] == 4
    assert open_first["status_counts"] == {
        "open": 4,
        "in_progress": 0,
        "blocked": 0,
        "done": 0,
        "dropped": 0,
    }
    open_second = tree.leaf_list(
        sort="parent_title", status="open", limit=2, cursor=open_first["next_cursor"]
    )
    assert _ids(open_second) == [nested_leaf["id"], zeta_second["id"]]
    assert open_second["total_matches"] == 4
    assert open_second["status_counts"] == open_first["status_counts"]
    assert open_second["next_cursor"] is None
    assert _ids(tree.leaf_list(sort="parent_title", claimed=True)) == [zeta_first["id"]]
    assert _ids(tree.leaf_list(sort="parent_title", unclaimed=True)) == [
        punctuated["id"],
        wide_leaf["id"],
        alpha_leaf["id"],
        nested_leaf["id"],
        zeta_second["id"],
        chinese_leaf["id"],
    ]
    assert _ids(tree.leaf_list(sort="parent_title", branch_id=zeta["id"])) == [
        nested_leaf["id"],
        zeta_first["id"],
        zeta_second["id"],
    ]

    first_page = tree.leaf_list(sort="parent_title", limit=3)
    assert _ids(first_page) == grouped[:3]
    assert all("brief" not in item and "done_criteria" not in item for item in first_page["leaves"])
    second_page = tree.leaf_list(
        sort="parent_title",
        limit=3,
        cursor=first_page["next_cursor"],
        include_details=True,
    )
    assert _ids(second_page) == grouped[3:6]
    assert second_page["total_matches"] == 7
    assert second_page["status_counts"] == listed["status_counts"]
    assert second_page["leaves"][1]["brief"] == "stored zeta brief"
    assert second_page["leaves"][1]["done_criteria"] is None
    third_page = tree.leaf_list(sort="parent_title", limit=3, cursor=second_page["next_cursor"])
    assert _ids(third_page) == grouped[6:]
    assert third_page["truncated"] is False
    assert third_page["next_cursor"] is None

    for other_sort in ("created", "updated", "title", "closed_asc", "lease_expires_asc"):
        mismatch = _expect_error(
            lambda selected=other_sort: tree.leaf_list(
                sort=selected, cursor=first_page["next_cursor"]
            ),
            ErrorCode.INVALID_ARGUMENT,
        )
        assert mismatch.details == {"field": "cursor"}
    initial_created = tree.leaf_list(limit=1)
    reverse_mismatch = _expect_error(
        lambda: tree.leaf_list(sort="parent_title", cursor=initial_created["next_cursor"]),
        ErrorCode.INVALID_ARGUMENT,
    )
    assert reverse_mismatch.details == {"field": "cursor"}
    for invalid_sort in ("PARENT_TITLE", "parent_title ", "parent", True, []):
        bad = _expect_error(
            lambda value=invalid_sort: tree.leaf_list(sort=value),
            ErrorCode.INVALID_ARGUMENT,
        )
        assert bad.details == {"field": "sort"}

    with sqlite3.connect(db_path) as conn:
        assert {
            table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            for table in ("nodes", "claims", "outputs", "sediments", "events")
        } == tables_before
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


def test_leaf_list_claimed_filters_current_active_claims_and_binds_cursor(
    tree: TaskTree, root_id: str, clock, db_path
) -> None:
    branch = tree.branch_add(root_id, title="Current claims")
    early = tree.leaf_add(
        branch["id"],
        title="Early active claim",
        brief="  Early brief\nsecond line  ",
        done_criteria="Check the exact stored criteria",
    )
    late = tree.leaf_add(branch["id"], title="Late active claim")
    expired = tree.leaf_add(branch["id"], title="Expired claim")
    released = tree.leaf_add(branch["id"], title="Released claim")
    tree.leaf_add(branch["id"], title="Never claimed")
    finished = tree.leaf_add(branch["id"], title="Finished claim")
    dropped = tree.leaf_add(branch["id"], title="Dropped claim")
    early_claim = tree.leaf_claim(early["id"], lease_seconds=120)
    alice = TaskTree.open(db_path, actor="alice", clock=clock)
    try:
        late_claim = alice.leaf_claim(late["id"], lease_seconds=240)
    finally:
        alice.close()
    tree.leaf_claim(expired["id"], lease_seconds=60)
    released_claim = tree.leaf_claim(released["id"], lease_seconds=300)
    tree.leaf_release(
        released["id"],
        claim_id=released_claim["claim_id"],
        fence=released_claim["fence"],
    )
    finished_claim = tree.leaf_claim(finished["id"], lease_seconds=300)
    tree.leaf_finish(
        finished["id"],
        claim_id=finished_claim["claim_id"],
        fence=finished_claim["fence"],
        outcome="done",
    )
    dropped_claim = tree.leaf_claim(dropped["id"], lease_seconds=300)
    tree.leaf_finish(
        dropped["id"],
        claim_id=dropped_claim["claim_id"],
        fence=dropped_claim["fence"],
        outcome="dropped",
    )
    clock.advance(seconds=60)

    with sqlite3.connect(db_path) as conn:
        snapshots = {
            table: sorted(conn.execute(f"SELECT * FROM {table}").fetchall())
            for table in ("nodes", "claims", "outputs", "sediments", "events")
        }

    baseline = tree.leaf_list()
    assert baseline["filters"]["claimed"] is False
    assert tree.leaf_list(claimed=False) == baseline
    active = tree.leaf_list(claimed=True)
    assert _ids(active) == [early["id"], late["id"]]
    assert active["total_matches"] == 2
    assert active["filters"]["claimed"] is True
    assert "brief" not in active["leaves"][0]
    assert "done_criteria" not in active["leaves"][0]
    detailed = tree.leaf_list(claimed=True, include_details=True)
    assert _ids(detailed) == [early["id"], late["id"]]
    assert detailed["total_matches"] == active["total_matches"] == 2
    assert detailed["status_counts"] == active["status_counts"]
    assert detailed["filters"] == active["filters"]
    assert detailed["leaves"][0]["brief"] == early["brief"] == "Early brief\nsecond line"
    assert detailed["leaves"][0]["done_criteria"] == early["done_criteria"]
    assert detailed["leaves"][1]["brief"] == ""
    assert detailed["leaves"][1]["done_criteria"] is None
    assert active["status_counts"] == {
        "open": 0,
        "in_progress": 2,
        "blocked": 0,
        "done": 0,
        "dropped": 0,
    }
    by_id = {item["id"]: item for item in active["leaves"]}
    assert by_id[early["id"]]["active_claim"] == {
        "actor": "owner",
        "expires_at": early_claim["expires_at"],
    }
    assert by_id[late["id"]]["active_claim"] == {
        "actor": "alice",
        "expires_at": late_claim["expires_at"],
    }
    serialized = json.dumps(active)
    assert "claim_id" not in serialized
    assert '"fence"' not in serialized
    assert "released_at" not in serialized

    assert _ids(tree.leaf_list(claimed=True, claimed_by="alice")) == [late["id"]]
    assert _ids(tree.leaf_list(claimed=True, claimed_by="owner")) == [early["id"]]
    assert _ids(tree.leaf_list(claimed=True, statuses=["in_progress"])) == [
        early["id"],
        late["id"],
    ]
    assert _ids(tree.leaf_list(claimed=True, status="open")) == []
    assert _ids(tree.leaf_list(claimed=True, claimable=True)) == []
    assert _ids(tree.leaf_list(claimed=True, sort="lease_expires_asc")) == [
        early["id"],
        late["id"],
    ]
    assert _ids(tree.leaf_list(claimed=True, sort="title")) == [early["id"], late["id"]]
    assert _ids(tree.leaf_list(claimed=True, limit=1)) == [early["id"]]

    first = tree.leaf_list(claimed=True, limit=1)
    assert first["total_matches"] == 2
    assert first["next_cursor"] is not None
    second = tree.leaf_list(claimed=True, limit=1, cursor=first["next_cursor"])
    assert _ids(second) == [late["id"]]
    assert second["total_matches"] == 2
    assert second["next_cursor"] is None
    second_detailed = tree.leaf_list(
        claimed=True, limit=1, cursor=first["next_cursor"], include_details=True
    )
    assert _ids(second_detailed) == [late["id"]]
    assert second_detailed["leaves"][0]["brief"] == ""
    assert second_detailed["leaves"][0]["done_criteria"] is None
    assert _ids(tree.leaf_list(claimed=True, limit=2, cursor=first["next_cursor"])) == [late["id"]]
    for changed in (
        lambda cursor: tree.leaf_list(claimed=False, cursor=cursor),
        lambda cursor: tree.leaf_list(cursor=cursor),
        lambda cursor: tree.leaf_list(claimed=True, claimed_by="owner", cursor=cursor),
    ):
        mismatch = _expect_error(
            lambda change=changed: change(first["next_cursor"]), ErrorCode.INVALID_ARGUMENT
        )
        assert mismatch.details == {"field": "cursor"}

    for invalid in ("yes", 1, None, []):
        bad = _expect_error(
            lambda value=invalid: tree.leaf_list(claimed=value), ErrorCode.INVALID_ARGUMENT
        )
        assert bad.details == {"field": "claimed"}
    conflict = _expect_error(
        lambda: tree.leaf_list(claimed=True, unclaimed=True), ErrorCode.INVALID_ARGUMENT
    )
    assert conflict.details == {"field": "claimed"}

    with sqlite3.connect(db_path) as conn:
        assert {
            table: sorted(conn.execute(f"SELECT * FROM {table}").fetchall()) for table in snapshots
        } == snapshots

    clock.advance(seconds=60)
    assert _ids(tree.leaf_list(claimed=True)) == [late["id"]]
    alice = TaskTree.open(db_path, actor="alice", clock=clock)
    try:
        alice.leaf_finish(
            late["id"],
            claim_id=late_claim["claim_id"],
            fence=late_claim["fence"],
            outcome="done",
        )
    finally:
        alice.close()
    assert tree.leaf_list(claimed=True)["leaves"] == []
    assert tree.leaf_list(claimed=True, status="done")["leaves"] == []
    assert tree.leaf_list(claimed=True, status="dropped")["leaves"] == []
    dropped_history = tree.leaf_list(claimed=False, status="dropped")
    assert _ids(dropped_history) == [dropped["id"]]
    assert dropped_history["leaves"][0]["active_claim"] is None


def test_leaf_list_lease_expiry_cutoff_tracks_active_claims_filters_and_binds_cursor(
    tree: TaskTree, root_id: str, clock, db_path
) -> None:
    branch = tree.branch_add(root_id, title="Lease expiry review")
    early = tree.leaf_add(branch["id"], title="Charlie early")
    boundary = tree.leaf_add(branch["id"], title="Alpha boundary")
    late = tree.leaf_add(branch["id"], title="Bravo late")
    expired = tree.leaf_add(branch["id"], title="Already expired")
    released = tree.leaf_add(branch["id"], title="Already released")
    unclaimed = tree.leaf_add(branch["id"], title="Never claimed")
    tree.leaf_claim(early["id"], lease_seconds=120)
    tree.leaf_claim(boundary["id"], lease_seconds=180)
    tree.leaf_claim(late["id"], lease_seconds=240)
    tree.leaf_claim(expired["id"], lease_seconds=60)
    released_claim = tree.leaf_claim(released["id"], lease_seconds=90)
    tree.leaf_release(
        released["id"],
        claim_id=released_claim["claim_id"],
        fence=released_claim["fence"],
    )
    clock.advance(seconds=60)
    with sqlite3.connect(db_path) as conn:
        counts = {
            table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            for table in ("nodes", "claims", "outputs", "sediments", "events")
        }
        claims_before = conn.execute(
            "SELECT id, actor, expires_at, released_at, fence FROM claims ORDER BY id"
        ).fetchall()
        nodes_before = conn.execute(
            "SELECT id, status, updated_at, revision FROM nodes ORDER BY id"
        ).fetchall()

    baseline = tree.leaf_list()
    assert baseline["filters"]["lease_expires_before"] is None
    by_id = {item["id"]: item for item in baseline["leaves"]}
    assert by_id[early["id"]]["active_claim"]["expires_at"] == "2026-01-01T00:02:00.000Z"
    assert by_id[expired["id"]]["active_claim"] is None
    assert by_id[released["id"]]["active_claim"] is None
    assert by_id[unclaimed["id"]]["active_claim"] is None
    assert {
        by_id[expired["id"]]["effective_status"],
        by_id[released["id"]]["effective_status"],
    } == {"open"}

    # The bound is exclusive and normalized; expired or released claims are not active.
    cutoff = "2026-01-01T08:03:00+08:00"
    due = tree.leaf_list(lease_expires_before=cutoff)
    assert _ids(due) == [early["id"]]
    assert due["filters"]["lease_expires_before"] == "2026-01-01T00:03:00.000Z"
    assert due["total_matches"] == 1
    assert due["status_counts"] == {
        "open": 0,
        "in_progress": 1,
        "blocked": 0,
        "done": 0,
        "dropped": 0,
    }
    assert _ids(tree.leaf_list(lease_expires_before="2026-01-01T00:02:00.0009Z")) == []
    assert _ids(tree.leaf_list(lease_expires_before="2026-01-01T00:02:00.001Z")) == [early["id"]]

    all_due = tree.leaf_list(lease_expires_before="2026-01-01T08:04:00.001+08:00")
    assert _ids(all_due) == [early["id"], boundary["id"], late["id"]]
    assert all_due["filters"]["lease_expires_before"] == "2026-01-01T00:04:00.001Z"
    assert all_due["total_matches"] == 3
    assert all_due["status_counts"] == {**due["status_counts"], "in_progress": 3}
    assert _ids(tree.leaf_list(lease_expires_before="2026-01-01T00:00:00Z")) == []

    # The lease bound AND-combines with existing filters before sorting and counts.
    def bounded(**filters):
        return tree.leaf_list(
            lease_expires_before="2026-01-01T08:04:00.001+08:00",
            **filters,
        )

    assert _ids(bounded(status="open")) == []
    assert _ids(bounded(status="in_progress")) == [early["id"], boundary["id"], late["id"]]
    assert _ids(bounded(claimed_by="owner")) == [early["id"], boundary["id"], late["id"]]
    assert _ids(bounded(claimed_by="someone-else")) == []
    assert _ids(bounded(unclaimed=True)) == []
    assert _ids(bounded(claimable=True)) == []
    assert _ids(bounded(title_contains="BOUNDARY")) == [boundary["id"]]
    assert _ids(bounded(branch_id=branch["id"], sort="title")) == [
        boundary["id"],
        late["id"],
        early["id"],
    ]
    titled = bounded(sort="title")
    assert titled["sort"] == "title"
    assert titled["total_matches"] == 3
    assert titled["status_counts"] == {**due["status_counts"], "in_progress": 3}

    first_page = bounded(sort="title", limit=1)
    assert _ids(first_page) == [boundary["id"]]
    assert first_page["truncated"] is True
    assert first_page["total_matches"] == 3
    second_page = tree.leaf_list(
        lease_expires_before="2026-01-01T08:04:00.001+08:00",
        sort="title",
        limit=2,
        cursor=first_page["next_cursor"],
    )
    assert _ids(second_page) == [late["id"], early["id"]]
    assert second_page["truncated"] is False
    assert second_page["next_cursor"] is None
    assert second_page["total_matches"] == 3
    assert second_page["status_counts"] == titled["status_counts"]
    for changed in (
        {"lease_expires_before": "2026-01-01T00:03:00.001Z"},
        {"lease_expires_before": None},
    ):
        mismatch = _expect_error(
            lambda changed_filters=changed: tree.leaf_list(
                sort="title",
                limit=1,
                cursor=first_page["next_cursor"],
                **changed_filters,
            ),
            ErrorCode.INVALID_ARGUMENT,
        )
        assert mismatch.details == {"field": "cursor"}

    for invalid in (
        "2026-01-01T00:04:00",
        "2026-01-01",
        "20260101T000400Z",
        "9999-12-31T23:59:59-08:00",
        "",
        "2026-01-01T00:04:00Z\nextra",
        True,
        123,
    ):
        bad = _expect_error(
            lambda value=invalid: tree.leaf_list(lease_expires_before=value),
            ErrorCode.INVALID_ARGUMENT,
        )
        assert bad.details == {"field": "lease_expires_before"}

    # Listing is read-only for claims and nodes, and expiry alone revokes eligibility.
    with sqlite3.connect(db_path) as conn:
        assert {
            table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            for table in ("nodes", "claims", "outputs", "sediments", "events")
        } == counts
        assert (
            conn.execute(
                "SELECT id, actor, expires_at, released_at, fence FROM claims ORDER BY id"
            ).fetchall()
            == claims_before
        )
        assert (
            conn.execute(
                "SELECT id, status, updated_at, revision FROM nodes ORDER BY id"
            ).fetchall()
            == nodes_before
        )
    clock.advance(seconds=181)
    after_expiry = tree.leaf_list(lease_expires_before="2026-01-01T00:10:00Z")
    assert after_expiry["leaves"] == []
    assert after_expiry["total_matches"] == 0
    assert set(after_expiry["status_counts"].values()) == {0}
    with sqlite3.connect(db_path) as conn:
        assert (
            conn.execute(
                "SELECT id, actor, expires_at, released_at, fence FROM claims ORDER BY id"
            ).fetchall()
            == claims_before
        )


def test_leaf_list_lease_expiry_sort_prioritizes_active_claims_and_keeps_ties_and_tail_stable(
    tree: TaskTree, root_id: str, clock, db_path
) -> None:
    branch = tree.branch_add(root_id, title="Lease priority")
    first_free = tree.leaf_add(branch["id"], title="First free", brief="Visible first")
    late = tree.leaf_add(branch["id"], title="Late active", brief="Visible late")
    tie_first = tree.leaf_add(branch["id"], title="Tie first", brief="Visible tie first")
    released = tree.leaf_add(branch["id"], title="Released tail", brief="Visible released")
    expired = tree.leaf_add(branch["id"], title="Expired tail", brief="Visible expired")
    tie_second = tree.leaf_add(branch["id"], title="Tie second", brief="Visible tie second")
    last_free = tree.leaf_add(branch["id"], title="Last free", brief="Visible last")
    tree.leaf_claim(late["id"], lease_seconds=240)
    tree.leaf_claim(tie_first["id"], lease_seconds=120)
    released_claim = tree.leaf_claim(released["id"], lease_seconds=90)
    tree.leaf_release(
        released["id"],
        claim_id=released_claim["claim_id"],
        fence=released_claim["fence"],
    )
    tree.leaf_claim(expired["id"], lease_seconds=60)
    tree.leaf_claim(tie_second["id"], lease_seconds=120)
    clock.advance(seconds=60)
    created_order = [
        first_free["id"],
        late["id"],
        tie_first["id"],
        released["id"],
        expired["id"],
        tie_second["id"],
        last_free["id"],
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
        nodes_before = conn.execute(
            "SELECT id, status, updated_at, revision FROM nodes ORDER BY id"
        ).fetchall()

    # The public default stays creation order; the new view is opt-in.
    baseline = tree.leaf_list()
    assert baseline["sort"] == "created"
    assert _ids(baseline) == created_order
    by_id = {item["id"]: item for item in baseline["leaves"]}
    assert by_id[expired["id"]]["active_claim"] is None
    assert by_id[released["id"]]["active_claim"] is None
    assert by_id[first_free["id"]]["active_claim"] is None
    assert by_id[last_free["id"]]["active_claim"] is None
    assert by_id[tie_first["id"]]["active_claim"]["expires_at"] == "2026-01-01T00:02:00.000Z"
    assert by_id[tie_second["id"]]["active_claim"]["expires_at"] == "2026-01-01T00:02:00.000Z"
    assert by_id[late["id"]]["active_claim"]["expires_at"] == "2026-01-01T00:04:00.000Z"

    priority = tree.leaf_list(sort="lease_expires_asc")
    assert priority["sort"] == "lease_expires_asc"
    assert _ids(priority) == [
        tie_first["id"],
        tie_second["id"],
        late["id"],
        first_free["id"],
        released["id"],
        expired["id"],
        last_free["id"],
    ]
    assert priority["total_matches"] == 7
    assert priority["truncated"] is False
    assert priority["next_cursor"] is None
    assert priority["status_counts"] == {
        "open": 4,
        "in_progress": 3,
        "blocked": 0,
        "done": 0,
        "dropped": 0,
    }
    encoded = json.dumps(priority)
    assert "claim_id" not in encoded
    assert '"fence"' not in encoded

    # Existing filters still apply before stable sorting and the same counts.
    assert _ids(tree.leaf_list(status="in_progress", sort="lease_expires_asc")) == [
        tie_first["id"],
        tie_second["id"],
        late["id"],
    ]
    assert _ids(tree.leaf_list(claimed_by="owner", sort="lease_expires_asc")) == [
        tie_first["id"],
        tie_second["id"],
        late["id"],
    ]
    # Expired and released claims are not active and therefore never rank first.
    free_order = [first_free["id"], released["id"], expired["id"], last_free["id"]]
    assert _ids(tree.leaf_list(unclaimed=True, sort="lease_expires_asc")) == free_order
    assert _ids(tree.leaf_list(claimable=True, sort="lease_expires_asc")) == free_order
    bounded = tree.leaf_list(lease_expires_before="2026-01-01T00:03:00Z", sort="lease_expires_asc")
    assert _ids(bounded) == [tie_first["id"], tie_second["id"]]
    assert bounded["status_counts"] == {**priority["status_counts"], "open": 0, "in_progress": 2}
    assert _ids(tree.leaf_list(title_contains="TAIL", sort="lease_expires_asc")) == [
        released["id"],
        expired["id"],
    ]

    # Sorting happens before pagination; details project only the page and do not bind.
    first_page = tree.leaf_list(sort="lease_expires_asc", limit=2)
    assert _ids(first_page) == [tie_first["id"], tie_second["id"]]
    assert first_page["total_matches"] == 7
    assert first_page["status_counts"] == priority["status_counts"]
    assert first_page["truncated"] is True
    assert all("brief" not in item and "done_criteria" not in item for item in first_page["leaves"])
    assert first_page["next_cursor"]
    rest = tree.leaf_list(sort="lease_expires_asc", limit=5, cursor=first_page["next_cursor"])
    assert _ids(rest) == [
        late["id"],
        first_free["id"],
        released["id"],
        expired["id"],
        last_free["id"],
    ]
    assert rest["total_matches"] == 7
    assert rest["truncated"] is False
    assert rest["next_cursor"] is None
    with_details = tree.leaf_list(
        sort="lease_expires_asc",
        limit=5,
        cursor=first_page["next_cursor"],
        include_details=True,
    )
    assert _ids(with_details) == _ids(rest)
    assert with_details["leaves"][0]["brief"] == "Visible late"
    assert with_details["leaves"][0]["done_criteria"] is None
    assert [item["brief"].removeprefix("Visible ") for item in with_details["leaves"]] == [
        "late",
        "first",
        "released",
        "expired",
        "last",
    ]
    assert all("brief" not in item for item in rest["leaves"])
    for different_sort in ("created", "title", "closed_asc"):
        mismatch = _expect_error(
            lambda other=different_sort: tree.leaf_list(
                sort=other, limit=2, cursor=first_page["next_cursor"]
            ),
            ErrorCode.INVALID_ARGUMENT,
        )
        assert mismatch.details == {"field": "cursor"}
    omitted = _expect_error(
        lambda: tree.leaf_list(limit=2, cursor=first_page["next_cursor"]),
        ErrorCode.INVALID_ARGUMENT,
    )
    assert omitted.details == {"field": "cursor"}
    for invalid in ("lease_expires_desc", "expires_at", "", True, 1):
        bad = _expect_error(
            lambda value=invalid: tree.leaf_list(sort=value),
            ErrorCode.INVALID_ARGUMENT,
        )
        assert bad.details["field"] == "sort"

    # Listing, including later reads after time advances, changes no stored state.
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
        assert (
            conn.execute(
                "SELECT id, status, updated_at, revision FROM nodes ORDER BY id"
            ).fetchall()
            == nodes_before
        )

    # When equal-expiry claims expire together they both fall into the tail.
    clock.advance(seconds=61)
    after_ties_expired = tree.leaf_list(sort="lease_expires_asc")
    assert _ids(after_ties_expired) == [
        late["id"],
        first_free["id"],
        tie_first["id"],
        released["id"],
        expired["id"],
        tie_second["id"],
        last_free["id"],
    ]
    assert _ids(tree.leaf_list()) == created_order
    with sqlite3.connect(db_path) as conn:
        assert (
            conn.execute(
                "SELECT id, actor, expires_at, released_at, release_reason, fence "
                "FROM claims ORDER BY id"
            ).fetchall()
            == claims_before
        )
        assert {
            table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            for table in ("nodes", "claims", "outputs", "sediments", "events")
        } == counts


def test_leaf_list_lease_expiry_sort_places_publicly_finished_leaves_in_tail(
    tree: TaskTree, root_id: str, clock, db_path
) -> None:
    branch = tree.branch_add(root_id, title="Finished lease priority")
    done_leaf = tree.leaf_add(branch["id"], title="Done leaf")
    dropped_leaf = tree.leaf_add(branch["id"], title="Dropped leaf")
    free_leaf = tree.leaf_add(branch["id"], title="Free leaf")
    active_leaf = tree.leaf_add(branch["id"], title="Active leaf")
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

    priority = tree.leaf_list(sort="lease_expires_asc")
    assert _ids(priority) == [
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
    assert by_id[done_leaf["id"]]["active_claim"] is None
    assert by_id[dropped_leaf["id"]]["active_claim"] is None
    assert by_id[free_leaf["id"]]["active_claim"] is None
    assert by_id[active_leaf["id"]]["active_claim"] is not None
    assert _ids(tree.leaf_list(status="done", sort="lease_expires_asc")) == [done_leaf["id"]]
    assert _ids(tree.leaf_list(status="dropped", sort="lease_expires_asc")) == [dropped_leaf["id"]]
    assert _ids(tree.leaf_list(unclaimed=True, sort="lease_expires_asc")) == [
        done_leaf["id"],
        dropped_leaf["id"],
        free_leaf["id"],
    ]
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


def test_leaf_list_status_counts_cover_filtered_matches_across_views(
    tree: TaskTree, root_id: str, clock, db_path
) -> None:
    status_keys = ("open", "in_progress", "blocked", "done", "dropped")
    branch = tree.branch_add(root_id, title="Counted queue")
    nested = tree.branch_add(branch["id"], title="Counted nested queue")
    idle = tree.leaf_add(branch["id"], title="Idle")
    active = tree.leaf_add(nested["id"], title="Active")
    tree.leaf_claim(active["id"], lease_seconds=3600)
    blocked = tree.leaf_add(branch["id"], title="Blocked")
    tree.leaf_block(blocked["id"], reason="Waiting for review")
    done = tree.leaf_add(nested["id"], title="Done")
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
    expired = tree.leaf_add(nested["id"], title="Expired")
    tree.leaf_claim(expired["id"], lease_seconds=60)
    archived_branch = tree.branch_add(root_id, title="Archived counts")
    archived = tree.leaf_add(archived_branch["id"], title="Archived idle")
    tree.branch_archive(archived_branch["id"])
    clock.advance(seconds=61)
    later = tree.leaf_add(branch["id"], title="Later idle")
    later_updated = next(
        item["updated_at"] for item in tree.leaf_list()["leaves"] if item["id"] == later["id"]
    )

    with sqlite3.connect(db_path) as conn:
        event_count = conn.execute("SELECT COUNT(*) FROM events").fetchone()[0]

    baseline = tree.leaf_list(limit=1)
    expected_all = {
        "open": 3,
        "in_progress": 1,
        "blocked": 1,
        "done": 1,
        "dropped": 1,
    }
    assert baseline["total_matches"] == 7
    assert list(baseline["status_counts"]) == list(status_keys)
    assert baseline["status_counts"] == expected_all
    assert sum(baseline["status_counts"].values()) == baseline["total_matches"]
    assert all(type(value) is int and value >= 0 for value in baseline["status_counts"].values())

    pages = []
    cursor = None
    while True:
        page = tree.leaf_list(limit=2, cursor=cursor, include_details=bool(pages))
        pages.append(page)
        assert page["status_counts"] == expected_all
        assert page["total_matches"] == 7
        if not page["truncated"]:
            break
        cursor = page["next_cursor"]
        assert cursor is not None
    assert len(pages) == 4
    assert [item["id"] for page in pages for item in page["leaves"]] == [
        idle["id"],
        active["id"],
        blocked["id"],
        done["id"],
        dropped["id"],
        expired["id"],
        later["id"],
    ]
    assert pages[0]["next_cursor"] == tree.leaf_list(limit=2)["next_cursor"]

    for sort in ("created", "updated", "updated_asc", "title", "closed", "closed_asc"):
        assert tree.leaf_list(sort=sort, limit=1)["status_counts"] == expected_all
    assert tree.leaf_list(limit=100, include_details=True)["status_counts"] == expected_all

    def counted(**filters) -> dict[str, int]:
        result = tree.leaf_list(**filters)
        assert sum(result["status_counts"].values()) == result["total_matches"]
        return result["status_counts"]

    zeros = {status: 0 for status in status_keys}
    assert counted(status="open") == {**zeros, "open": 3}
    assert counted(statuses=["blocked", "in_progress", "blocked"]) == {
        **zeros,
        "in_progress": 1,
        "blocked": 1,
    }
    assert counted(claimed_by="owner") == {**zeros, "in_progress": 1}
    assert counted(unclaimed=True) == {
        **zeros,
        "open": 3,
        "blocked": 1,
        "done": 1,
        "dropped": 1,
    }
    assert counted(claimable=True) == {**zeros, "open": 3}
    assert counted(claimable=True, include_archived=True) == {**zeros, "open": 3}
    assert counted(branch_id=nested["id"]) == {
        **zeros,
        "open": 1,
        "in_progress": 1,
        "done": 1,
    }
    assert counted(branch_id=branch["id"]) == expected_all
    assert counted(title_contains="later") == {**zeros, "open": 1}
    assert counted(updated_since=later_updated) == {**zeros, "open": 1}
    assert counted(updated_before=later_updated) == {**expected_all, "open": 2}
    assert counted(include_archived=True) == {**expected_all, "open": 4}
    assert counted(include_archived=True, status="open") == {**zeros, "open": 4}
    assert counted(title_contains="no such title") == zeros
    assert counted(status="dropped", claimable=True) == zeros

    clock.advance(seconds=3600)
    assert counted() == {**zeros, "open": 4, "blocked": 1, "done": 1, "dropped": 1}
    assert counted(claimable=True) == {**zeros, "open": 4}
    assert counted(claimed_by="owner") == zeros
    with sqlite3.connect(db_path) as conn:
        assert conn.execute("SELECT COUNT(*) FROM events").fetchone()[0] == event_count
        assert (
            conn.execute("SELECT COUNT(*) FROM nodes WHERE id = ?", (archived["id"],)).fetchone()[0]
            == 1
        )


def test_leaf_list_include_details_is_an_opt_in_cursor_compatible_projection(
    tree: TaskTree, root_id: str, db_path
) -> None:
    branch = tree.branch_add(root_id, title="Details queue")
    other_branch = tree.branch_add(root_id, title="Unrelated branch")
    archived_parent = tree.branch_add(root_id, title="Archived details")
    rich_brief = "第一行  \n\n  第二行\t结束\n尾行 😀\u2028仍是一行说明"
    rich_criteria = "条件 A  \n  条件 B"
    rich = tree.leaf_add(
        branch["id"],
        title="beta detailed",
        brief=f"\n  {rich_brief}\n",
        done_criteria=f"\n   {rich_criteria}   ",
    )
    sparse = tree.leaf_add(other_branch["id"], title="alpha sparse")
    claim = tree.leaf_claim(sparse["id"])
    archived_leaf = tree.leaf_add(
        archived_parent["id"],
        title="archived detailed",
        brief="归档叶说明",
        done_criteria="归档叶标准",
    )
    tree.branch_archive(archived_parent["id"])
    unicode_leaf = tree.leaf_add(
        branch["id"], title="ärger detailed", brief="\t单行说明\n", done_criteria=None
    )
    expected_persisted = {
        rich["id"]: (rich_brief, rich_criteria),
        sparse["id"]: ("", None),
        unicode_leaf["id"]: ("单行说明", None),
        archived_leaf["id"]: ("归档叶说明", "归档叶标准"),
    }
    for leaf_id, (brief, criteria) in expected_persisted.items():
        stored = tree.node_get(leaf_id, include_archived=True)["node"]
        assert (stored["brief"], stored["done_criteria"]) == (brief, criteria)

    with sqlite3.connect(db_path) as conn:
        event_count = conn.execute("SELECT COUNT(*) FROM events").fetchone()[0]

    default = tree.leaf_list(sort="title")
    detailed = tree.leaf_list(sort="title", include_details=True)
    assert _ids(default) == _ids(detailed) == [sparse["id"], rich["id"], unicode_leaf["id"]]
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
        assert detailed[key] == default[key]
    assert all("brief" not in item and "done_criteria" not in item for item in default["leaves"])
    by_id = {item["id"]: item for item in detailed["leaves"]}
    assert {
        leaf_id: (by_id[leaf_id]["brief"], by_id[leaf_id]["done_criteria"]) for leaf_id in by_id
    } == {
        rich["id"]: expected_persisted[rich["id"]],
        sparse["id"]: expected_persisted[sparse["id"]],
        unicode_leaf["id"]: expected_persisted[unicode_leaf["id"]],
    }
    assert by_id[sparse["id"]]["active_claim"] == {
        "actor": "owner",
        "expires_at": claim["expires_at"],
    }
    serialized = json.dumps(detailed, ensure_ascii=False)
    assert claim["claim_id"] not in serialized
    assert '"fence"' not in serialized

    first_plain = tree.leaf_list(sort="title", limit=2)
    first_detailed = tree.leaf_list(sort="title", limit=2, include_details=True)
    assert _ids(first_detailed) == _ids(first_plain) == [sparse["id"], rich["id"]]
    assert first_detailed["next_cursor"] == first_plain["next_cursor"]
    assert first_detailed["total_matches"] == first_plain["total_matches"] == 3
    assert first_detailed["truncated"] is first_plain["truncated"] is True
    assert "brief" not in first_plain["leaves"][0]
    assert first_detailed["leaves"][0]["brief"] == ""
    assert first_detailed["leaves"][0]["done_criteria"] is None

    second_detailed = tree.leaf_list(
        sort="title", limit=2, cursor=first_plain["next_cursor"], include_details=True
    )
    second_plain = tree.leaf_list(sort="title", limit=2, cursor=first_detailed["next_cursor"])
    assert _ids(second_detailed) == _ids(second_plain) == [unicode_leaf["id"]]
    assert second_detailed["leaves"][0]["brief"] == "单行说明"
    assert second_detailed["leaves"][0]["done_criteria"] is None
    assert "brief" not in second_plain["leaves"][0]
    assert second_plain["truncated"] is False
    assert second_plain["next_cursor"] is None

    filtered = tree.leaf_list(status="in_progress", include_details=True)
    assert _ids(filtered) == [sparse["id"]]
    assert filtered["leaves"][0]["brief"] == ""
    included = tree.leaf_list(include_archived=True, include_details=True)
    included_by_id = {item["id"]: item for item in included["leaves"]}
    assert included_by_id[archived_leaf["id"]]["archived"] is True
    assert included_by_id[archived_leaf["id"]]["brief"] == "归档叶说明"
    assert included_by_id[archived_leaf["id"]]["done_criteria"] == "归档叶标准"

    for invalid_value in ("yes", 1, 0, None, []):
        bad = _expect_error(
            lambda value=invalid_value: tree.leaf_list(include_details=value),
            ErrorCode.INVALID_ARGUMENT,
        )
        assert bad.details == {"field": "include_details"}

    with sqlite3.connect(db_path) as conn:
        assert conn.execute("SELECT COUNT(*) FROM events").fetchone()[0] == event_count


def test_leaf_list_updated_asc_orders_oldest_first_filters_paginates_and_binds_cursor(
    tree: TaskTree, root_id: str, clock, db_path
) -> None:
    first_branch = tree.branch_add(root_id, title="Staleness review queue")
    oldest_open = tree.leaf_add(first_branch["id"], title="Oldest open")
    tie_open = tree.leaf_add(first_branch["id"], title="Same-time open")
    clock.advance(seconds=10)
    claimed_later = tree.leaf_add(first_branch["id"], title="Claimed later")
    clock.advance(seconds=10)
    finished = tree.leaf_add(first_branch["id"], title="Finished between")
    clock.advance(seconds=10)
    done_claim = tree.leaf_claim(finished["id"])
    tree.leaf_finish(
        finished["id"],
        claim_id=done_claim["claim_id"],
        fence=done_claim["fence"],
        outcome="done",
    )
    clock.advance(seconds=10)
    tree.leaf_claim(claimed_later["id"])
    with sqlite3.connect(db_path) as conn:
        event_count = conn.execute("SELECT COUNT(*) FROM events").fetchone()[0]

    ordered = [oldest_open["id"], tie_open["id"], finished["id"], claimed_later["id"]]
    listed = tree.leaf_list(sort="updated_asc")
    assert listed["sort"] == "updated_asc"
    assert _ids(listed) == ordered
    assert listed["total_matches"] == 4
    by_id = {item["id"]: item for item in listed["leaves"]}
    timestamps = [item["updated_at"] for item in listed["leaves"]]
    assert timestamps[0] == timestamps[1] < timestamps[2] < timestamps[3]
    assert by_id[oldest_open["id"]]["effective_status"] == "open"
    assert by_id[claimed_later["id"]]["active_claim"] is not None
    assert by_id[claimed_later["id"]]["effective_status"] == "in_progress"
    assert by_id[finished["id"]]["effective_status"] == "done"
    assert by_id[finished["id"]]["closed_at"] is not None
    assert "claim_id" not in json.dumps(listed)
    assert '"fence"' not in json.dumps(listed)

    # Filtering happens before ascending sort; staleness does not imply unclaimed or open.
    assert _ids(tree.leaf_list(sort="updated_asc", status="open")) == [
        oldest_open["id"],
        tie_open["id"],
    ]
    assert _ids(tree.leaf_list(sort="updated_asc", statuses=["done", "open"])) == [
        oldest_open["id"],
        tie_open["id"],
        finished["id"],
    ]
    assert _ids(tree.leaf_list(sort="updated_asc", unclaimed=True)) == [
        oldest_open["id"],
        tie_open["id"],
        finished["id"],
    ]
    assert _ids(tree.leaf_list(sort="updated_asc", claimed_by="owner")) == [claimed_later["id"]]
    assert _ids(tree.leaf_list(sort="updated_asc", branch_id=first_branch["id"])) == ordered
    assert _ids(tree.leaf_list(sort="updated_asc", title_contains="open")) == [
        oldest_open["id"],
        tie_open["id"],
    ]

    first_page = tree.leaf_list(sort="updated_asc", limit=2)
    assert _ids(first_page) == ordered[:2]
    assert first_page["sort"] == "updated_asc"
    assert first_page["total_matches"] == 4
    assert first_page["truncated"] is True
    second_page = tree.leaf_list(sort="updated_asc", limit=2, cursor=first_page["next_cursor"])
    assert _ids(second_page) == ordered[2:]
    assert second_page["sort"] == "updated_asc"
    assert second_page["truncated"] is False
    assert second_page["next_cursor"] is None

    for other_sort in ("created", "updated", "title", "closed"):
        mismatch = _expect_error(
            lambda selected=other_sort: tree.leaf_list(
                sort=selected, cursor=first_page["next_cursor"]
            ),
            ErrorCode.INVALID_ARGUMENT,
        )
        assert mismatch.details == {"field": "cursor"}
    filtered_mismatch = _expect_error(
        lambda: tree.leaf_list(sort="updated_asc", status="open", cursor=first_page["next_cursor"]),
        ErrorCode.INVALID_ARGUMENT,
    )
    assert filtered_mismatch.details == {"field": "cursor"}
    initial_created = tree.leaf_list(limit=1)
    reverse_mismatch = _expect_error(
        lambda: tree.leaf_list(sort="updated_asc", cursor=initial_created["next_cursor"]),
        ErrorCode.INVALID_ARGUMENT,
    )
    assert reverse_mismatch.details == {"field": "cursor"}
    for invalid_sort in ("UPDATED_ASC", "updated-asc", "oldest", None, True, 1):
        bad = _expect_error(
            lambda value=invalid_sort: tree.leaf_list(sort=value),
            ErrorCode.INVALID_ARGUMENT,
        )
        assert bad.details == {"field": "sort"}

    assert _ids(tree.leaf_list()) == [
        oldest_open["id"],
        tie_open["id"],
        claimed_later["id"],
        finished["id"],
    ]
    assert _ids(tree.leaf_list(sort="updated")) == [
        claimed_later["id"],
        finished["id"],
        oldest_open["id"],
        tie_open["id"],
    ]
    with sqlite3.connect(db_path) as conn:
        assert conn.execute("SELECT COUNT(*) FROM events").fetchone()[0] == event_count


def test_leaf_list_updated_window_is_half_open_combines_paginates_and_binds_cursor(
    tree: TaskTree, root_id: str, clock, db_path
) -> None:
    branch = tree.branch_add(root_id, title="Recent update review")
    old = tree.leaf_add(branch["id"], title="Old open")
    tie = tree.leaf_add(branch["id"], title="Same-time open")
    clock.advance(seconds=10)
    fresh = tree.leaf_add(branch["id"], title="Fresh open")
    clock.advance(seconds=10)
    claimed_later = tree.leaf_add(branch["id"], title="Claimed later")
    clock.advance(seconds=10)
    done = tree.leaf_add(branch["id"], title="Done between")
    done_claim = tree.leaf_claim(done["id"])
    tree.leaf_finish(
        done["id"],
        claim_id=done_claim["claim_id"],
        fence=done_claim["fence"],
        outcome="done",
    )
    clock.advance(seconds=10)
    tree.leaf_claim(claimed_later["id"])
    with sqlite3.connect(db_path) as conn:
        event_count = conn.execute("SELECT COUNT(*) FROM events").fetchone()[0]

    baseline = tree.leaf_list(sort="updated_asc")
    by_id = {item["id"]: item for item in baseline["leaves"]}
    t0 = by_id[old["id"]]["updated_at"]
    t10 = by_id[fresh["id"]]["updated_at"]
    t30 = by_id[done["id"]]["updated_at"]
    t40 = by_id[claimed_later["id"]]["updated_at"]
    assert t0 == by_id[tie["id"]]["updated_at"] < t10 < t30 < t40
    assert baseline["filters"]["updated_since"] is None
    assert baseline["filters"]["updated_before"] is None

    # The same UTC instants written with an explicit +08:00 offset are equivalent.
    since = "2026-01-01T08:00:10+08:00"
    before = "2026-01-01T08:00:30+08:00"
    window = tree.leaf_list(updated_since=since, updated_before=before)
    assert _ids(window) == [fresh["id"]]
    assert window["filters"]["updated_since"] == t10
    assert window["filters"]["updated_before"] == t30
    assert window["filters"]["updated_before"] == "2026-01-01T00:00:30.000Z"

    # Lower bound inclusive, upper bound exclusive; bounds share AND with other filters.
    assert _ids(tree.leaf_list(updated_since=t10, sort="updated_asc")) == [
        fresh["id"],
        done["id"],
        claimed_later["id"],
    ]
    assert _ids(tree.leaf_list(updated_before=t30)) == [old["id"], tie["id"], fresh["id"]]
    # Sub-millisecond input digits are truncated before the inclusive/exclusive comparison.
    assert _ids(tree.leaf_list(updated_since="2026-01-01T00:00:10.0009Z", sort="updated_asc")) == [
        fresh["id"],
        done["id"],
        claimed_later["id"],
    ]
    assert _ids(tree.leaf_list(updated_before="2026-01-01T00:00:30.0009Z")) == [
        old["id"],
        tie["id"],
        fresh["id"],
    ]
    assert _ids(tree.leaf_list(updated_since=t10, updated_before=t30, include_archived=True)) == [
        fresh["id"]
    ]
    assert _ids(tree.leaf_list(updated_since=t10, updated_before=t40)) == [fresh["id"], done["id"]]
    assert _ids(tree.leaf_list(updated_since=t10, updated_before=t40, status="open")) == [
        fresh["id"]
    ]
    assert _ids(tree.leaf_list(updated_since=t10, updated_before=t40, unclaimed=True)) == [
        fresh["id"],
        done["id"],
    ]
    assert _ids(tree.leaf_list(updated_since=t10, updated_before=t40, claimed_by="owner")) == []
    assert _ids(tree.leaf_list(updated_since=t0, updated_before=t30, title_contains="SAME")) == [
        tie["id"]
    ]
    assert _ids(tree.leaf_list(updated_since=t10, updated_before=t40, branch_id=root_id)) == [
        fresh["id"],
        done["id"],
    ]
    assert tree.leaf_list(updated_since=t30, updated_before=t30)["leaves"] == []
    assert tree.leaf_list(updated_since=t30, updated_before=t30)["total_matches"] == 0
    assert tree.leaf_list(updated_since=t10, updated_before=t30, sort="title")["sort"] == "title"
    assert _ids(tree.leaf_list(updated_since=t10, updated_before=t40, sort="closed")) == [
        done["id"],
        fresh["id"],
    ]

    first_page = tree.leaf_list(updated_since=t10, updated_before=t40, sort="updated_asc", limit=1)
    assert _ids(first_page) == [fresh["id"]]
    assert first_page["total_matches"] == 2
    assert first_page["truncated"] is True
    second_page = tree.leaf_list(
        updated_since=since,
        updated_before="2026-01-01T08:00:40+08:00",
        sort="updated_asc",
        limit=1,
        cursor=first_page["next_cursor"],
    )
    assert _ids(second_page) == [done["id"]]
    assert second_page["truncated"] is False
    assert second_page["filters"]["updated_since"] == t10
    cursor = first_page["next_cursor"]
    cursor_filters = {"updated_since": t10, "updated_before": t40, "sort": "updated_asc"}
    for changed in (
        {"updated_since": t0},
        {"updated_since": None},
        {"updated_before": t30},
        {"updated_before": None},
        {"sort": "created"},
    ):
        changed_filters = {**cursor_filters, **changed}
        mismatch = _expect_error(
            lambda values=changed_filters: tree.leaf_list(limit=1, cursor=cursor, **values),
            ErrorCode.INVALID_ARGUMENT,
        )
        assert mismatch.details == {"field": "cursor"}

    reverse = _expect_error(
        lambda: tree.leaf_list(updated_since=t30, updated_before=t10),
        ErrorCode.INVALID_ARGUMENT,
    )
    assert reverse.details == {"field": "updated_before"}
    for field, invalid in (
        ("updated_since", "2026-01-01T00:00:10"),
        ("updated_before", "2026-01-01"),
        ("updated_since", "20260101T000010Z"),
        ("updated_before", "2026-W01-4T00:00:10Z"),
        ("updated_since", "2026-01-01T00:00:10+08:00:00.123456"),
        ("updated_before", "0001-01-01T00:00:00+08:00"),
        ("updated_since", "9999-12-31T23:59:59-08:00"),
        ("updated_since", ""),
        ("updated_before", "2026-01-01T00:00:10Z\nextra"),
        ("updated_since", True),
        ("updated_before", 123),
    ):
        bad = _expect_error(
            lambda name=field, value=invalid: tree.leaf_list(**{name: value}),
            ErrorCode.INVALID_ARGUMENT,
        )
        assert bad.details == {"field": field}

    # Passing lease time changes neither stored node timestamps nor the selected window.
    old_rows = {
        item["id"]: item["updated_at"]
        for item in tree.leaf_list(updated_since=t10, updated_before=t40)["leaves"]
    }
    clock.advance(hours=24)
    after_expiry = tree.leaf_list(updated_since=t10, updated_before=t40)
    assert _ids(after_expiry) == [fresh["id"], done["id"]]
    assert {item["id"]: item["updated_at"] for item in after_expiry["leaves"]} == old_rows
    assert after_expiry["leaves"][1]["effective_status"] == "done"
    with sqlite3.connect(db_path) as conn:
        assert conn.execute("SELECT COUNT(*) FROM events").fetchone()[0] == event_count
        assert (
            conn.execute("SELECT updated_at FROM nodes WHERE id = ?", (fresh["id"],)).fetchone()[0]
            == t10
        )


def test_leaf_list_created_window_is_half_open_combines_paginates_and_binds_cursor(
    tree: TaskTree, root_id: str, clock, db_path
) -> None:
    branch = tree.branch_add(root_id, title="Recently created review")
    old = tree.leaf_add(branch["id"], title="Old open")
    tie = tree.leaf_add(branch["id"], title="SAME-TIME open")
    clock.advance(seconds=10)
    fresh = tree.leaf_add(branch["id"], title="Fresh open")
    clock.advance(seconds=10)
    claimed_later = tree.leaf_add(branch["id"], title="Claimed later")
    clock.advance(seconds=10)
    done = tree.leaf_add(branch["id"], title="Done later")
    clock.advance(seconds=5)
    done_claim = tree.leaf_claim(done["id"])
    tree.leaf_finish(
        done["id"],
        claim_id=done_claim["claim_id"],
        fence=done_claim["fence"],
        outcome="done",
    )
    clock.advance(seconds=5)
    tree.leaf_claim(claimed_later["id"])
    tree.leaf_edit(fresh["id"], revision=fresh["revision"], brief="Edited after creation")
    with sqlite3.connect(db_path) as conn:
        event_count = conn.execute("SELECT COUNT(*) FROM events").fetchone()[0]

    baseline = tree.leaf_list()
    by_id = {item["id"]: item for item in baseline["leaves"]}
    t0 = by_id[old["id"]]["created_at"]
    t10 = by_id[fresh["id"]]["created_at"]
    t20 = by_id[claimed_later["id"]]["created_at"]
    t30 = by_id[done["id"]]["created_at"]
    assert t0 == by_id[tie["id"]]["created_at"] < t10 < t20 < t30
    assert t10 < by_id[fresh["id"]]["updated_at"]
    assert t20 < by_id[claimed_later["id"]]["updated_at"]
    assert t30 < by_id[done["id"]]["updated_at"]
    assert baseline["filters"]["created_since"] is None
    assert baseline["filters"]["created_before"] is None

    # Explicit +08:00 spellings select the same half-open UTC creation window.
    since = "2026-01-01T08:00:10+08:00"
    before = "2026-01-01T08:00:20+08:00"
    window = tree.leaf_list(created_since=since, created_before=before)
    assert _ids(window) == [fresh["id"]]
    assert window["filters"]["created_since"] == t10
    assert window["filters"]["created_before"] == t20
    assert window["filters"]["created_before"] == "2026-01-01T00:00:20.000Z"

    # Lower bound inclusive, upper bound exclusive; bounds AND with other filters.
    assert _ids(tree.leaf_list(created_since=t10)) == [
        fresh["id"],
        claimed_later["id"],
        done["id"],
    ]
    assert _ids(tree.leaf_list(created_before=t30)) == [
        old["id"],
        tie["id"],
        fresh["id"],
        claimed_later["id"],
    ]
    assert _ids(tree.leaf_list(created_since="2026-01-01T00:00:10.0009Z")) == [
        fresh["id"],
        claimed_later["id"],
        done["id"],
    ]
    assert _ids(tree.leaf_list(created_before="2026-01-01T00:00:30.0009Z")) == [
        old["id"],
        tie["id"],
        fresh["id"],
        claimed_later["id"],
    ]
    assert _ids(tree.leaf_list(created_since=t10, created_before="2026-01-02T00:00:00Z")) == [
        fresh["id"],
        claimed_later["id"],
        done["id"],
    ]
    assert _ids(
        tree.leaf_list(created_since=t10, created_before="2026-01-02T00:00:00Z", status="open")
    ) == [fresh["id"]]
    assert _ids(
        tree.leaf_list(created_since=t10, created_before="2026-01-02T00:00:00Z", unclaimed=True)
    ) == [
        fresh["id"],
        done["id"],
    ]
    assert _ids(
        tree.leaf_list(created_since=t10, created_before="2026-01-02T00:00:00Z", claimed_by="owner")
    ) == [claimed_later["id"]]
    assert _ids(
        tree.leaf_list(created_since=t0, created_before=t30, title_contains="same-time")
    ) == [tie["id"]]
    assert _ids(
        tree.leaf_list(created_since=t10, created_before="2026-01-02T00:00:00Z", branch_id=root_id)
    ) == [
        fresh["id"],
        claimed_later["id"],
        done["id"],
    ]
    equal = tree.leaf_list(created_since=t30, created_before=t30)
    assert equal["leaves"] == []
    assert equal["total_matches"] == 0
    assert equal["status_counts"] == {
        status: 0 for status in ("open", "in_progress", "blocked", "done", "dropped")
    }
    assert _ids(
        tree.leaf_list(created_since=t10, created_before="2026-01-02T00:00:00Z", sort="updated_asc")
    ) == [
        done["id"],
        fresh["id"],
        claimed_later["id"],
    ]

    first_page = tree.leaf_list(created_since=t10, created_before="2026-01-02T00:00:00Z", limit=1)
    assert _ids(first_page) == [fresh["id"]]
    assert first_page["total_matches"] == 3
    assert first_page["status_counts"]["done"] == 1
    assert first_page["truncated"] is True
    second_page = tree.leaf_list(
        created_since=since,
        created_before="2026-01-02T08:00:00+08:00",
        limit=2,
        cursor=first_page["next_cursor"],
    )
    assert _ids(second_page) == [claimed_later["id"], done["id"]]
    assert second_page["total_matches"] == 3
    assert second_page["truncated"] is False
    cursor = first_page["next_cursor"]
    cursor_filters = {
        "created_since": t10,
        "created_before": "2026-01-02T00:00:00Z",
        "limit": 1,
    }
    for changed in (
        {"created_since": t0},
        {"created_since": None},
        {"created_before": t30},
        {"created_before": None},
        {"sort": "title"},
    ):
        changed_filters = {**cursor_filters, **changed}
        mismatch = _expect_error(
            lambda values=changed_filters: tree.leaf_list(cursor=cursor, **values),
            ErrorCode.INVALID_ARGUMENT,
        )
        assert mismatch.details == {"field": "cursor"}

    reverse = _expect_error(
        lambda: tree.leaf_list(created_since=t30, created_before=t10),
        ErrorCode.INVALID_ARGUMENT,
    )
    assert reverse.details == {"field": "created_before"}
    for field, invalid in (
        ("created_since", "2026-01-01T00:00:10"),
        ("created_before", "2026-01-01"),
        ("created_since", "20260101T000010Z"),
        ("created_before", "2026-W01-4T00:00:10Z"),
        ("created_since", "2026-01-01T00:00:10+08:00:00.123456"),
        ("created_before", "0001-01-01T00:00:00+08:00"),
        ("created_since", "9999-12-31T23:59:59-08:00"),
        ("created_since", ""),
        ("created_before", "2026-01-01T00:00:10Z\nextra"),
        ("created_since", True),
        ("created_before", 123),
    ):
        bad = _expect_error(
            lambda name=field, value=invalid: tree.leaf_list(**{name: value}),
            ErrorCode.INVALID_ARGUMENT,
        )
        assert bad.details == {"field": field}

    # Later claim/read clocks change neither stored creation times nor the window.
    old_rows = {
        item["id"]: item["created_at"]
        for item in tree.leaf_list(created_since=t10, created_before="2026-01-02T00:00:00Z")[
            "leaves"
        ]
    }
    clock.advance(hours=24)
    after_expiry = tree.leaf_list(created_since=t10, created_before="2026-01-02T00:00:00Z")
    assert _ids(after_expiry) == [fresh["id"], claimed_later["id"], done["id"]]
    assert {item["id"]: item["created_at"] for item in after_expiry["leaves"]} == old_rows
    assert after_expiry["leaves"][1]["effective_status"] == "open"
    with sqlite3.connect(db_path) as conn:
        assert conn.execute("SELECT COUNT(*) FROM events").fetchone()[0] == event_count
        assert dict(conn.execute("SELECT id, created_at FROM nodes").fetchall()) == {
            root_id: t0,
            branch["id"]: t0,
            old["id"]: t0,
            tie["id"]: t0,
            fresh["id"]: t10,
            claimed_later["id"]: t20,
            done["id"]: t30,
        }


def test_leaf_list_archive_visibility_and_branch_scope(tree: TaskTree, root_id: str) -> None:
    branch = tree.branch_add(root_id, title="Archived parent")
    nested = tree.branch_add(branch["id"], title="Archived nested")
    nested_leaf = tree.leaf_add(nested["id"], title="Nested archived leaf")
    direct_leaf = tree.leaf_add(branch["id"], title="Direct archived leaf")
    visible_leaf = tree.leaf_add(root_id, title="Visible leaf")

    tree.branch_archive(nested["id"])
    tree.branch_archive(branch["id"])

    default_view = tree.leaf_list()
    assert _ids(default_view) == [visible_leaf["id"]]
    assert default_view["total_matches"] == 1
    full_view = tree.leaf_list(include_archived=True)
    assert _ids(full_view) == [nested_leaf["id"], direct_leaf["id"], visible_leaf["id"]]
    full_by_id = {item["id"]: item for item in full_view["leaves"]}
    assert full_by_id[nested_leaf["id"]]["archived"] is True
    assert full_by_id[direct_leaf["id"]]["archived"] is True
    assert full_by_id[visible_leaf["id"]]["archived"] is False
    assert full_view["filters"]["include_archived"] is True
    assert full_view["total_matches"] == 3

    _expect_error(
        lambda: tree.leaf_list(branch_id=branch["id"]),
        ErrorCode.ARCHIVED,
    )
    _expect_error(
        lambda: tree.leaf_list(branch_id=nested["id"]),
        ErrorCode.ARCHIVED,
    )
    nested_with_archive = tree.leaf_list(branch_id=nested["id"], include_archived=True)
    assert _ids(nested_with_archive) == [nested_leaf["id"]]
    assert nested_with_archive["leaves"][0]["archived"] is True

    tree.branch_restore(nested["id"])
    still_hidden = tree.leaf_list()
    assert _ids(still_hidden) == [visible_leaf["id"]]
    still_scoped = tree.leaf_list(branch_id=nested["id"], include_archived=True)
    assert _ids(still_scoped) == [nested_leaf["id"]]
    assert still_scoped["leaves"][0]["archived"] is True

    tree.branch_restore(branch["id"])
    restored = tree.leaf_list(branch_id=branch["id"])
    assert _ids(restored) == [nested_leaf["id"], direct_leaf["id"]]
    assert all(item["archived"] is False for item in restored["leaves"])


def test_leaf_list_stable_pagination(tree: TaskTree, root_id: str) -> None:
    first_branch = tree.branch_add(root_id, title="First branch")
    second_branch = tree.branch_add(root_id, title="Second branch")
    expected: list[str] = []
    for index in range(5):
        parent = first_branch if index % 2 == 0 else second_branch
        expected.append(tree.leaf_add(parent["id"], title=f"Leaf {index}")["id"])

    first_page = tree.leaf_list(limit=2)
    assert _ids(first_page) == expected[:2]
    assert first_page["total_matches"] == 5
    assert first_page["limit"] == 2
    assert first_page["truncated"] is True
    assert first_page["next_cursor"]
    second_page = tree.leaf_list(limit=2, cursor=first_page["next_cursor"])
    assert _ids(second_page) == expected[2:4]
    assert second_page["total_matches"] == 5
    assert second_page["truncated"] is True
    assert second_page["next_cursor"]
    third_page = tree.leaf_list(limit=2, cursor=second_page["next_cursor"])
    assert _ids(third_page) == expected[4:]
    assert third_page["total_matches"] == 5
    assert third_page["truncated"] is False
    assert third_page["next_cursor"] is None
    assert tree.leaf_list(limit=2) == first_page

    scoped_first = tree.leaf_list(branch_id=second_branch["id"], limit=1)
    assert _ids(scoped_first) == [expected[1]]
    assert scoped_first["total_matches"] == 2
    scoped_second = tree.leaf_list(
        branch_id=second_branch["id"],
        limit=1,
        cursor=scoped_first["next_cursor"],
    )
    assert _ids(scoped_second) == [expected[3]]
    assert scoped_second["truncated"] is False


def test_leaf_list_updated_sort_filters_then_paginates_and_binds_cursor(
    tree: TaskTree, root_id: str, clock, db_path
) -> None:
    branch = tree.branch_add(root_id, title="Queue ordering")
    first = tree.leaf_add(branch["id"], title="First created")
    second = tree.leaf_add(branch["id"], title="Second created")
    clock.advance(seconds=10)
    third = tree.leaf_add(branch["id"], title="Third created")
    fourth = tree.leaf_add(branch["id"], title="Fourth created")
    clock.advance(seconds=10)
    tree.leaf_claim(first["id"])
    tree.leaf_block(third["id"], reason="Waiting for review")

    with sqlite3.connect(db_path) as conn:
        event_count = conn.execute("SELECT COUNT(*) FROM events").fetchone()[0]

    created = tree.leaf_list()
    assert created["sort"] == "created"
    assert _ids(created) == [first["id"], second["id"], third["id"], fourth["id"]]
    assert _ids(tree.leaf_list(sort="created")) == _ids(created)

    updated = tree.leaf_list(sort="updated")
    assert updated["sort"] == "updated"
    assert _ids(updated) == [first["id"], third["id"], fourth["id"], second["id"]]
    assert updated["total_matches"] == 4
    timestamps = [item["updated_at"] for item in updated["leaves"]]
    assert timestamps[0] == timestamps[1]
    assert timestamps[1] > timestamps[2] > timestamps[3]

    filtered = tree.leaf_list(
        statuses=["blocked", "open"],
        sort="updated",
        limit=2,
    )
    assert filtered["sort"] == "updated"
    assert _ids(filtered) == [third["id"], fourth["id"]]
    assert filtered["total_matches"] == 3
    assert filtered["truncated"] is True
    assert filtered["next_cursor"]
    resumed = tree.leaf_list(
        statuses=["open", "blocked"],
        sort="updated",
        limit=2,
        cursor=filtered["next_cursor"],
    )
    assert resumed["sort"] == "updated"
    assert _ids(resumed) == [second["id"]]
    assert resumed["total_matches"] == 3
    assert resumed["truncated"] is False
    assert resumed["next_cursor"] is None

    with pytest.raises(TaskTreeError) as mismatch:
        tree.leaf_list(
            statuses=["open", "blocked"],
            sort="created",
            limit=2,
            cursor=filtered["next_cursor"],
        )
    assert mismatch.value.code == ErrorCode.INVALID_ARGUMENT
    assert mismatch.value.details == {"field": "cursor"}
    _expect_error(
        lambda: tree.leaf_list(
            statuses=["open", "blocked"],
            limit=2,
            cursor=filtered["next_cursor"],
        ),
        ErrorCode.INVALID_ARGUMENT,
    )

    legacy_context = {
        "statuses": ["open", "blocked"],
        "claimed_by": None,
        "branch_id": None,
        "include_archived": False,
    }
    legacy_payload = {"offset": 2, "scope": "leaf_list", "context": legacy_context}
    legacy_cursor = (
        base64.urlsafe_b64encode(
            json.dumps(legacy_payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
        )
        .decode("ascii")
        .rstrip("=")
    )
    legacy_error = _expect_error(
        lambda: tree.leaf_list(
            statuses=["open", "blocked"],
            limit=2,
            cursor=legacy_cursor,
        ),
        ErrorCode.INVALID_ARGUMENT,
    )
    assert legacy_error.details == {"field": "cursor"}

    for invalid_sort in ("", "newest", "UPDATED", "Updated", None, True, 1):
        _expect_error(
            lambda invalid_sort=invalid_sort: tree.leaf_list(sort=invalid_sort),
            ErrorCode.INVALID_ARGUMENT,
        )

    with sqlite3.connect(db_path) as conn:
        assert conn.execute("SELECT COUNT(*) FROM events").fetchone()[0] == event_count


def test_leaf_list_updated_sort_uses_own_time_and_keeps_terminal_fields(
    tree: TaskTree, root_id: str, clock
) -> None:
    branch = tree.branch_add(root_id, title="Branch activity")
    older = tree.leaf_add(branch["id"], title="Older open leaf")
    clock.advance(seconds=10)
    newer = tree.leaf_add(branch["id"], title="Newer leaf")
    clock.advance(seconds=10)

    done_claim = tree.leaf_claim(newer["id"])
    finished = tree.leaf_finish(
        newer["id"],
        claim_id=done_claim["claim_id"],
        fence=done_claim["fence"],
        outcome="done",
    )
    dropped = tree.leaf_add(branch["id"], title="Dropped leaf")
    dropped_claim = tree.leaf_claim(dropped["id"])
    tree.leaf_finish(
        dropped["id"],
        claim_id=dropped_claim["claim_id"],
        fence=dropped_claim["fence"],
        outcome="dropped",
    )

    clock.advance(seconds=30)
    tree.doc_create(branch["id"], title="Later branch material", content="Branch-only activity")
    overview = tree.tree_overview(branch_id=branch["id"], max_depth=3)
    branch_activity = next(node for node in overview["nodes"] if node["id"] == branch["id"])
    assert branch_activity["last_activity_at"] > finished["closed_at"]

    updated = tree.leaf_list(sort="updated")
    assert updated["sort"] == "updated"
    assert _ids(updated) == [newer["id"], dropped["id"], older["id"]]
    by_id = {item["id"]: item for item in updated["leaves"]}
    assert by_id[newer["id"]]["effective_status"] == "done"
    assert by_id[newer["id"]]["closed_at"] == finished["closed_at"]
    assert by_id[dropped["id"]]["effective_status"] == "dropped"
    assert by_id[dropped["id"]]["closed_at"] is not None
    assert by_id[older["id"]]["effective_status"] == "open"
    assert by_id[older["id"]]["closed_at"] is None
    assert [item["updated_at"] for item in updated["leaves"]] == [
        by_id[newer["id"]]["updated_at"],
        by_id[dropped["id"]]["updated_at"],
        by_id[older["id"]]["updated_at"],
    ]
    assert updated["leaves"][0]["updated_at"] == updated["leaves"][1]["updated_at"]
    assert updated["leaves"][1]["updated_at"] > updated["leaves"][2]["updated_at"]


def test_leaf_list_updated_sort_spans_different_parents_and_branch_filter(
    tree: TaskTree, root_id: str, clock
) -> None:
    left = tree.branch_add(root_id, title="Left branch")
    right = tree.branch_add(root_id, title="Right branch")
    left_old = tree.leaf_add(left["id"], title="Left old")
    right_new = tree.leaf_add(right["id"], title="Right updated later")
    clock.advance(seconds=10)
    left_late = tree.leaf_add(left["id"], title="Left updated later")
    right_later = tree.leaf_add(right["id"], title="Right created later")
    clock.advance(seconds=10)
    tree.leaf_block(right_new["id"], reason="Waiting for review")
    tree.leaf_claim(left_late["id"])

    updated = tree.leaf_list(sort="updated")
    assert _ids(updated) == [
        right_new["id"],
        left_late["id"],
        right_later["id"],
        left_old["id"],
    ]
    timestamps = [item["updated_at"] for item in updated["leaves"]]
    assert timestamps[0] == timestamps[1] > timestamps[2] > timestamps[3]

    filtered = tree.leaf_list(branch_id=left["id"], sort="updated")
    assert _ids(filtered) == [left_late["id"], left_old["id"]]
    claimed = tree.leaf_list(claimed_by="owner", sort="updated")
    assert _ids(claimed) == [left_late["id"]]


def test_leaf_list_closed_sort_uses_finish_time_then_creation_order(
    tree: TaskTree, root_id: str, clock, db_path
) -> None:
    branch = tree.branch_add(root_id, title="Completed queue")
    early_open = tree.leaf_add(branch["id"], title="Open since the beginning")
    old_done = tree.leaf_add(branch["id"], title="Finished first")
    tie_first = tree.leaf_add(branch["id"], title="Tie created first")
    clock.advance(seconds=10)
    tie_second = tree.leaf_add(branch["id"], title="Tie created second")
    latest_done = tree.leaf_add(branch["id"], title="Finished latest")
    reopened_leaf = tree.leaf_add(branch["id"], title="Finished then reopened")

    clock.advance(seconds=10)
    old_claim = tree.leaf_claim(old_done["id"])
    tree.leaf_finish(
        old_done["id"],
        claim_id=old_claim["claim_id"],
        fence=old_claim["fence"],
        outcome="done",
    )

    clock.advance(seconds=10)
    for leaf, outcome in ((tie_second, "dropped"), (tie_first, "done")):
        claim = tree.leaf_claim(leaf["id"])
        tree.leaf_finish(
            leaf["id"],
            claim_id=claim["claim_id"],
            fence=claim["fence"],
            outcome=outcome,
        )

    clock.advance(seconds=10)
    latest_claim = tree.leaf_claim(latest_done["id"])
    tree.leaf_finish(
        latest_done["id"],
        claim_id=latest_claim["claim_id"],
        fence=latest_claim["fence"],
        outcome="done",
    )
    reopened_claim = tree.leaf_claim(reopened_leaf["id"])
    tree.leaf_finish(
        reopened_leaf["id"],
        claim_id=reopened_claim["claim_id"],
        fence=reopened_claim["fence"],
        outcome="dropped",
    )
    tree.leaf_reopen(reopened_leaf["id"])

    with sqlite3.connect(db_path) as conn:
        event_count = conn.execute("SELECT COUNT(*) FROM events").fetchone()[0]

    closed = tree.leaf_list(sort="closed")
    assert closed["sort"] == "closed"
    assert _ids(closed) == [
        latest_done["id"],
        tie_first["id"],
        tie_second["id"],
        old_done["id"],
        early_open["id"],
        reopened_leaf["id"],
    ]
    assert closed["total_matches"] == 6
    by_id = {item["id"]: item for item in closed["leaves"]}
    assert by_id[latest_done["id"]]["closed_at"] > by_id[tie_first["id"]]["closed_at"]
    assert by_id[tie_first["id"]]["closed_at"] == by_id[tie_second["id"]]["closed_at"]
    assert by_id[tie_second["id"]]["closed_at"] > by_id[old_done["id"]]["closed_at"]
    assert by_id[tie_second["id"]]["effective_status"] == "dropped"
    assert by_id[old_done["id"]]["effective_status"] == "done"
    assert by_id[early_open["id"]]["closed_at"] is None
    assert by_id[reopened_leaf["id"]]["closed_at"] is None
    assert by_id[reopened_leaf["id"]]["effective_status"] == "open"

    assert _ids(tree.leaf_list()) == [
        early_open["id"],
        old_done["id"],
        tie_first["id"],
        tie_second["id"],
        latest_done["id"],
        reopened_leaf["id"],
    ]
    assert _ids(tree.leaf_list(sort="updated")) == [
        latest_done["id"],
        reopened_leaf["id"],
        tie_first["id"],
        tie_second["id"],
        old_done["id"],
        early_open["id"],
    ]

    first_page = tree.leaf_list(
        statuses=["done", "dropped"],
        sort="closed",
        limit=2,
    )
    assert first_page["sort"] == "closed"
    assert _ids(first_page) == [latest_done["id"], tie_first["id"]]
    assert first_page["total_matches"] == 4
    assert first_page["truncated"] is True
    assert first_page["next_cursor"]
    resumed = tree.leaf_list(
        statuses=["dropped", "done"],
        sort="closed",
        limit=3,
        cursor=first_page["next_cursor"],
    )
    assert resumed["sort"] == "closed"
    assert _ids(resumed) == [tie_second["id"], old_done["id"]]
    assert resumed["total_matches"] == 4
    assert resumed["truncated"] is False
    assert resumed["next_cursor"] is None

    mismatch = _expect_error(
        lambda: tree.leaf_list(
            statuses=["done", "dropped"],
            sort="updated",
            limit=2,
            cursor=first_page["next_cursor"],
        ),
        ErrorCode.INVALID_ARGUMENT,
    )
    assert mismatch.details == {"field": "cursor"}
    with sqlite3.connect(db_path) as conn:
        assert conn.execute("SELECT COUNT(*) FROM events").fetchone()[0] == event_count

    other_branch = tree.branch_add(root_id, title="Another completed queue")
    other_open = tree.leaf_add(other_branch["id"], title="Ready in another branch")
    other_done = tree.leaf_add(other_branch["id"], title="Finished in another branch")
    clock.advance(seconds=10)
    other_done_claim = tree.leaf_claim(other_done["id"])
    tree.leaf_finish(
        other_done["id"],
        claim_id=other_done_claim["claim_id"],
        fence=other_done_claim["fence"],
        outcome="done",
    )

    across_parents = tree.leaf_list(sort="closed")
    assert _ids(across_parents) == [
        other_done["id"],
        latest_done["id"],
        tie_first["id"],
        tie_second["id"],
        old_done["id"],
        early_open["id"],
        reopened_leaf["id"],
        other_open["id"],
    ]
    assert across_parents["total_matches"] == 8
    scoped = tree.leaf_list(branch_id=branch["id"], sort="closed")
    assert _ids(scoped) == [
        latest_done["id"],
        tie_first["id"],
        tie_second["id"],
        old_done["id"],
        early_open["id"],
        reopened_leaf["id"],
    ]
    wide_page = tree.leaf_list(sort="closed", limit=2)
    assert _ids(wide_page) == [other_done["id"], latest_done["id"]]
    wider_resumed = tree.leaf_list(
        sort="closed",
        limit=3,
        cursor=wide_page["next_cursor"],
    )
    assert _ids(wider_resumed) == [tie_first["id"], tie_second["id"], old_done["id"]]
    assert wider_resumed["total_matches"] == 8

    tree.leaf_claim(other_open["id"])
    claimed_only = tree.leaf_list(claimed_by="owner", sort="closed")
    assert _ids(claimed_only) == [other_open["id"]]
    assert claimed_only["leaves"][0]["closed_at"] is None
    assert claimed_only["leaves"][0]["effective_status"] == "in_progress"

    for invalid in ("CLOSED", "Closed", "finished", ""):
        invalid_sort = _expect_error(
            lambda value=invalid: tree.leaf_list(sort=value),
            ErrorCode.INVALID_ARGUMENT,
        )
        assert invalid_sort.details == {"field": "sort"}

    legacy_payload = {
        "offset": 2,
        "scope": "leaf_list",
        "context": {
            "statuses": ["done", "dropped"],
            "claimed_by": None,
            "branch_id": None,
            "include_archived": False,
        },
    }
    legacy_cursor = (
        base64.urlsafe_b64encode(
            json.dumps(legacy_payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
        )
        .decode("ascii")
        .rstrip("=")
    )
    legacy_closed = _expect_error(
        lambda: tree.leaf_list(
            statuses=["done", "dropped"],
            sort="closed",
            limit=2,
            cursor=legacy_cursor,
        ),
        ErrorCode.INVALID_ARGUMENT,
    )
    assert legacy_closed.details == {"field": "cursor"}


def test_leaf_list_closed_window_tracks_current_finish_bounds_filters_and_cursor(
    tree: TaskTree, root_id: str, clock, db_path
) -> None:
    review = tree.branch_add(root_id, title="Closed review")
    other = tree.branch_add(root_id, title="Other work")
    archived_branch = tree.branch_add(root_id, title="Archived delivery")
    first_done = tree.leaf_add(review["id"], title="First delivery")
    tie_done = tree.leaf_add(review["id"], title="TIE done")
    tie_dropped = tree.leaf_add(review["id"], title="TIE dropped")
    repeated = tree.leaf_add(review["id"], title="Finished again later")
    late_done = tree.leaf_add(review["id"], title="Late delivery")
    open_leaf = tree.leaf_add(review["id"], title="Open without a finish")
    active_leaf = tree.leaf_add(review["id"], title="Active without a finish")
    tree.leaf_claim(active_leaf["id"])
    blocked_leaf = tree.leaf_add(review["id"], title="Blocked without a finish")
    tree.leaf_block(blocked_leaf["id"], reason="Waiting")
    reopened_leaf = tree.leaf_add(review["id"], title="Finished then reopened")
    archived_leaf = tree.leaf_add(archived_branch["id"], title="Archived finished leaf")
    other_done = tree.leaf_add(other["id"], title="Finished elsewhere")
    promoted = tree.leaf_add(other["id"], title="Finished then promoted")

    def finish(leaf: dict, outcome: str = "done") -> dict:
        claim = tree.leaf_claim(leaf["id"])
        return tree.leaf_finish(
            leaf["id"],
            claim_id=claim["claim_id"],
            fence=claim["fence"],
            outcome=outcome,
        )

    clock.advance(seconds=10)
    c10 = finish(first_done)["closed_at"]
    clock.advance(seconds=10)
    c20 = finish(tie_done)["closed_at"]
    assert finish(tie_dropped, "dropped")["closed_at"] == c20
    assert finish(repeated)["closed_at"] == c20
    clock.advance(seconds=10)
    tree.leaf_reopen(repeated["id"])
    c30 = finish(late_done)["closed_at"]
    assert finish(other_done)["closed_at"] == c30
    clock.advance(seconds=10)
    c40 = finish(reopened_leaf)["closed_at"]
    tree.leaf_reopen(reopened_leaf["id"])
    clock.advance(seconds=10)
    c50 = finish(repeated)["closed_at"]
    clock.advance(seconds=5)
    c55 = finish(promoted, "dropped")["closed_at"]
    assert tree.leaf_promote(promoted["id"])["kind"] == "branch"
    clock.advance(seconds=5)
    c60 = finish(archived_leaf)["closed_at"]
    tree.branch_archive(archived_branch["id"])
    c70 = "2026-01-01T00:01:10.000Z"
    assert c10 == "2026-01-01T00:00:10.000Z"
    assert c10 < c20 < c30 < c40 < c50 < c55 < c60 < c70

    with sqlite3.connect(db_path) as conn:
        events_before = conn.execute("SELECT COUNT(*) FROM events").fetchone()[0]
        rows_before = conn.execute(
            "SELECT id, updated_at, revision, archived_at FROM nodes ORDER BY id"
        ).fetchall()

    zeros = {status: 0 for status in ("open", "in_progress", "blocked", "done", "dropped")}
    baseline = tree.leaf_list()
    assert baseline["filters"]["closed_since"] is None
    assert baseline["filters"]["closed_before"] is None
    assert baseline["total_matches"] == 10
    assert baseline["status_counts"] == {
        **zeros,
        "open": 2,
        "in_progress": 1,
        "blocked": 1,
        "done": 5,
        "dropped": 1,
    }
    assert promoted["id"] not in _ids(baseline)
    assert archived_leaf["id"] not in _ids(baseline)
    assert "claim_id" not in json.dumps(baseline)

    # A lower-only or upper-only bound still excludes every leaf without a current finish.
    upper_only = tree.leaf_list(closed_before=c20)
    assert _ids(upper_only) == [first_done["id"]]
    assert upper_only["filters"]["closed_before"] == c20
    assert upper_only["filters"]["closed_since"] is None
    assert _ids(tree.leaf_list(closed_since=c30)) == [
        repeated["id"],
        late_done["id"],
        other_done["id"],
    ]

    # The window is [lower, upper): exact ties, reopened leaves and older finish events
    # never broaden it. Only currently effective terminal finish times are compared.
    ties = tree.leaf_list(closed_since=c20, closed_before=c30)
    assert _ids(ties) == [tie_done["id"], tie_dropped["id"]]
    assert ties["total_matches"] == 2
    assert ties["status_counts"] == {**zeros, "done": 1, "dropped": 1}
    assert ties["filters"]["closed_since"] == c20
    assert ties["filters"]["closed_before"] == c30
    assert _ids(tree.leaf_list(closed_since=c30, closed_before=c50)) == [
        late_done["id"],
        other_done["id"],
    ]
    assert _ids(tree.leaf_list(closed_since=c50, closed_before=c60)) == [repeated["id"]]
    assert _ids(tree.leaf_list(closed_before=c60)) == [
        first_done["id"],
        tie_done["id"],
        tie_dropped["id"],
        repeated["id"],
        late_done["id"],
        other_done["id"],
    ]
    assert reopened_leaf["id"] not in _ids(tree.leaf_list(sort="closed", closed_before=c60))

    # Explicit offsets normalize to UTC; sub-millisecond digits truncate before both bounds.
    offset_window = tree.leaf_list(
        closed_since="2026-01-01T08:00:20+08:00",
        closed_before="2026-01-01T08:00:50+08:00",
    )
    assert _ids(offset_window) == [
        tie_done["id"],
        tie_dropped["id"],
        late_done["id"],
        other_done["id"],
    ]
    assert offset_window["filters"]["closed_since"] == c20
    assert offset_window["filters"]["closed_before"] == c50
    truncated = tree.leaf_list(
        closed_since="2026-01-01T00:00:10.0009Z",
        closed_before="2026-01-01T00:00:20.0009Z",
    )
    assert _ids(truncated) == [first_done["id"]]
    assert truncated["filters"]["closed_since"] == c10
    assert truncated["filters"]["closed_before"] == c20
    assert _ids(tree.leaf_list(closed_before="2026-01-01T00:00:10.0009Z")) == []

    # Archived leaves need the existing opt-in even when their finish is in the window.
    assert _ids(tree.leaf_list(closed_since=c60)) == []
    archived = tree.leaf_list(
        closed_since=c60,
        closed_before="2026-01-01T00:01:00.001Z",
        include_archived=True,
    )
    assert _ids(archived) == [archived_leaf["id"]]
    assert archived["leaves"][0]["archived"] is True
    assert archived["leaves"][0]["closed_at"] == c60
    assert _ids(tree.leaf_list(closed_before=c60, include_archived=True)) == _ids(
        tree.leaf_list(closed_before=c60)
    )
    assert _ids(tree.leaf_list(closed_since=c30, include_archived=True)) == [
        repeated["id"],
        late_done["id"],
        archived_leaf["id"],
        other_done["id"],
    ]

    # Completion bounds AND-combine with every existing queue filter.
    assert _ids(tree.leaf_list(closed_since=c20, closed_before=c30, status="done")) == [
        tie_done["id"]
    ]
    assert _ids(
        tree.leaf_list(closed_since=c20, closed_before=c30, statuses=["dropped", "done"])
    ) == [tie_done["id"], tie_dropped["id"]]
    assert _ids(tree.leaf_list(closed_since=c20, closed_before=c30, unclaimed=True)) == [
        tie_done["id"],
        tie_dropped["id"],
    ]
    assert _ids(tree.leaf_list(closed_before=c60, claimed_by="owner")) == []
    assert _ids(tree.leaf_list(closed_before=c60, claimable=True)) == []
    assert _ids(tree.leaf_list(closed_since=c20, closed_before=c30, title_contains="tie")) == [
        tie_done["id"],
        tie_dropped["id"],
    ]
    assert _ids(tree.leaf_list(closed_since=c30, closed_before=c50, branch_id=review["id"])) == [
        late_done["id"]
    ]
    assert _ids(tree.leaf_list(closed_since=c10, closed_before=c60, updated_since=c20)) == [
        tie_done["id"],
        tie_dropped["id"],
        repeated["id"],
        late_done["id"],
        other_done["id"],
    ]
    assert _ids(tree.leaf_list(closed_since=c10, closed_before=c60, updated_before=c20)) == [
        first_done["id"]
    ]

    # Pagination uses the filtered set before slicing; counts cover every match, not the page.
    first_page = tree.leaf_list(closed_since=c10, closed_before=c60, limit=2)
    assert _ids(first_page) == [first_done["id"], tie_done["id"]]
    assert first_page["total_matches"] == 6
    assert first_page["status_counts"] == {**zeros, "done": 5, "dropped": 1}
    assert first_page["truncated"] is True
    cursor = first_page["next_cursor"]
    assert cursor
    second_page = tree.leaf_list(
        closed_since="2026-01-01T08:00:10+08:00",
        closed_before="2026-01-01T08:01:00+08:00",
        limit=3,
        cursor=cursor,
    )
    assert _ids(second_page) == [tie_dropped["id"], repeated["id"], late_done["id"]]
    assert second_page["total_matches"] == 6
    assert second_page["truncated"] is True
    assert second_page["filters"]["closed_before"] == c60
    third_page = tree.leaf_list(
        closed_since=c10,
        closed_before=c60,
        limit=3,
        cursor=second_page["next_cursor"],
    )
    assert _ids(third_page) == [other_done["id"]]
    assert third_page["status_counts"] == first_page["status_counts"]
    assert third_page["truncated"] is False
    assert third_page["next_cursor"] is None
    base = {
        "closed_since": c10,
        "closed_before": c60,
        "limit": 2,
        "cursor": cursor,
    }
    for changed in (
        {"closed_since": None},
        {"closed_since": c20},
        {"closed_before": None},
        {"closed_before": c50},
    ):
        mismatch = _expect_error(
            lambda values={**base, **changed}: tree.leaf_list(**values),
            ErrorCode.INVALID_ARGUMENT,
        )
        assert mismatch.details == {"field": "cursor"}

    sorted_matches = tree.leaf_list(
        closed_since=c10, closed_before=c60, sort="closed", include_details=True
    )
    assert _ids(sorted_matches) == [
        repeated["id"],
        late_done["id"],
        other_done["id"],
        tie_done["id"],
        tie_dropped["id"],
        first_done["id"],
    ]
    details_page = tree.leaf_list(
        closed_since=c10,
        closed_before=c60,
        sort="closed",
        limit=1,
        include_details=True,
    )
    assert _ids(details_page) == [repeated["id"]]
    assert details_page["leaves"][0]["done_criteria"] is None
    assert details_page["next_cursor"] is not None
    plain_page = tree.leaf_list(
        closed_since=c10,
        closed_before=c60,
        sort="closed",
        limit=1,
    )
    assert "brief" not in plain_page["leaves"][0]
    assert details_page["next_cursor"] == plain_page["next_cursor"]

    # closed_asc is the oldest-current-finish-first companion to closed. It keeps
    # ties in stable creation order and leaves every leaf without closed_at after
    # the dated group in creation order. Nulls do not make a leaf actionable.
    ascending = tree.leaf_list(sort="closed_asc")
    assert ascending["sort"] == "closed_asc"
    assert _ids(ascending) == [
        first_done["id"],
        tie_done["id"],
        tie_dropped["id"],
        late_done["id"],
        other_done["id"],
        repeated["id"],
        open_leaf["id"],
        active_leaf["id"],
        blocked_leaf["id"],
        reopened_leaf["id"],
    ]
    ascending_times = [item["closed_at"] for item in ascending["leaves"]]
    dated_count = 6
    assert all(value is not None for value in ascending_times[:dated_count])
    assert ascending_times[:dated_count] == sorted(ascending_times[:dated_count])
    assert all(value is None for value in ascending_times[dated_count:])
    assert ascending["total_matches"] == len(_ids(ascending)) == baseline["total_matches"]
    assert ascending["status_counts"] == baseline["status_counts"]

    ascending_window = tree.leaf_list(
        closed_since=c10,
        closed_before=c60,
        sort="closed_asc",
        include_details=True,
    )
    assert _ids(ascending_window) == [
        first_done["id"],
        tie_done["id"],
        tie_dropped["id"],
        late_done["id"],
        other_done["id"],
        repeated["id"],
    ]
    assert _ids(tree.leaf_list(closed_since=c20, closed_before=c30, sort="closed_asc")) == [
        tie_done["id"],
        tie_dropped["id"],
    ]
    assert _ids(
        tree.leaf_list(
            closed_since=c30, closed_before=c50, branch_id=review["id"], sort="closed_asc"
        )
    ) == [late_done["id"]]
    assert _ids(
        tree.leaf_list(closed_since=c20, closed_before=c30, title_contains="tie", sort="closed_asc")
    ) == [tie_done["id"], tie_dropped["id"]]
    archived_ascending = tree.leaf_list(
        closed_since=c10,
        closed_before=c70,
        include_archived=True,
        sort="closed_asc",
    )
    assert _ids(archived_ascending)[-1] == archived_leaf["id"]
    assert archived_ascending["leaves"][-1]["closed_at"] == c60

    first_asc_page = tree.leaf_list(
        closed_since=c10, closed_before=c60, sort="closed_asc", limit=2, include_details=True
    )
    assert _ids(first_asc_page) == [first_done["id"], tie_done["id"]]
    assert first_asc_page["total_matches"] == 6
    assert first_asc_page["status_counts"] == {**zeros, "done": 5, "dropped": 1}
    assert first_asc_page["truncated"] is True
    assert "brief" in first_asc_page["leaves"][0]
    assert first_asc_page["next_cursor"]
    second_asc_page = tree.leaf_list(
        closed_since=c10,
        closed_before=c60,
        sort="closed_asc",
        limit=3,
        cursor=first_asc_page["next_cursor"],
    )
    assert _ids(second_asc_page) == [tie_dropped["id"], late_done["id"], other_done["id"]]
    assert second_asc_page["next_cursor"]
    assert second_asc_page["total_matches"] == 6
    third_asc_page = tree.leaf_list(
        closed_since=c10,
        closed_before=c60,
        sort="closed_asc",
        limit=3,
        cursor=second_asc_page["next_cursor"],
    )
    assert _ids(third_asc_page) == [repeated["id"]]
    assert third_asc_page["truncated"] is False
    assert third_asc_page["next_cursor"] is None
    for changed in (
        {"sort": "closed"},
        {"sort": "created"},
        {"closed_since": c20},
        {"closed_before": c70},
    ):
        cursor_mismatch = _expect_error(
            lambda values={**{"closed_since": c10, "closed_before": c60, "sort": "closed_asc", "limit": 2, "cursor": first_asc_page["next_cursor"]}, **changed}: (
                tree.leaf_list(**values)
            ),
            ErrorCode.INVALID_ARGUMENT,
        )
        assert cursor_mismatch.details == {"field": "cursor"}

    equal = tree.leaf_list(closed_since=c30, closed_before=c30)
    assert equal["leaves"] == []
    assert equal["total_matches"] == 0
    assert equal["status_counts"] == zeros
    reverse = _expect_error(
        lambda: tree.leaf_list(closed_since=c50, closed_before=c30),
        ErrorCode.INVALID_ARGUMENT,
    )
    assert reverse.details == {"field": "closed_before"}
    for field, invalid in (
        ("closed_since", "2026-01-01T00:00:10"),
        ("closed_before", "2026-01-01"),
        ("closed_since", "20260101T000010Z"),
        ("closed_before", "2026-01-01T00:00:10+08:00:00.123456"),
        ("closed_since", "0001-01-01T00:00:00+08:00"),
        ("closed_before", "9999-12-31T23:59:59-08:00"),
        ("closed_since", ""),
        ("closed_before", "2026-01-01T00:00:10Z\nextra"),
        ("closed_since", True),
        ("closed_before", 123),
    ):
        bad = _expect_error(
            lambda name=field, value=invalid: tree.leaf_list(**{name: value}),
            ErrorCode.INVALID_ARGUMENT,
        )
        assert bad.details == {"field": field}

    clock.advance(hours=24)
    assert _ids(tree.leaf_list(closed_since=c20, closed_before=c30)) == _ids(ties)
    with sqlite3.connect(db_path) as conn:
        assert conn.execute("SELECT COUNT(*) FROM events").fetchone()[0] == events_before
        assert (
            conn.execute(
                "SELECT id, updated_at, revision, archived_at FROM nodes ORDER BY id"
            ).fetchall()
            == rows_before
        )


def test_leaf_list_includes_direct_parent_branch_title_in_scoped_and_paged_views(
    tree: TaskTree, root_id: str, db_path
) -> None:
    hardware = tree.branch_add(root_id, title="硬件验证")
    serial = tree.branch_add(hardware["id"], title="串口回归")
    direct_leaf = tree.leaf_add(hardware["id"], title="整理接线清单")
    nested_leaf = tree.leaf_add(serial["id"], title="复测重连")
    with sqlite3.connect(db_path) as conn:
        events_before = conn.execute("SELECT COUNT(*) FROM events").fetchone()[0]

    everything = tree.leaf_list()
    by_id = {item["id"]: item for item in everything["leaves"]}
    assert by_id[direct_leaf["id"]]["parent_id"] == hardware["id"]
    assert by_id[direct_leaf["id"]]["parent_title"] == "硬件验证"
    assert by_id[nested_leaf["id"]]["parent_id"] == serial["id"]
    assert by_id[nested_leaf["id"]]["parent_title"] == "串口回归"

    scoped = tree.leaf_list(branch_id=hardware["id"])
    scoped_by_id = {item["id"]: item for item in scoped["leaves"]}
    assert scoped_by_id[direct_leaf["id"]]["parent_title"] == "硬件验证"
    assert scoped_by_id[nested_leaf["id"]]["parent_title"] == "串口回归"

    first_page = tree.leaf_list(limit=1)
    second_page = tree.leaf_list(limit=1, cursor=first_page["next_cursor"])
    assert first_page["leaves"][0]["parent_title"] == "硬件验证"
    assert second_page["leaves"][0]["parent_title"] == "串口回归"

    with sqlite3.connect(db_path) as conn:
        events_after = conn.execute("SELECT COUNT(*) FROM events").fetchone()[0]
    assert events_after == events_before

    tree.branch_archive(serial["id"])
    after_archive = tree.leaf_list()
    assert [item["id"] for item in after_archive["leaves"]] == [direct_leaf["id"]]
    with_archived = tree.leaf_list(include_archived=True)
    archived_by_id = {item["id"]: item for item in with_archived["leaves"]}
    assert archived_by_id[nested_leaf["id"]]["archived"] is True
    assert archived_by_id[nested_leaf["id"]]["parent_title"] == "串口回归"


def test_leaf_list_title_contains_filters_before_sort_and_binds_cursor(
    tree: TaskTree, root_id: str, db_path
) -> None:
    alpha = tree.branch_add(root_id, title="固件验证")
    beta = tree.branch_add(root_id, title="文档整理")
    legacy = tree.branch_add(root_id, title="Legacy releases")
    prepare = tree.leaf_add(alpha["id"], title="Prepare Firmware Update")
    review = tree.leaf_add(alpha["id"], title="Review firmware update checklist")
    docs = tree.leaf_add(alpha["id"], title="Firmware docs only")
    other = tree.leaf_add(beta["id"], title="Other Firmware Update")
    unicode_title = tree.leaf_add(alpha["id"], title="ＦＩＲＭＷＡＲＥ Straße Prüfung")
    archived = tree.leaf_add(legacy["id"], title="Firmware archived")

    for leaf, outcome in ((review, "done"), (other, "dropped")):
        claim = tree.leaf_claim(leaf["id"])
        tree.leaf_finish(
            leaf["id"],
            claim_id=claim["claim_id"],
            fence=claim["fence"],
            outcome=outcome,
        )
    tree.branch_archive(legacy["id"])
    with sqlite3.connect(db_path) as conn:
        events_before = conn.execute("SELECT COUNT(*) FROM events").fetchone()[0]

    # All three ordinary/fullwidth ASCII forms share one NFKC + casefold match filter.
    every = tree.leaf_list(title_contains="  firmware  ")
    assert _ids(every) == [
        prepare["id"],
        review["id"],
        docs["id"],
        other["id"],
        unicode_title["id"],
    ]
    assert every["total_matches"] == 5
    assert every["filters"]["title_contains"] == "firmware"
    wide = tree.leaf_list(title_contains="ＦＩＲＭＷＡＲＥ")
    assert _ids(wide) == _ids(every)
    assert [item["id"] for item in tree.leaf_list(title_contains="strasse")["leaves"]] == [
        unicode_title["id"]
    ]

    # Matching is one contiguous folded substring, not token search or branch/title matching.
    assert _ids(tree.leaf_list(title_contains="firmware update")) == [
        prepare["id"],
        review["id"],
        other["id"],
    ]
    assert tree.leaf_list(title_contains="firm ware")["total_matches"] == 0
    assert tree.leaf_list(title_contains="固件")["total_matches"] == 0

    open_only = tree.leaf_list(title_contains="FIRMWARE", status="open")
    assert _ids(open_only) == [prepare["id"], docs["id"], unicode_title["id"]]
    assert open_only["filters"]["title_contains"] == "FIRMWARE"
    assert _ids(tree.leaf_list(title_contains="firmware update", status="done")) == [review["id"]]
    assert _ids(tree.leaf_list(title_contains="firmware update", status="dropped")) == [other["id"]]
    in_alpha = tree.leaf_list(title_contains="firmware", branch_id=alpha["id"])
    assert _ids(in_alpha) == [prepare["id"], review["id"], docs["id"], unicode_title["id"]]
    assert tree.leaf_list(title_contains="archived")["total_matches"] == 0
    assert _ids(tree.leaf_list(title_contains="archived", include_archived=True)) == [
        archived["id"]
    ]

    first_page = tree.leaf_list(title_contains="firmware", sort="created", limit=2)
    assert _ids(first_page) == [prepare["id"], review["id"]]
    assert first_page["truncated"] is True
    equivalent = tree.leaf_list(
        title_contains="ＦＩＲＭＷＡＲＥ",
        sort="created",
        limit=2,
        cursor=first_page["next_cursor"],
    )
    assert _ids(equivalent) == [docs["id"], other["id"]]
    assert equivalent["filters"]["title_contains"] == "ＦＩＲＭＷＡＲＥ"
    last_page = tree.leaf_list(
        title_contains="Firmware",
        sort="created",
        limit=2,
        cursor=equivalent["next_cursor"],
    )
    assert _ids(last_page) == [unicode_title["id"]]
    assert last_page["next_cursor"] is None
    for changed in ("firmware update", "docs", "firm ware"):
        mismatch = _expect_error(
            lambda value=changed: tree.leaf_list(
                title_contains=value,
                sort="created",
                limit=2,
                cursor=first_page["next_cursor"],
            ),
            ErrorCode.INVALID_ARGUMENT,
        )
        assert mismatch.details == {"field": "cursor"}

    for invalid in ("", "   ", 17, ["firmware"], "line\nbreak", "x" * 501):
        bad = _expect_error(
            lambda value=invalid: tree.leaf_list(title_contains=value),
            ErrorCode.INVALID_ARGUMENT,
        )
        assert bad.details == {"field": "title_contains"}

    with sqlite3.connect(db_path) as conn:
        assert conn.execute("SELECT COUNT(*) FROM events").fetchone()[0] == events_before


def test_leaf_list_unclaimed_excludes_only_current_active_claims_and_binds_cursor(
    tree: TaskTree, root_id: str, clock, db_path
) -> None:
    branch = tree.branch_add(root_id, title="Shared coordination queue")
    available = tree.leaf_add(branch["id"], title="Available leaf")
    owner_leaf = tree.leaf_add(branch["id"], title="Owner active leaf")
    tree.leaf_claim(owner_leaf["id"])
    alice_leaf = tree.leaf_add(branch["id"], title="Alice active leaf")
    alice_tree = TaskTree.open(db_path, actor="alice", clock=clock)
    try:
        alice_tree.leaf_claim(alice_leaf["id"])
    finally:
        alice_tree.close()
    expired_leaf = tree.leaf_add(branch["id"], title="Expired lease leaf")
    tree.leaf_claim(expired_leaf["id"], lease_seconds=60)
    released_leaf = tree.leaf_add(branch["id"], title="Released claim leaf")
    released_claim = tree.leaf_claim(released_leaf["id"])
    tree.leaf_release(
        released_leaf["id"],
        claim_id=released_claim["claim_id"],
        fence=released_claim["fence"],
    )
    blocked_leaf = tree.leaf_add(branch["id"], title="Blocked unclaimed leaf")
    tree.leaf_block(blocked_leaf["id"], reason="Waiting for a decision")
    done_leaf = tree.leaf_add(branch["id"], title="Finished terminal leaf")
    done_claim = tree.leaf_claim(done_leaf["id"])
    tree.leaf_finish(
        done_leaf["id"],
        claim_id=done_claim["claim_id"],
        fence=done_claim["fence"],
        outcome="done",
    )
    archived_branch = tree.branch_add(root_id, title="Archived queue")
    archived_leaf = tree.leaf_add(archived_branch["id"], title="Archived available leaf")
    tree.branch_archive(archived_branch["id"])
    clock.advance(seconds=61)

    with sqlite3.connect(db_path) as conn:
        event_count = conn.execute("SELECT COUNT(*) FROM events").fetchone()[0]

    # Expiry and release become visible from the lease on read; only owner and
    # alice still hold an active claim. Terminal and blocked leaves can be unclaimed.
    unclaimed = tree.leaf_list(unclaimed=True)
    assert _ids(unclaimed) == [
        available["id"],
        expired_leaf["id"],
        released_leaf["id"],
        blocked_leaf["id"],
        done_leaf["id"],
    ]
    assert unclaimed["filters"]["unclaimed"] is True
    assert unclaimed["total_matches"] == 5
    assert tree.leaf_list()["filters"]["unclaimed"] is False
    assert _ids(tree.leaf_list(unclaimed=False)) == _ids(tree.leaf_list())

    assert _ids(tree.leaf_list(unclaimed=True, status="open")) == [
        available["id"],
        expired_leaf["id"],
        released_leaf["id"],
    ]
    assert tree.leaf_list(unclaimed=True, status="in_progress")["leaves"] == []
    assert _ids(tree.leaf_list(unclaimed=True, statuses=["blocked", "done"])) == [
        blocked_leaf["id"],
        done_leaf["id"],
    ]
    assert _ids(tree.leaf_list(claimed_by="owner", unclaimed=False)) == [owner_leaf["id"]]
    # Contradictory AND inputs are an empty result, not a rejection or a claim.
    assert tree.leaf_list(claimed_by="owner", unclaimed=True)["leaves"] == []
    assert _ids(tree.leaf_list(unclaimed=True, branch_id=branch["id"])) == _ids(unclaimed)
    assert _ids(tree.leaf_list(unclaimed=True, title_contains="AVAILABLE")) == [available["id"]]
    assert _ids(tree.leaf_list(unclaimed=True, sort="closed")) == [
        done_leaf["id"],
        available["id"],
        expired_leaf["id"],
        released_leaf["id"],
        blocked_leaf["id"],
    ]
    assert _ids(tree.leaf_list(unclaimed=True, include_archived=True)) == [
        *_ids(unclaimed),
        archived_leaf["id"],
    ]
    claimed = {
        item["id"] for item in tree.leaf_list()["leaves"] if item["active_claim"] is not None
    }
    assert claimed == {owner_leaf["id"], alice_leaf["id"]}
    assert {item["id"] for item in unclaimed["leaves"]}.isdisjoint(claimed)
    assert {item["id"] for item in unclaimed["leaves"]} | claimed == {
        item["id"] for item in tree.leaf_list()["leaves"]
    }
    first_page = tree.leaf_list(unclaimed=True, limit=2)
    assert _ids(first_page) == [available["id"], expired_leaf["id"]]
    assert first_page["truncated"] is True
    resumed = tree.leaf_list(unclaimed=True, limit=3, cursor=first_page["next_cursor"])
    assert _ids(resumed) == [released_leaf["id"], blocked_leaf["id"], done_leaf["id"]]
    assert resumed["next_cursor"] is None
    for replacement in ({}, {"unclaimed": False}):
        mismatch = _expect_error(
            lambda values=replacement: tree.leaf_list(
                limit=2, cursor=first_page["next_cursor"], **values
            ),
            ErrorCode.INVALID_ARGUMENT,
        )
        assert mismatch.details == {"field": "cursor"}

    # False is the omitted/default filter: its cursor can be reused explicitly.
    all_first = tree.leaf_list(limit=2)
    all_resumed = tree.leaf_list(unclaimed=False, limit=3, cursor=all_first["next_cursor"])
    assert _ids(all_resumed) == [
        alice_leaf["id"],
        expired_leaf["id"],
        released_leaf["id"],
    ]
    for invalid in (None, 0, 1, "true", [], {}):
        bad = _expect_error(
            lambda value=invalid: tree.leaf_list(unclaimed=value),
            ErrorCode.INVALID_ARGUMENT,
        )
        assert bad.details == {"field": "unclaimed"}

    with sqlite3.connect(db_path) as conn:
        assert conn.execute("SELECT COUNT(*) FROM events").fetchone()[0] == event_count


def test_leaf_list_title_contains_canonical_fold_and_strict_lines(
    tree: TaskTree, root_id: str, db_path
) -> None:
    branch = tree.branch_add(root_id, title="Unicode title queue")
    composed = tree.leaf_add(branch["id"], title="ΐstanbul")
    composed_other = tree.leaf_add(branch["id"], title="ΐ review")
    dotless = tree.leaf_add(branch["id"], title="ıstanbul")
    plain = tree.leaf_add(branch["id"], title="Firmware")
    with sqlite3.connect(db_path) as conn:
        events_before = conn.execute("SELECT COUNT(*) FROM events").fetchone()[0]

    # A final NFKC pass reorders combining marks produced by casefold, so the
    # default Python uppercase form folds to the same canonical query.
    canonical_upper = "ΐ".upper()
    assert canonical_upper != "ΐ"
    direct = tree.leaf_list(title_contains="ΐ", limit=1)
    assert _ids(direct) == [composed["id"]]
    assert direct["next_cursor"] is not None
    resumed = tree.leaf_list(
        title_contains=canonical_upper,
        limit=1,
        cursor=direct["next_cursor"],
    )
    assert _ids(resumed) == [composed_other["id"]]
    assert resumed["filters"]["title_contains"] == canonical_upper

    # Unicode's default casefold does not apply Turkic dotless-i tailoring.
    assert tree.leaf_list(title_contains="ISTANBUL")["total_matches"] == 0
    assert _ids(tree.leaf_list(title_contains="ıstanbul")) == [dotless["id"]]

    # Surrounding whitespace (including line breaks) is stripped before the
    # single-line check and matching; only nonempty results are echoed.
    surrounding = tree.leaf_list(title_contains=" \n\tfirmware\r\n ")
    assert _ids(surrounding) == [plain["id"]]
    assert surrounding["filters"]["title_contains"] == "firmware"

    for invalid in (
        "line\nbreak",
        "line\tbreak",
        "line\x85break",
        "line\u2028break",
        "line\u2029break",
        "\x00firmware",
    ):
        bad = _expect_error(
            lambda value=invalid: tree.leaf_list(title_contains=value),
            ErrorCode.INVALID_ARGUMENT,
        )
        assert bad.details == {"field": "title_contains"}

    with sqlite3.connect(db_path) as conn:
        assert conn.execute("SELECT COUNT(*) FROM events").fetchone()[0] == events_before


def test_leaf_list_unclaimed_expiry_boundary_and_archived_expired_claim_visibility(
    tree: TaskTree, root_id: str, clock, db_path
) -> None:
    branch = tree.branch_add(root_id, title="Lease boundary queue")
    leaf = tree.leaf_add(branch["id"], title="Claim expires on the boundary")
    tree.leaf_claim(leaf["id"], lease_seconds=60)

    # A claim is active only while expires_at > now; just before expiry it
    # still hides the leaf from the unclaimed queue.
    clock.advance(seconds=59)
    assert tree.leaf_list(unclaimed=True)["leaves"] == []
    assert tree.leaf_list()["leaves"][0]["active_claim"] is not None

    # At expires_at == now the lease is no longer active, so the same leaf is
    # unclaimed and can now be archived.  Archive visibility still gates the
    # default list without changing the read-only result.
    clock.advance(seconds=1)
    assert [item["id"] for item in tree.leaf_list(unclaimed=True)["leaves"]] == [leaf["id"]]
    assert tree.leaf_list(unclaimed=True)["leaves"][0]["active_claim"] is None
    tree.branch_archive(branch["id"])
    with sqlite3.connect(db_path) as conn:
        events_before = conn.execute("SELECT COUNT(*) FROM events").fetchone()[0]
    assert tree.leaf_list(unclaimed=True)["leaves"] == []
    archived = tree.leaf_list(unclaimed=True, include_archived=True)
    assert [item["id"] for item in archived["leaves"]] == [leaf["id"]]
    assert archived["leaves"][0]["active_claim"] is None
    with sqlite3.connect(db_path) as conn:
        assert conn.execute("SELECT COUNT(*) FROM events").fetchone()[0] == events_before


def test_leaf_list_claimable_selects_only_current_open_work_and_binds_cursor(
    tree: TaskTree, root_id: str, clock, db_path
) -> None:
    branch = tree.branch_add(root_id, title="Claimable coordination queue")
    available = tree.leaf_add(branch["id"], title="Available leaf")
    owner_leaf = tree.leaf_add(branch["id"], title="Owner active leaf")
    owner_claim = tree.leaf_claim(owner_leaf["id"])
    alice_leaf = tree.leaf_add(branch["id"], title="Alice active leaf")
    alice_tree = TaskTree.open(db_path, actor="alice", clock=clock)
    try:
        alice_claim = alice_tree.leaf_claim(alice_leaf["id"])
    finally:
        alice_tree.close()
    blocked_leaf = tree.leaf_add(branch["id"], title="Blocked leaf")
    tree.leaf_block(blocked_leaf["id"], reason="Waiting for a decision")
    done_leaf = tree.leaf_add(branch["id"], title="Finished leaf")
    done_claim = tree.leaf_claim(done_leaf["id"])
    tree.leaf_finish(
        done_leaf["id"],
        claim_id=done_claim["claim_id"],
        fence=done_claim["fence"],
        outcome="done",
    )
    dropped_leaf = tree.leaf_add(branch["id"], title="Dropped leaf")
    dropped_claim = tree.leaf_claim(dropped_leaf["id"])
    tree.leaf_finish(
        dropped_leaf["id"],
        claim_id=dropped_claim["claim_id"],
        fence=dropped_claim["fence"],
        outcome="dropped",
    )
    expired_leaf = tree.leaf_add(branch["id"], title="Expired lease leaf")
    tree.leaf_claim(expired_leaf["id"], lease_seconds=60)
    released_leaf = tree.leaf_add(branch["id"], title="Released lease leaf")
    released_claim = tree.leaf_claim(released_leaf["id"])
    tree.leaf_release(
        released_leaf["id"],
        claim_id=released_claim["claim_id"],
        fence=released_claim["fence"],
    )
    archived_branch = tree.branch_add(root_id, title="Archived queue")
    archived_leaf = tree.leaf_add(archived_branch["id"], title="Open but archived by ancestor")
    tree.branch_archive(archived_branch["id"])
    clock.advance(seconds=61)
    with sqlite3.connect(db_path) as conn:
        events_before = conn.execute("SELECT COUNT(*) FROM events").fetchone()[0]

    claimable = tree.leaf_list(claimable=True)
    assert _ids(claimable) == [
        available["id"],
        expired_leaf["id"],
        released_leaf["id"],
    ]
    assert claimable["filters"]["claimable"] is True
    assert claimable["filters"]["unclaimed"] is False
    assert claimable["total_matches"] == 3
    assert all(item["effective_status"] == "open" for item in claimable["leaves"])
    assert all(item["archived"] is False for item in claimable["leaves"])
    assert all(item["active_claim"] is None for item in claimable["leaves"])

    # Default and explicit false preserve the full queue. unclaimed retains its
    # original meaning: no active lease, even for blocked or terminal work.
    default_view = tree.leaf_list()
    false_view = tree.leaf_list(claimable=False)
    assert default_view["filters"]["claimable"] is False
    assert false_view == default_view
    assert _ids(default_view) == _ids(tree.leaf_list(unclaimed=False))
    unclaimed = tree.leaf_list(unclaimed=True)
    assert _ids(unclaimed) == [
        available["id"],
        blocked_leaf["id"],
        done_leaf["id"],
        dropped_leaf["id"],
        expired_leaf["id"],
        released_leaf["id"],
    ]
    assert _ids(tree.leaf_list(unclaimed=True, claimable=True)) == _ids(claimable)
    assert tree.leaf_list(claimable=True, claimed_by="owner")["leaves"] == []
    assert tree.leaf_list(claimable=True, status="in_progress")["leaves"] == []
    assert tree.leaf_list(claimable=True, statuses=["blocked", "done"])["leaves"] == []
    assert _ids(tree.leaf_list(claimable=True, status="open")) == _ids(claimable)
    assert _ids(tree.leaf_list(claimable=True, branch_id=branch["id"])) == _ids(claimable)
    assert _ids(tree.leaf_list(claimable=True, title_contains="LEASE")) == [
        expired_leaf["id"],
        released_leaf["id"],
    ]
    assert _ids(tree.leaf_list(claimable=True, sort="title")) == [
        available["id"],
        expired_leaf["id"],
        released_leaf["id"],
    ]
    # An explicit archive-inclusive view may show archived work in general, but
    # archived leaves are never claimable. This holds for ancestor archival too.
    assert _ids(tree.leaf_list(include_archived=True, unclaimed=True)) == [
        available["id"],
        blocked_leaf["id"],
        done_leaf["id"],
        dropped_leaf["id"],
        expired_leaf["id"],
        released_leaf["id"],
        archived_leaf["id"],
    ]
    archive_inclusive = tree.leaf_list(claimable=True, include_archived=True)
    assert _ids(archive_inclusive) == _ids(claimable)
    assert archive_inclusive["filters"]["include_archived"] is True
    assert all(item["archived"] is False for item in archive_inclusive["leaves"])

    first_page = tree.leaf_list(claimable=True, limit=2)
    assert _ids(first_page) == [available["id"], expired_leaf["id"]]
    assert first_page["truncated"] is True
    # A real pre-claimable cursor has no claimable key in its bound context.
    payload = json.loads(
        base64.urlsafe_b64decode(
            first_page["next_cursor"] + "=" * (-len(first_page["next_cursor"]) % 4)
        ).decode("utf-8")
    )
    assert payload["context"]["claimable"] is True
    legacy_payload = json.loads(json.dumps(payload))
    del legacy_payload["context"]["claimable"]
    legacy_cursor = (
        base64.urlsafe_b64encode(
            json.dumps(legacy_payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
        )
        .decode("ascii")
        .rstrip("=")
    )
    legacy_mismatch = _expect_error(
        lambda: tree.leaf_list(claimable=True, limit=2, cursor=legacy_cursor),
        ErrorCode.INVALID_ARGUMENT,
    )
    assert legacy_mismatch.details == {"field": "cursor"}
    # include_details is an orthogonal projection, not part of cursor binding.
    resumed = tree.leaf_list(
        claimable=True,
        limit=3,
        cursor=first_page["next_cursor"],
        include_details=True,
    )
    assert _ids(resumed) == [released_leaf["id"]]
    assert "brief" in resumed["leaves"][0]
    assert resumed["next_cursor"] is None
    for replacement in ({}, {"claimable": False}):
        mismatch = _expect_error(
            lambda values=replacement: tree.leaf_list(
                limit=2, cursor=first_page["next_cursor"], **values
            ),
            ErrorCode.INVALID_ARGUMENT,
        )
        assert mismatch.details == {"field": "cursor"}
    all_first = tree.leaf_list(limit=2)
    mismatch = _expect_error(
        lambda: tree.leaf_list(claimable=True, limit=2, cursor=all_first["next_cursor"]),
        ErrorCode.INVALID_ARGUMENT,
    )
    assert mismatch.details == {"field": "cursor"}
    for invalid in (None, 0, 1, "true", [], {}):
        bad = _expect_error(
            lambda value=invalid: tree.leaf_list(claimable=value),
            ErrorCode.INVALID_ARGUMENT,
        )
        assert bad.details == {"field": "claimable"}

    # Reading the claimable queue neither claims nor renews/releases leases.
    assert tree.node_get(owner_leaf["id"])["active_claim"] == {
        "actor": "owner",
        "expires_at": owner_claim["expires_at"],
    }
    assert tree.node_get(alice_leaf["id"])["active_claim"] == {
        "actor": "alice",
        "expires_at": alice_claim["expires_at"],
    }
    assert tree.node_get(available["id"])["active_claim"] is None
    with sqlite3.connect(db_path) as conn:
        assert conn.execute("SELECT COUNT(*) FROM events").fetchone()[0] == events_before

    # Reopening a terminal leaf makes it claimable again. Its newer updated_at
    # also makes the AND with an updated-time window observable on a real row.
    reopened = tree.leaf_reopen(done_leaf["id"])
    assert reopened["effective_status"] == "open"
    assert tree.node_get(done_leaf["id"])["active_claim"] is None
    assert _ids(tree.leaf_list(claimable=True)) == [
        available["id"],
        done_leaf["id"],
        expired_leaf["id"],
        released_leaf["id"],
    ]
    recent_window = tree.leaf_list(claimable=True, updated_since=reopened["updated_at"])
    assert _ids(recent_window) == [done_leaf["id"]]
    assert recent_window["filters"]["claimable"] is True
    assert recent_window["filters"]["updated_since"] == reopened["updated_at"]
    old_window = tree.leaf_list(claimable=True, updated_before=reopened["updated_at"])
    assert _ids(old_window) == [
        available["id"],
        expired_leaf["id"],
        released_leaf["id"],
    ]


def test_leaf_list_claimable_expiry_boundary_and_archive_visibility(
    tree: TaskTree, root_id: str, clock, db_path
) -> None:
    branch = tree.branch_add(root_id, title="Claimable lease boundary")
    leaf = tree.leaf_add(branch["id"], title="Open at the lease boundary")
    tree.leaf_claim(leaf["id"], lease_seconds=60)
    clock.advance(seconds=59)
    assert tree.leaf_list(claimable=True)["leaves"] == []
    assert tree.leaf_list(unclaimed=True)["leaves"] == []
    assert tree.leaf_list()["leaves"][0]["effective_status"] == "in_progress"

    clock.advance(seconds=1)
    ready = tree.leaf_list(claimable=True)
    assert _ids(ready) == [leaf["id"]]
    assert ready["leaves"][0]["effective_status"] == "open"
    assert ready["leaves"][0]["active_claim"] is None
    assert _ids(tree.leaf_list(unclaimed=True)) == [leaf["id"]]
    tree.branch_archive(branch["id"])
    with sqlite3.connect(db_path) as conn:
        events_before = conn.execute("SELECT COUNT(*) FROM events").fetchone()[0]
    assert tree.leaf_list(claimable=True)["leaves"] == []
    assert tree.leaf_list(claimable=True, include_archived=True)["leaves"] == []
    assert _ids(tree.leaf_list(unclaimed=True, include_archived=True)) == [leaf["id"]]
    with sqlite3.connect(db_path) as conn:
        assert conn.execute("SELECT COUNT(*) FROM events").fetchone()[0] == events_before


def test_leaf_list_title_sort_folds_titles_stably_paginates_and_binds_cursor(
    tree: TaskTree, root_id: str, db_path
) -> None:
    first_branch = tree.branch_add(root_id, title="Title sorting queue")
    zeta = tree.leaf_add(first_branch["id"], title="zeta")
    wide_alpha = tree.leaf_add(first_branch["id"], title="ＡＬＰＨＡ")
    alpha = tree.leaf_add(first_branch["id"], title="alpha")
    leading_punct = tree.leaf_add(first_branch["id"], title="! alpha")
    beta = tree.leaf_add(first_branch["id"], title="Beta")
    numeric_ten = tree.leaf_add(first_branch["id"], title="10 tasks")
    numeric_two = tree.leaf_add(first_branch["id"], title="2 tasks")
    chinese = tree.leaf_add(first_branch["id"], title="任务")
    other_branch = tree.branch_add(root_id, title="ZZZ parent title is not sorted")
    aardvark = tree.leaf_add(other_branch["id"], title="aardvark done")
    done_claim = tree.leaf_claim(aardvark["id"])
    tree.leaf_finish(
        aardvark["id"],
        claim_id=done_claim["claim_id"],
        fence=done_claim["fence"],
        outcome="done",
    )
    # Activity updates one leaf's updated_at, but must not move it by title.
    tree.leaf_claim(zeta["id"])
    with sqlite3.connect(db_path) as conn:
        event_count = conn.execute("SELECT COUNT(*) FROM events").fetchone()[0]

    ordered = [
        leading_punct["id"],
        numeric_ten["id"],
        numeric_two["id"],
        aardvark["id"],
        wide_alpha["id"],
        alpha["id"],
        beta["id"],
        zeta["id"],
        chinese["id"],
    ]
    listed = tree.leaf_list(sort="title")
    assert _ids(listed) == ordered
    assert listed["sort"] == "title"
    assert listed["total_matches"] == len(ordered)
    by_id = {item["id"]: item for item in listed["leaves"]}
    assert by_id[wide_alpha["id"]]["title"] == "ＡＬＰＨＡ"
    assert by_id[alpha["id"]]["title"] == "alpha"
    assert by_id[leading_punct["id"]]["title"] == "! alpha"
    assert by_id[zeta["id"]]["active_claim"] is not None
    assert by_id[aardvark["id"]]["effective_status"] == "done"
    assert "claim_id" not in json.dumps(listed)
    assert '"fence"' not in json.dumps(listed)

    # Filtering happens before sorting; no field of the parent branch is used.
    assert _ids(tree.leaf_list(sort="title", branch_id=first_branch["id"])) == (
        ordered[:3] + ordered[4:]
    )
    assert _ids(tree.leaf_list(sort="title", status="open")) == [
        leading_punct["id"],
        numeric_ten["id"],
        numeric_two["id"],
        wide_alpha["id"],
        alpha["id"],
        beta["id"],
        chinese["id"],
    ]
    assert _ids(tree.leaf_list(sort="title", unclaimed=True)) == [
        leading_punct["id"],
        numeric_ten["id"],
        numeric_two["id"],
        aardvark["id"],
        wide_alpha["id"],
        alpha["id"],
        beta["id"],
        chinese["id"],
    ]
    assert _ids(tree.leaf_list(sort="title", title_contains="ALPHA")) == [
        leading_punct["id"],
        wide_alpha["id"],
        alpha["id"],
    ]

    first_page = tree.leaf_list(sort="title", limit=3)
    assert _ids(first_page) == ordered[:3]
    assert first_page["sort"] == "title"
    assert first_page["total_matches"] == len(ordered)
    assert first_page["truncated"] is True
    second_page = tree.leaf_list(sort="title", limit=3, cursor=first_page["next_cursor"])
    assert _ids(second_page) == ordered[3:6]
    assert second_page["total_matches"] == len(ordered)
    assert second_page["truncated"] is True
    third_page = tree.leaf_list(sort="title", limit=3, cursor=second_page["next_cursor"])
    assert _ids(third_page) == ordered[6:]
    assert third_page["total_matches"] == len(ordered)
    assert third_page["truncated"] is False
    assert third_page["next_cursor"] is None

    for other_sort in ("created", "updated", "closed"):
        mismatch = _expect_error(
            lambda selected=other_sort: tree.leaf_list(
                sort=selected, cursor=first_page["next_cursor"]
            ),
            ErrorCode.INVALID_ARGUMENT,
        )
        assert mismatch.details == {"field": "cursor"}
    initial_created = tree.leaf_list(limit=1)
    reverse_mismatch = _expect_error(
        lambda: tree.leaf_list(sort="title", cursor=initial_created["next_cursor"]),
        ErrorCode.INVALID_ARGUMENT,
    )
    assert reverse_mismatch.details == {"field": "cursor"}
    for invalid_sort in ("alphabetical", "TITLE", "title ", "locale", []):
        bad = _expect_error(
            lambda value=invalid_sort: tree.leaf_list(sort=value),
            ErrorCode.INVALID_ARGUMENT,
        )
        assert bad.details == {"field": "sort"}

    with sqlite3.connect(db_path) as conn:
        assert conn.execute("SELECT COUNT(*) FROM events").fetchone()[0] == event_count
