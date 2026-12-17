from __future__ import annotations

import sqlite3

import pytest

from task_tree import ErrorCode, TaskTree, TaskTreeError


def expect_error(code, fn, *args, **kwargs):
    with pytest.raises(TaskTreeError) as caught:
        fn(*args, **kwargs)
    assert caught.value.code == code
    return caught.value


def test_claim_sets_fence_effective_status_and_does_not_leak_credentials(tree, root_id, clock):
    leaf = tree.leaf_add(root_id, title="Implement")
    assert leaf["effective_status"] == "open"
    claim = tree.leaf_claim(leaf["id"], lease_seconds=300)

    assert claim["leaf_id"] == leaf["id"]
    assert claim["actor"] == "owner"
    assert claim["fence"] == 1
    assert claim["lease_seconds"] == 300
    assert claim["acquired_at"] == "2026-01-01T00:00:00.000Z"
    assert claim["last_renewed_at"] == claim["acquired_at"]
    assert claim["expires_at"] == "2026-01-01T00:05:00.000Z"
    assert claim["released_at"] is None
    assert claim["release_reason"] is None
    assert claim["effective_status"] == "in_progress"
    assert claim["claim_id"]

    detail = tree.node_get(leaf["id"])
    assert detail["node"]["effective_status"] == "in_progress"
    assert detail["active_claim"] == {
        "actor": "owner",
        "expires_at": claim["expires_at"],
    }
    assert "claim_id" not in detail["active_claim"]
    overview = tree.tree_overview()
    assert overview["leaf_status_counts"]["open"] == 0
    assert overview["leaf_status_counts"]["in_progress"] == 1
    leaf_overview = next(n for n in overview["nodes"] if n["id"] == leaf["id"])
    assert leaf_overview["effective_status"] == "in_progress"
    assert leaf_overview["active_claim"] == detail["active_claim"]
    assert "claim_id" not in leaf_overview["active_claim"]
    assert "fence" not in leaf_overview["active_claim"]
    assert next(n for n in overview["nodes"] if n["id"] == root_id)["active_claim"] is None
    # Claiming manages the fence, not the metadata revision.
    assert detail["node"]["revision"] == leaf["revision"] == 1

    err = expect_error(ErrorCode.CLAIM_HELD, tree.leaf_claim, leaf["id"], lease_seconds=600)
    assert err.details == {
        "leaf_id": leaf["id"],
        "held_by": "owner",
        "expires_at": claim["expires_at"],
    }
    assert (
        tree.leaf_finish(
            leaf["id"], claim_id=claim["claim_id"], fence=claim["fence"], outcome="done"
        )["fence"]
        == 1
    )
    finished_overview = tree.tree_overview()
    assert finished_overview["leaf_status_counts"]["done"] == 1
    assert (
        next(n for n in finished_overview["nodes"] if n["id"] == leaf["id"])["active_claim"] is None
    )


def test_overview_active_claim_follows_renewal_and_expiry(tree, root_id, clock):
    leaf = tree.leaf_add(root_id, title="Leased work")
    claim = tree.leaf_claim(leaf["id"], lease_seconds=60)
    clock.advance(seconds=30)
    renewed = tree.leaf_renew(
        leaf["id"], claim_id=claim["claim_id"], fence=claim["fence"], lease_seconds=120
    )
    overview = tree.tree_overview()
    leaf_overview = next(n for n in overview["nodes"] if n["id"] == leaf["id"])
    assert leaf_overview["active_claim"] == {
        "actor": "owner",
        "expires_at": renewed["expires_at"],
    }

    clock.advance(seconds=120)
    expired_overview = tree.tree_overview()
    expired_leaf = next(n for n in expired_overview["nodes"] if n["id"] == leaf["id"])
    assert expired_leaf["active_claim"] is None
    assert expired_leaf["effective_status"] == "open"


@pytest.mark.parametrize("lease", [59, 0, -1, 86_401, True, "300", 1.5])
def test_claim_validates_lease_bounds(tree, root_id, lease):
    leaf = tree.leaf_add(root_id, title="x")
    err = expect_error(ErrorCode.INVALID_ARGUMENT, tree.leaf_claim, leaf["id"], lease_seconds=lease)
    assert err.details["field"] == "lease_seconds"
    assert tree.node_get(leaf["id"])["node"]["effective_status"] == "open"


def test_claim_rejects_branches_and_missing_nodes(tree, root_id):
    expect_error(ErrorCode.NOT_FOUND, tree.leaf_claim, "00000000-0000-0000-0000-000000000000")
    expect_error(ErrorCode.NOT_CLAIMABLE, tree.leaf_claim, root_id)
    err = expect_error(ErrorCode.INVALID_ARGUMENT, tree.leaf_claim, "")
    assert err.details["field"] == "leaf_id"
    leaf = tree.leaf_add(root_id, title="x")
    tree.leaf_block(leaf["id"], reason="waiting")
    err = expect_error(ErrorCode.NOT_CLAIMABLE, tree.leaf_claim, leaf["id"])
    assert err.details["status"] == "blocked"


def test_renew_keeps_fence_extends_from_now_and_validates_owner(tree, root_id, db_path, clock):
    leaf = tree.leaf_add(root_id, title="Work")
    claim = tree.leaf_claim(leaf["id"], lease_seconds=300)
    clock.advance(seconds=299)
    renewed = tree.leaf_renew(leaf["id"], claim_id=claim["claim_id"], fence=claim["fence"])
    assert renewed["fence"] == claim["fence"]
    assert renewed["lease_seconds"] == 300
    assert renewed["last_renewed_at"] == "2026-01-01T00:04:59.000Z"
    assert renewed["expires_at"] == "2026-01-01T00:09:59.000Z"
    assert renewed["acquired_at"] == claim["acquired_at"]
    assert tree.node_get(leaf["id"])["active_claim"]["expires_at"] == renewed["expires_at"]

    shortened = tree.leaf_renew(
        leaf["id"], claim_id=claim["claim_id"], fence=claim["fence"], lease_seconds=120
    )
    assert shortened["lease_seconds"] == 120
    assert shortened["expires_at"] == "2026-01-01T00:06:59.000Z"
    reused = tree.leaf_renew(leaf["id"], claim_id=claim["claim_id"], fence=claim["fence"])
    assert reused["lease_seconds"] == 120
    assert reused["expires_at"] == "2026-01-01T00:06:59.000Z"

    for bad_lease in (59, 86_401, False, "120"):
        err = expect_error(
            ErrorCode.INVALID_ARGUMENT,
            tree.leaf_renew,
            leaf["id"],
            claim_id=claim["claim_id"],
            fence=1,
            lease_seconds=bad_lease,
        )
        assert err.details["field"] == "lease_seconds"

    with TaskTree.open(db_path, actor="intruder", clock=clock) as intruder:
        for method in (intruder.leaf_renew, intruder.leaf_release):
            err = expect_error(
                ErrorCode.INVALID_CLAIM,
                method,
                leaf["id"],
                claim_id=claim["claim_id"],
                fence=1,
            )
            assert err.details == {}
        with pytest.raises(TaskTreeError) as caught:
            intruder.output_add(
                leaf["id"],
                claim_id=claim["claim_id"],
                fence=1,
                kind="note",
                title="forged",
            )
        assert caught.value.code == ErrorCode.INVALID_CLAIM
    assert (
        tree.output_add(
            leaf["id"], claim_id=claim["claim_id"], fence=1, kind="note", title="legit"
        )["created_by"]
        == "owner"
    )

    for bad_kwargs in (
        {"claim_id": "wrong-claim", "fence": 1},
        {"claim_id": claim["claim_id"], "fence": 2},
    ):
        err = expect_error(ErrorCode.INVALID_CLAIM, tree.leaf_renew, leaf["id"], **bad_kwargs)
        assert err.details == {}
    with sqlite3.connect(db_path) as conn:
        row = conn.execute("SELECT fence_seq FROM nodes WHERE id = ?", (leaf["id"],)).fetchone()
        assert row[0] == 1
        assert (
            conn.execute("SELECT COUNT(*) FROM claims WHERE leaf_id = ?", (leaf["id"],)).fetchone()[
                0
            ]
            == 1
        )


def test_release_returns_leaf_to_open_but_fences_out_old_credentials(tree, root_id, db_path, clock):
    leaf = tree.leaf_add(root_id, title="Work")
    claim = tree.leaf_claim(leaf["id"])
    clock.advance(seconds=10)
    released = tree.leaf_release(leaf["id"], claim_id=claim["claim_id"], fence=claim["fence"])
    assert released["released_at"] == "2026-01-01T00:00:10.000Z"
    assert released["release_reason"] == "released"
    assert released["fence"] == 1
    detail = tree.node_get(leaf["id"])
    assert detail["node"]["effective_status"] == "open"
    assert detail["active_claim"] is None
    overview = tree.tree_overview()
    assert overview["leaf_status_counts"]["open"] == 1
    assert next(n for n in overview["nodes"] if n["id"] == leaf["id"])["active_claim"] is None

    expect_error(
        ErrorCode.FENCE_STALE,
        tree.leaf_release,
        leaf["id"],
        claim_id=claim["claim_id"],
        fence=1,
    )
    expect_error(
        ErrorCode.FENCE_STALE,
        tree.leaf_renew,
        leaf["id"],
        claim_id=claim["claim_id"],
        fence=1,
    )
    err = expect_error(
        ErrorCode.FENCE_STALE,
        tree.leaf_finish,
        leaf["id"],
        claim_id=claim["claim_id"],
        fence=1,
        outcome="done",
    )
    assert err.details == {}
    expect_error(
        ErrorCode.FENCE_STALE,
        tree.output_add,
        leaf["id"],
        claim_id=claim["claim_id"],
        fence=1,
        kind="note",
        title="late",
    )

    second = tree.leaf_claim(leaf["id"])
    assert second["fence"] == 2
    assert second["claim_id"] != claim["claim_id"]
    assert (
        tree.leaf_finish(leaf["id"], claim_id=second["claim_id"], fence=2, outcome="done")["fence"]
        == 2
    )
    expect_error(
        ErrorCode.FENCE_STALE,
        tree.leaf_release,
        leaf["id"],
        claim_id=claim["claim_id"],
        fence=1,
    )
    with sqlite3.connect(db_path) as conn:
        reasons = [
            r[0]
            for r in conn.execute(
                "SELECT release_reason FROM claims WHERE leaf_id = ? ORDER BY fence",
                (leaf["id"],),
            )
        ]
        assert reasons == ["released", "completed"]
        assert (
            conn.execute("SELECT fence_seq FROM nodes WHERE id = ?", (leaf["id"],)).fetchone()[0]
            == 2
        )


def test_expiry_at_boundary_releases_effective_claim_but_preserves_history(
    tree, root_id, db_path, clock
):
    leaf = tree.leaf_add(root_id, title="Slow work")
    claim = tree.leaf_claim(leaf["id"], lease_seconds=60)
    clock.advance(seconds=59)
    assert tree.node_get(leaf["id"])["node"]["effective_status"] == "in_progress"
    clock.advance(seconds=1)
    detail = tree.node_get(leaf["id"])
    assert detail["node"]["effective_status"] == "open"
    assert detail["active_claim"] is None

    for fn, kwargs in (
        (tree.leaf_renew, {}),
        (tree.leaf_release, {}),
        (tree.leaf_finish, {"outcome": "done"}),
        (tree.output_add, {"kind": "note", "title": "late"}),
    ):
        err = expect_error(
            ErrorCode.CLAIM_EXPIRED,
            fn,
            leaf["id"],
            claim_id=claim["claim_id"],
            fence=claim["fence"],
            **kwargs,
        )
        assert err.details == {"expires_at": claim["expires_at"]}

    # An expired, unclosed claim is still one row (history is not deleted).
    with sqlite3.connect(db_path) as conn:
        row = conn.execute(
            "SELECT released_at, release_reason FROM claims WHERE id = ?",
            (claim["claim_id"],),
        ).fetchone()
        assert row[0] is None and row[1] is None

    second = tree.leaf_claim(leaf["id"], lease_seconds=120)
    assert second["fence"] == 2
    assert second["claim_id"] != claim["claim_id"]
    # Trying to use the expired credentials after a newer claim is simply stale.
    err = expect_error(
        ErrorCode.FENCE_STALE,
        tree.leaf_finish,
        leaf["id"],
        claim_id=claim["claim_id"],
        fence=1,
        outcome="done",
    )
    assert err.details == {}
    with sqlite3.connect(db_path) as conn:
        row = conn.execute(
            "SELECT released_at, release_reason FROM claims WHERE id = ?",
            (claim["claim_id"],),
        ).fetchone()
        assert row[0] == "2026-01-01T00:01:00.000Z" and row[1] == "expired"


def test_finish_done_and_dropped_terminal_states_and_reopen(tree, root_id, clock):
    leaf = tree.leaf_add(root_id, title="Deliver")
    first = tree.leaf_claim(leaf["id"], lease_seconds=300)
    clock.advance(seconds=5)
    done = tree.leaf_finish(
        leaf["id"],
        claim_id=first["claim_id"],
        fence=first["fence"],
        outcome="done",
        closing_note="  tests green  ",
    )
    assert done == {
        "leaf_id": leaf["id"],
        "claim_id": first["claim_id"],
        "fence": 1,
        "outcome": "done",
        "effective_status": "done",
        "revision": leaf["revision"] + 1,
        "closed_at": "2026-01-01T00:00:05.000Z",
        "closing_note": "tests green",
    }
    node = tree.node_get(leaf["id"])["node"]
    assert node["status"] == "done"
    assert node["effective_status"] == "done"
    assert tree.node_get(leaf["id"])["active_claim"] is None
    expect_error(
        ErrorCode.FENCE_STALE,
        tree.leaf_finish,
        leaf["id"],
        claim_id=first["claim_id"],
        fence=1,
        outcome="dropped",
    )
    expect_error(ErrorCode.NOT_CLAIMABLE, tree.leaf_claim, leaf["id"])
    expect_error(ErrorCode.INVALID_STATE, tree.leaf_block, leaf["id"], reason="x")

    reopened = tree.leaf_reopen(leaf["id"])
    assert reopened["status"] == "open"
    assert reopened["effective_status"] == "open"
    assert reopened["revision"] == done["revision"] + 1
    second = tree.leaf_claim(leaf["id"])
    assert second["fence"] == 2
    dropped = tree.leaf_finish(
        leaf["id"],
        claim_id=second["claim_id"],
        fence=second["fence"],
        outcome="dropped",
        closing_note=None,
    )
    assert dropped["outcome"] == "dropped"
    assert dropped["closing_note"] is None
    assert dropped["revision"] == reopened["revision"] + 1
    assert tree.tree_overview()["leaf_status_counts"]["dropped"] == 1
    assert tree.tree_overview()["leaf_status_counts"]["open"] == 0
    assert tree.leaf_reopen(leaf["id"])["status"] == "open"

    err = expect_error(
        ErrorCode.INVALID_ARGUMENT,
        tree.leaf_finish,
        leaf["id"],
        claim_id=second["claim_id"],
        fence=2,
        outcome="open",
    )
    assert err.details["field"] == "outcome"
    err = expect_error(
        ErrorCode.INVALID_ARGUMENT,
        tree.leaf_finish,
        leaf["id"],
        claim_id=second["claim_id"],
        fence=2,
        outcome="done",
        closing_note="x" * 5001,
    )
    assert err.details["field"] == "closing_note"


def test_reopen_preserves_the_last_fence_and_claim_history(tree, root_id, db_path):
    leaf = tree.leaf_add(root_id, title="Retry")
    first = tree.leaf_claim(leaf["id"])
    tree.leaf_release(leaf["id"], claim_id=first["claim_id"], fence=1)
    blocked = tree.leaf_block(leaf["id"], reason="dependency")
    assert blocked["status"] == "blocked"
    reopened = tree.leaf_reopen(leaf["id"])
    assert reopened["status"] == "open"
    second = tree.leaf_claim(leaf["id"])
    assert second["fence"] == 2
    with sqlite3.connect(db_path) as conn:
        assert (
            conn.execute("SELECT fence_seq FROM nodes WHERE id = ?", (leaf["id"],)).fetchone()[0]
            == 2
        )
        assert [
            r[0]
            for r in conn.execute(
                "SELECT fence FROM claims WHERE leaf_id = ? ORDER BY fence",
                (leaf["id"],),
            )
        ] == [1, 2]
    expect_error(
        ErrorCode.INVALID_CLAIM,
        tree.leaf_finish,
        leaf["id"],
        claim_id=second["claim_id"],
        fence=3,
        outcome="done",
    )
    expect_error(
        ErrorCode.INVALID_CLAIM,
        tree.leaf_finish,
        leaf["id"],
        claim_id=first["claim_id"],
        fence=2,
        outcome="done",
    )
    expect_error(
        ErrorCode.INVALID_ARGUMENT,
        tree.leaf_finish,
        leaf["id"],
        claim_id=second["claim_id"],
        fence=0,
        outcome="done",
    )
    expect_error(ErrorCode.INVALID_ARGUMENT, tree.leaf_renew, leaf["id"], claim_id="", fence=2)
    assert tree.node_get(leaf["id"])["node"]["effective_status"] == "in_progress"


def test_claim_credentials_are_bound_to_leaf_id(tree, root_id):
    a = tree.leaf_add(root_id, title="A")
    b = tree.leaf_add(root_id, title="B")
    claim_a = tree.leaf_claim(a["id"])
    err = expect_error(
        ErrorCode.INVALID_CLAIM,
        tree.leaf_finish,
        b["id"],
        claim_id=claim_a["claim_id"],
        fence=1,
        outcome="done",
    )
    assert err.details == {}
    assert tree.node_get(b["id"])["node"]["effective_status"] == "open"
    assert tree.node_get(a["id"])["node"]["effective_status"] == "in_progress"
    expect_error(
        ErrorCode.INVALID_CLAIM,
        tree.leaf_renew,
        b["id"],
        claim_id=claim_a["claim_id"],
        fence=1,
    )
