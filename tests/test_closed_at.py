from __future__ import annotations

import json
import sqlite3

from task_tree import TaskTree


def _closed_at_by_id(result: dict) -> dict[str, str | None]:
    return {item["id"]: item["closed_at"] for item in result["leaves"]}


def test_terminal_leaves_read_back_the_same_closed_at_as_their_finish_receipt(
    tree: TaskTree, root_id: str, clock, db_path
) -> None:
    branch = tree.branch_add(root_id, title="Release evidence")
    open_leaf = tree.leaf_add(branch["id"], title="Not started")
    active_leaf = tree.leaf_add(branch["id"], title="Still running")
    tree.leaf_claim(active_leaf["id"])
    blocked_leaf = tree.leaf_add(branch["id"], title="Waiting")
    tree.leaf_block(blocked_leaf["id"], reason="Waiting for review")

    done_leaf = tree.leaf_add(branch["id"], title="Delivered")
    done_claim = tree.leaf_claim(done_leaf["id"])
    clock.advance(seconds=75)
    done = tree.leaf_finish(
        done_leaf["id"],
        claim_id=done_claim["claim_id"],
        fence=done_claim["fence"],
        outcome="done",
        closing_note="PRIVATE-CLOSING-NOTE-MUST-NOT-LEAK",
    )

    dropped_leaf = tree.leaf_add(branch["id"], title="Abandoned")
    dropped_claim = tree.leaf_claim(dropped_leaf["id"])
    clock.advance(seconds=45)
    dropped = tree.leaf_finish(
        dropped_leaf["id"],
        claim_id=dropped_claim["claim_id"],
        fence=dropped_claim["fence"],
        outcome="dropped",
    )
    assert done["closed_at"] != dropped["closed_at"]
    assert done["closed_at"].endswith("Z")
    assert dropped["closed_at"].endswith("Z")

    with sqlite3.connect(db_path) as conn:
        event_count = conn.execute("SELECT COUNT(*) FROM events").fetchone()[0]

    queued = tree.leaf_list()
    assert queued["schema_version"] == 3
    assert _closed_at_by_id(queued) == {
        open_leaf["id"]: None,
        active_leaf["id"]: None,
        blocked_leaf["id"]: None,
        done_leaf["id"]: done["closed_at"],
        dropped_leaf["id"]: dropped["closed_at"],
    }

    done_detail = tree.node_get(done_leaf["id"])
    dropped_detail = tree.node_get(dropped_leaf["id"])
    assert done_detail["effective_status"] == "done"
    assert dropped_detail["effective_status"] == "dropped"
    assert done_detail["closed_at"] == done["closed_at"]
    assert dropped_detail["closed_at"] == dropped["closed_at"]
    assert "closed_at" not in done_detail["node"]
    for leaf_id in (open_leaf["id"], active_leaf["id"], blocked_leaf["id"], branch["id"]):
        assert tree.node_get(leaf_id)["closed_at"] is None

    # Read models must not append events or expose finish-event payload fields.
    with sqlite3.connect(db_path) as conn:
        assert conn.execute("SELECT COUNT(*) FROM events").fetchone()[0] == event_count
        node_columns = {row[1] for row in conn.execute("PRAGMA table_info(nodes)")}
    assert "closed_at" not in node_columns
    for payload in (queued, done_detail, dropped_detail):
        serialized = json.dumps(payload)
        assert done_claim["claim_id"] not in serialized
        assert dropped_claim["claim_id"] not in serialized
        assert '"fence"' not in serialized
        assert '"closing_note"' not in serialized
        assert "PRIVATE-CLOSING-NOTE-MUST-NOT-LEAK" not in serialized


def test_closed_at_tracks_reopen_repeated_finish_archive_and_promotion(
    tree: TaskTree, root_id: str, clock, db_path
) -> None:
    branch = tree.branch_add(root_id, title="Lifecycle")
    leaf = tree.leaf_add(branch["id"], title="Repeated outcome")
    first_claim = tree.leaf_claim(leaf["id"])
    clock.advance(seconds=30)
    first = tree.leaf_finish(
        leaf["id"],
        claim_id=first_claim["claim_id"],
        fence=first_claim["fence"],
        outcome="done",
    )

    clock.advance(seconds=60)
    reopened = tree.leaf_reopen(leaf["id"])
    assert reopened["effective_status"] == "open"
    assert tree.node_get(leaf["id"])["closed_at"] is None
    assert _closed_at_by_id(tree.leaf_list(status="open"))[leaf["id"]] is None

    second_claim = tree.leaf_claim(leaf["id"])
    clock.advance(seconds=20)
    second = tree.leaf_finish(
        leaf["id"],
        claim_id=second_claim["claim_id"],
        fence=second_claim["fence"],
        outcome="done",
    )
    assert second["closed_at"] > first["closed_at"]
    assert tree.node_get(leaf["id"])["closed_at"] == second["closed_at"]
    assert _closed_at_by_id(tree.leaf_list(status="done"))[leaf["id"]] == second["closed_at"]

    archived_branch = tree.branch_add(root_id, title="Archived work")
    archived_leaf = tree.leaf_add(archived_branch["id"], title="Finished before archive")
    archived_claim = tree.leaf_claim(archived_leaf["id"])
    clock.advance(seconds=15)
    archived_finish = tree.leaf_finish(
        archived_leaf["id"],
        claim_id=archived_claim["claim_id"],
        fence=archived_claim["fence"],
        outcome="done",
    )
    tree.branch_archive(archived_branch["id"])
    archived_detail = tree.node_get(archived_leaf["id"], include_archived=True)
    assert archived_detail["closed_at"] == archived_finish["closed_at"]
    archived_list = tree.leaf_list(status="done", include_archived=True)
    assert _closed_at_by_id(archived_list)[archived_leaf["id"]] == archived_finish["closed_at"]

    dropped = tree.leaf_add(root_id, title="Promoted after drop")
    dropped_claim = tree.leaf_claim(dropped["id"])
    clock.advance(seconds=10)
    dropped_finish = tree.leaf_finish(
        dropped["id"],
        claim_id=dropped_claim["claim_id"],
        fence=dropped_claim["fence"],
        outcome="dropped",
    )
    assert tree.node_get(dropped["id"])["closed_at"] == dropped_finish["closed_at"]
    promoted = tree.leaf_promote(dropped["id"])
    assert promoted["kind"] == "branch"
    assert tree.node_get(dropped["id"])["closed_at"] is None
    assert dropped["id"] not in _closed_at_by_id(tree.leaf_list())
