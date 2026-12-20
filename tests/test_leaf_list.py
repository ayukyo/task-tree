from __future__ import annotations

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
        "branch_id": None,
        "include_archived": False,
    }
    by_id = {item["id"]: item for item in all_leaves["leaves"]}
    assert set(by_id[open_leaf["id"]]) == {
        "id",
        "parent_id",
        "title",
        "effective_status",
        "blocked_reason",
        "revision",
        "archived",
        "active_claim",
        "updated_at",
        "closed_at",
    }
    assert by_id[open_leaf["id"]]["effective_status"] == "open"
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
