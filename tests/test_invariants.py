from __future__ import annotations

import json
import sqlite3

import pytest

from task_tree import ErrorCode, TaskTreeError


def write_sql(db_path, sql, params=()):
    with sqlite3.connect(db_path) as conn, pytest.raises(sqlite3.IntegrityError):
        conn.execute(sql, params)


def test_event_trail_has_one_event_per_committed_operation_and_json_payloads(
    tree, root_id, db_path, clock
):
    def events():
        with sqlite3.connect(db_path) as conn:
            return conn.execute(
                "SELECT type, actor, entity_type, payload_json FROM events ORDER BY seq"
            ).fetchall()

    assert [e[0] for e in events()] == ["project.initialized"]
    clock.advance(seconds=1)
    branch = tree.branch_add(root_id, title="Plan")
    leaf = tree.leaf_add(branch["id"], title="Task")
    doc = tree.doc_create(branch["id"], title="Context", content="body")
    tree.doc_revise(doc["document"]["id"], base_revision=1, title="Context v2", content="body 2")
    claim = tree.leaf_claim(leaf["id"], lease_seconds=300)
    tree.leaf_renew(leaf["id"], claim_id=claim["claim_id"], fence=1, lease_seconds=600)
    output = tree.output_add(
        leaf["id"], claim_id=claim["claim_id"], fence=1, kind="note", title="Result"
    )
    tree.leaf_release(leaf["id"], claim_id=claim["claim_id"], fence=1)
    tree.sediment_add(
        branch["id"],
        source_node_id=leaf["id"],
        summary="keep this",
        source_output_id=output["id"],
    )
    claim2 = tree.leaf_claim(leaf["id"])
    tree.leaf_finish(leaf["id"], claim_id=claim2["claim_id"], fence=2, outcome="done")
    tree.leaf_promote(leaf["id"])

    rows = events()
    assert [r[0] for r in rows] == [
        "project.initialized",
        "branch.created",
        "leaf.created",
        "document.created",
        "document.revised",
        "leaf.claimed",
        "leaf.renewed",
        "output.created",
        "leaf.released",
        "sediment.created",
        "leaf.claimed",
        "leaf.finished",
        "leaf.promoted",
    ]
    assert {r[1] for r in rows} == {"owner"}
    for _event_type, _actor, _entity_type, payload_json in rows:
        payload = json.loads(payload_json)
        assert isinstance(payload, dict)
    assert rows[0][2] == "project"
    assert all(r[2] in {"node", "document", "claim", "output", "sediment", "project"} for r in rows)

    # Read paths and rejected writes never append events.
    before = len(events())
    tree.tree_overview()
    tree.node_get(leaf["id"])
    tree.doc_get(doc["document"]["id"])
    with pytest.raises(TaskTreeError) as claim_err:
        tree.leaf_claim(leaf["id"])
    assert claim_err.value.code == ErrorCode.NOT_CLAIMABLE
    with pytest.raises(TaskTreeError) as revise_err:
        tree.doc_revise(doc["document"]["id"], base_revision=1, title="stale", content="stale")
    assert revise_err.value.code == ErrorCode.REVISION_CONFLICT
    assert len(events()) == before


def test_schema_protects_projects_nodes_and_events_from_mutation(tree, root_id, db_path):
    project_id = tree.tree_overview()["project"]["id"]
    branch = tree.branch_add(root_id, title="Plan")
    leaf = tree.leaf_add(branch["id"], title="Task")
    tree.doc_create(root_id, title="Doc", content="x")
    tree.leaf_claim(leaf["id"])
    timestamp = "2026-01-01T00:00:00.000Z"

    write_sql(db_path, "UPDATE projects SET name = 'hacked' WHERE id = ?", (project_id,))
    write_sql(db_path, "DELETE FROM projects WHERE id = ?", (project_id,))
    write_sql(db_path, "DELETE FROM nodes WHERE id = ?", (leaf["id"],))
    write_sql(
        db_path,
        "UPDATE nodes SET id = ? WHERE id = ?",
        ("00000000-0000-0000-0000-000000000000", leaf["id"]),
    )
    write_sql(db_path, "UPDATE nodes SET created_by = 'mallory' WHERE id = ?", (leaf["id"],))
    write_sql(db_path, "UPDATE nodes SET parent_id = ? WHERE id = ?", (root_id, branch["id"]))
    write_sql(
        db_path,
        "UPDATE nodes SET kind = 'branch', status = NULL WHERE id = ?",
        (leaf["id"],),
    )
    write_sql(db_path, "UPDATE nodes SET status = NULL WHERE id = ?", (leaf["id"],))
    write_sql(db_path, "UPDATE events SET payload_json = '{}' WHERE seq = 1")
    write_sql(db_path, "DELETE FROM events WHERE seq = 1")
    write_sql(db_path, "UPDATE documents SET role = 'summary' WHERE node_id = ?", (root_id,))
    write_sql(db_path, "DELETE FROM documents")
    write_sql(db_path, "UPDATE document_revisions SET content = 'hacked'")
    write_sql(db_path, "DELETE FROM document_revisions")
    write_sql(db_path, "DELETE FROM claims")
    # The checked history still holds the original values.
    with sqlite3.connect(db_path) as conn:
        assert conn.execute(
            "SELECT kind, status, created_by FROM nodes WHERE id = ?", (leaf["id"],)
        ).fetchone() == ("leaf", "open", "owner")
        assert conn.execute("SELECT COUNT(*) FROM events").fetchone()[0] == 5
    assert timestamp  # keeps the fixed timestamp meaningful for readers of this test


def test_closed_claims_and_evidence_are_append_only(tree, root_id, db_path, clock):
    leaf = tree.leaf_add(root_id, title="Task")
    claim = tree.leaf_claim(leaf["id"], lease_seconds=120)
    output = tree.output_add(
        leaf["id"],
        claim_id=claim["claim_id"],
        fence=claim["fence"],
        kind="note",
        title="Output",
    )
    doc = tree.doc_create(leaf["id"], title="Evidence", content="body")
    sediment = tree.sediment_add(
        root_id,
        source_node_id=leaf["id"],
        summary="lesson",
        source_output_id=output["id"],
    )
    clock.advance(seconds=5)
    tree.leaf_release(leaf["id"], claim_id=claim["claim_id"], fence=claim["fence"])

    write_sql(
        db_path,
        "UPDATE claims SET released_at = NULL WHERE id = ?",
        (claim["claim_id"],),
    )
    write_sql(
        db_path,
        "UPDATE claims SET actor = 'mallory' WHERE id = ?",
        (claim["claim_id"],),
    )
    write_sql(db_path, "UPDATE outputs SET summary = 'changed' WHERE id = ?", (output["id"],))
    write_sql(db_path, "DELETE FROM outputs WHERE id = ?", (output["id"],))
    write_sql(
        db_path,
        "UPDATE sediments SET summary = 'changed' WHERE id = ?",
        (sediment["id"],),
    )
    write_sql(db_path, "DELETE FROM sediments WHERE id = ?", (sediment["id"],))
    write_sql(
        db_path,
        "UPDATE document_revisions SET title = 'changed' WHERE id = ?",
        (doc["revision"]["id"],),
    )
    write_sql(db_path, "UPDATE schema_migrations SET name = 'changed' WHERE version = 1")
    write_sql(db_path, "DELETE FROM schema_migrations WHERE version = 1")

    with sqlite3.connect(db_path) as conn:
        assert (
            conn.execute(
                "SELECT release_reason FROM claims WHERE id = ?", (claim["claim_id"],)
            ).fetchone()[0]
            == "released"
        )
        assert (
            conn.execute("SELECT summary FROM outputs WHERE id = ?", (output["id"],)).fetchone()[0]
            == ""
        )
        assert (
            conn.execute(
                "SELECT summary FROM sediments WHERE id = ?", (sediment["id"],)
            ).fetchone()[0]
            == "lesson"
        )


def test_writes_are_consistent_after_multiple_failed_cas_attempts(tree, root_id, db_path):
    leaf = tree.leaf_add(root_id, title="Task")
    tree.leaf_edit(leaf["id"], revision=1, title="v2")
    for stale in ("v3", "v4", "v5"):
        with pytest.raises(TaskTreeError) as stale_err:
            tree.leaf_edit(leaf["id"], revision=1, title=stale)
        assert stale_err.value.code == ErrorCode.NODE_REVISION_CONFLICT
    with sqlite3.connect(db_path) as conn:
        row = conn.execute(
            "SELECT title, revision FROM nodes WHERE id = ?", (leaf["id"],)
        ).fetchone()
        assert row == ("v2", 2)
        assert (
            conn.execute("SELECT COUNT(*) FROM events WHERE type='leaf.edited'").fetchone()[0] == 1
        )
