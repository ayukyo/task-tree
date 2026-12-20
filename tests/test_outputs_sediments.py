from __future__ import annotations

import sqlite3

import pytest

from task_tree import ErrorCode, TaskTreeError


def expect_error(code, fn, *args, **kwargs):
    with pytest.raises(TaskTreeError) as caught:
        fn(*args, **kwargs)
    assert caught.value.code == code
    return caught.value


def test_outputs_belong_to_an_active_claim_and_survive_finish(tree, root_id, clock):
    leaf = tree.leaf_add(root_id, title="Work")
    claim = tree.leaf_claim(leaf["id"])
    clock.advance(seconds=2)
    first = tree.output_add(
        leaf["id"],
        claim_id=claim["claim_id"],
        fence=claim["fence"],
        kind="  test-run  ",
        title="  Unit tests  ",
        summary="  41 passed  ",
        ref="reports/pytest.txt",
    )
    assert first["node_id"] == leaf["id"]
    assert first["kind"] == "test-run"
    assert first["title"] == "Unit tests"
    assert first["summary"] == "41 passed"
    assert first["ref"] == "reports/pytest.txt"
    assert first["created_by"] == "owner"
    assert first["created_at"] == "2026-01-01T00:00:02.000Z"
    assert "claim_id" not in first

    clock.advance(seconds=3)
    second = tree.output_add(
        leaf["id"],
        claim_id=claim["claim_id"],
        fence=claim["fence"],
        kind="note",
        title="Follow-up",
    )
    assert second["summary"] == ""
    assert second["ref"] is None
    assert second["id"] != first["id"]

    detail = tree.node_get(leaf["id"], outputs_limit=1)
    assert [o["id"] for o in detail["outputs"]["items"]] == [second["id"]]
    assert detail["outputs"]["truncated"] is True
    assert detail["outputs"]["next_cursor"] is not None
    page2 = tree.node_get(
        leaf["id"], outputs_limit=10, outputs_cursor=detail["outputs"]["next_cursor"]
    )
    assert [o["id"] for o in page2["outputs"]["items"]] == [first["id"]]
    assert page2["outputs"]["items"][0]["summary"] == "41 passed"
    assert page2["outputs"]["truncated"] is False
    assert page2["outputs"]["next_cursor"] is None

    finished = tree.leaf_finish(
        leaf["id"],
        claim_id=claim["claim_id"],
        fence=claim["fence"],
        outcome="done",
        closing_note="all saved",
    )
    after = tree.node_get(leaf["id"])
    assert after["node"]["effective_status"] == "done"
    assert after["active_claim"] is None
    assert [o["id"] for o in after["outputs"]["items"]] == [second["id"], first["id"]]
    assert after["node"]["revision"] == finished["revision"]
    expect_error(
        ErrorCode.FENCE_STALE,
        tree.output_add,
        leaf["id"],
        claim_id=claim["claim_id"],
        fence=claim["fence"],
        kind="note",
        title="too late",
    )

    # A finished/dropped leaf cannot be claimed again until reopened.
    expect_error(ErrorCode.NOT_CLAIMABLE, tree.leaf_claim, leaf["id"])
    tree.leaf_reopen(leaf["id"])
    claim2 = tree.leaf_claim(leaf["id"])
    clock.advance(seconds=1)
    third = tree.output_add(
        leaf["id"],
        claim_id=claim2["claim_id"],
        fence=claim2["fence"],
        kind="review",
        title="Second pass",
    )
    listed = tree.node_get(leaf["id"])["outputs"]["items"]
    assert [o["id"] for o in listed] == [third["id"], second["id"], first["id"]]
    assert listed[1]["created_by"] == "owner"


def test_output_validation_and_credential_failures_are_atomic(tree, root_id, db_path, clock):
    leaf = tree.leaf_add(root_id, title="Work")
    err = expect_error(
        ErrorCode.INVALID_CLAIM,
        tree.output_add,
        leaf["id"],
        claim_id="00000000-0000-0000-0000-000000000000",
        fence=1,
        kind="note",
        title="none",
    )
    assert err.details == {}
    err = expect_error(
        ErrorCode.INVALID_ARGUMENT,
        tree.output_add,
        "",
        claim_id="",
        fence=0,
        kind="note",
        title="invalid input wins",
    )
    assert err.details["field"] == "leaf_id"
    claim = tree.leaf_claim(leaf["id"], lease_seconds=60)
    clock.advance(seconds=60)
    err = expect_error(
        ErrorCode.CLAIM_EXPIRED,
        tree.output_add,
        leaf["id"],
        claim_id=claim["claim_id"],
        fence=1,
        kind="note",
        title="expired",
    )
    assert err.details == {"expires_at": claim["expires_at"]}

    claim2 = tree.leaf_claim(leaf["id"], lease_seconds=60)
    valid = {"claim_id": claim2["claim_id"], "fence": claim2["fence"]}
    err = expect_error(
        ErrorCode.INVALID_ARGUMENT,
        tree.output_add,
        leaf["id"],
        **valid,
        kind=" ",
        title="t",
    )
    assert err.details["field"] == "kind"
    err = expect_error(
        ErrorCode.INVALID_ARGUMENT,
        tree.output_add,
        leaf["id"],
        **valid,
        kind="k" * 65,
        title="t",
    )
    assert err.details["field"] == "kind"
    err = expect_error(
        ErrorCode.INVALID_ARGUMENT,
        tree.output_add,
        leaf["id"],
        **valid,
        kind="note",
        title="t" * 501,
    )
    assert err.details["field"] == "title"
    err = expect_error(
        ErrorCode.INVALID_ARGUMENT,
        tree.output_add,
        leaf["id"],
        **valid,
        kind="note",
        title="t",
        summary="s" * 10001,
    )
    assert err.details["field"] == "summary"
    err = expect_error(
        ErrorCode.INVALID_ARGUMENT,
        tree.output_add,
        leaf["id"],
        **valid,
        kind="note",
        title="t",
        ref="r" * 2001,
    )
    assert err.details["field"] == "ref"
    err = expect_error(
        ErrorCode.NOT_FOUND,
        tree.output_add,
        "00000000-0000-0000-0000-000000000000",
        **valid,
        kind="note",
        title="t",
    )
    assert err.details["entity"] == "node"
    err = expect_error(
        ErrorCode.INVALID_CLAIM,
        tree.output_add,
        root_id,
        **valid,
        kind="note",
        title="t",
    )
    assert err.details == {}
    expect_error(
        ErrorCode.INVALID_ARGUMENT,
        tree.output_add,
        leaf["id"],
        claim_id=claim2["claim_id"],
        fence=0,
        kind="note",
        title="t",
    )

    with sqlite3.connect(db_path) as conn:
        assert conn.execute("SELECT COUNT(*) FROM outputs").fetchone()[0] == 0
    assert (
        tree.output_add(
            leaf["id"],
            **valid,
            kind="note",
            title="ok",
            summary="",
            ref="https://example.invalid/a",
        )["ref"]
        == "https://example.invalid/a"
    )


def test_sediment_from_output_and_document_revision(tree, root_id, clock):
    plan = tree.branch_add(root_id, title="Plan")
    leaf = tree.leaf_add(plan["id"], title="Investigate")
    claim = tree.leaf_claim(leaf["id"])
    clock.advance(seconds=1)
    output = tree.output_add(
        leaf["id"],
        claim_id=claim["claim_id"],
        fence=claim["fence"],
        kind="finding",
        title="Finding",
        summary="details",
    )
    doc = tree.doc_create(leaf["id"], title="Notes", content="v1")
    clock.advance(seconds=1)
    revised = tree.doc_revise(doc["document"]["id"], base_revision=1, title="Notes", content="v2")

    from_output = tree.sediment_add(
        root_id,
        source_node_id=leaf["id"],
        summary="  reusable lesson  ",
        source_output_id=output["id"],
    )
    assert from_output["target_node_id"] == root_id
    assert from_output["source_node_id"] == leaf["id"]
    assert from_output["source_output_id"] == output["id"]
    assert from_output["source_doc_revision_id"] is None
    assert from_output["summary"] == "reusable lesson"
    assert from_output["created_by"] == "owner"
    assert from_output["created_at"] == "2026-01-01T00:00:02.000Z"

    clock.advance(seconds=1)
    from_doc = tree.sediment_add(
        plan["id"],
        source_node_id=leaf["id"],
        summary="pinned v1 wording",
        source_doc_revision_id=doc["revision"]["id"],
    )
    assert from_doc["source_doc_revision_id"] == doc["revision"]["id"]
    assert from_doc["source_output_id"] is None
    assert from_doc["target_node_id"] == plan["id"]

    root_detail = tree.node_get(root_id, sediments_limit=1)
    assert [s["id"] for s in root_detail["sediments"]["items"]] == [from_output["id"]]
    assert root_detail["sediments"]["truncated"] is False
    plan_detail = tree.node_get(plan["id"])
    assert [s["id"] for s in plan_detail["sediments"]["items"]] == [from_doc["id"]]
    assert plan_detail["sediments"]["items"][0]["summary"] == "pinned v1 wording"

    # A second sediment with the same evidence is allowed; views are append-only.
    clock.advance(seconds=1)
    duplicate_view = tree.sediment_add(
        root_id,
        source_node_id=leaf["id"],
        summary="different wording",
        source_output_id=output["id"],
    )
    listed = tree.node_get(root_id)["sediments"]["items"]
    assert [s["id"] for s in listed] == [duplicate_view["id"], from_output["id"]]
    assert leaf["id"] in {s["source_node_id"] for s in listed}
    assert revised["revision"]["revision_no"] == 2
    assert tree.doc_get(doc["document"]["id"], revision_no=1)["revision"]["content"] == "v1"


def test_sediment_target_source_and_reference_validation(tree, root_id, db_path, clock):
    plan = tree.branch_add(root_id, title="Plan")
    other = tree.branch_add(root_id, title="Other")
    leaf = tree.leaf_add(plan["id"], title="Leaf")
    other_leaf = tree.leaf_add(plan["id"], title="Other leaf")
    claim = tree.leaf_claim(leaf["id"])
    output = tree.output_add(
        leaf["id"],
        claim_id=claim["claim_id"],
        fence=claim["fence"],
        kind="note",
        title="Out",
    )
    doc = tree.doc_create(leaf["id"], title="Doc", content="body")
    other_claim = tree.leaf_claim(other_leaf["id"])
    other_output = tree.output_add(
        other_leaf["id"],
        claim_id=other_claim["claim_id"],
        fence=other_claim["fence"],
        kind="note",
        title="Other out",
    )
    other_doc = tree.doc_create(other_leaf["id"], title="Other doc", content="other")
    source = {"source_node_id": leaf["id"], "summary": "lesson"}

    err = expect_error(
        ErrorCode.INVALID_NODE_KIND,
        tree.sediment_add,
        leaf["id"],
        source_output_id=output["id"],
        **source,
    )
    assert err.details["expected"] == "branch"
    err = expect_error(
        ErrorCode.INVALID_ARGUMENT,
        tree.sediment_add,
        root_id,
        source_node_id=plan["id"],
        summary="x",
        source_output_id=output["id"],
    )
    assert err.details["field"] == "source_node_id"
    assert err.details["source_kind"] == "branch"
    err = expect_error(
        ErrorCode.INVALID_ARGUMENT,
        tree.sediment_add,
        root_id,
        source_node_id=other["id"],
        summary="x",
        source_output_id=output["id"],
    )
    assert err.details["source_kind"] == "branch"

    err = expect_error(ErrorCode.INVALID_ARGUMENT, tree.sediment_add, root_id, **source)
    assert err.details["field"] == "source_output_id"
    err = expect_error(
        ErrorCode.INVALID_ARGUMENT,
        tree.sediment_add,
        root_id,
        source_output_id=output["id"],
        source_doc_revision_id=doc["revision"]["id"],
        **source,
    )
    assert err.details["field"] == "source_output_id"

    err = expect_error(
        ErrorCode.NOT_FOUND,
        tree.sediment_add,
        root_id,
        source_output_id="00000000-0000-0000-0000-000000000000",
        **source,
    )
    assert err.details["entity"] == "output"
    err = expect_error(
        ErrorCode.INVALID_ARGUMENT,
        tree.sediment_add,
        root_id,
        source_output_id=other_output["id"],
        **source,
    )
    assert err.details["field"] == "source_output_id"
    assert err.details["output_node_id"] == other_leaf["id"]
    assert err.details["source_node_id"] == leaf["id"]

    err = expect_error(
        ErrorCode.NOT_FOUND,
        tree.sediment_add,
        root_id,
        source_doc_revision_id="00000000-0000-0000-0000-000000000000",
        **source,
    )
    assert err.details["entity"] == "document_revision"
    err = expect_error(
        ErrorCode.INVALID_ARGUMENT,
        tree.sediment_add,
        root_id,
        source_doc_revision_id=other_doc["revision"]["id"],
        **source,
    )
    assert err.details["field"] == "source_doc_revision_id"
    assert err.details["document_node_id"] == other_leaf["id"]

    err = expect_error(
        ErrorCode.NOT_FOUND,
        tree.sediment_add,
        "00000000-0000-0000-0000-000000000000",
        source_output_id=output["id"],
        **source,
    )
    assert err.details["entity"] == "node"
    err = expect_error(
        ErrorCode.NOT_FOUND,
        tree.sediment_add,
        root_id,
        source_node_id="00000000-0000-0000-0000-000000000000",
        summary="x",
        source_output_id=output["id"],
    )
    assert err.details["entity"] == "node"
    for bad_summary, field in (
        (None, "summary"),
        ("   ", "summary"),
        ("s" * 10001, "summary"),
    ):
        err = expect_error(
            ErrorCode.INVALID_ARGUMENT,
            tree.sediment_add,
            root_id,
            source_node_id=leaf["id"],
            summary=bad_summary,
            source_output_id=output["id"],
        )
        assert err.details["field"] == field
    expect_error(
        ErrorCode.INVALID_ARGUMENT,
        tree.sediment_add,
        root_id,
        source_node_id=leaf["id"],
        summary="x",
        source_output_id="",
    )

    with sqlite3.connect(db_path) as conn:
        assert conn.execute("SELECT COUNT(*) FROM sediments").fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM outputs").fetchone()[0] == 2


def test_promoted_leaf_remains_valid_sediment_source_and_keeps_old_outputs(tree, root_id, clock):
    leaf = tree.leaf_add(root_id, title="Discovery")
    claim = tree.leaf_claim(leaf["id"])
    output = tree.output_add(
        leaf["id"],
        claim_id=claim["claim_id"],
        fence=claim["fence"],
        kind="finding",
        title="Important",
    )
    doc = tree.doc_create(leaf["id"], title="Raw notes", content="facts")
    tree.leaf_release(leaf["id"], claim_id=claim["claim_id"], fence=claim["fence"])
    promoted = tree.leaf_promote(leaf["id"])
    assert promoted["kind"] == "branch"
    clock.advance(seconds=5)
    from_output = tree.sediment_add(
        root_id,
        source_node_id=promoted["id"],
        summary="promoted output lesson",
        source_output_id=output["id"],
    )
    from_doc = tree.sediment_add(
        root_id,
        source_node_id=promoted["id"],
        summary="promoted doc lesson",
        source_doc_revision_id=doc["revision"]["id"],
    )
    assert from_output["source_node_id"] == promoted["id"]
    assert from_doc["source_node_id"] == promoted["id"]
    detail = tree.node_get(promoted["id"])
    assert [o["id"] for o in detail["outputs"]["items"]] == [output["id"]]
    assert [d["id"] for d in detail["documents"]["items"]] == [doc["document"]["id"]]
    assert tree.node_get(root_id)["sediments"]["next_cursor"] is None
    assert len(tree.node_get(root_id)["sediments"]["items"]) == 2


def test_archived_target_rejects_sediment(tree, root_id, db_path):
    branch = tree.branch_add(root_id, title="Archived")
    leaf = tree.leaf_add(root_id, title="Active leaf")
    claim = tree.leaf_claim(leaf["id"])
    output = tree.output_add(
        leaf["id"],
        claim_id=claim["claim_id"],
        fence=claim["fence"],
        kind="note",
        title="Out",
    )
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            "UPDATE nodes SET archived_at = ? WHERE id = ?",
            ("2026-01-01T00:00:00.000Z", branch["id"]),
        )
    err = expect_error(
        ErrorCode.ARCHIVED,
        tree.sediment_add,
        branch["id"],
        source_node_id=leaf["id"],
        summary="lesson",
        source_output_id=output["id"],
    )
    assert err.details["node_id"] == branch["id"]
    # Sediment is a reference, not a move: the source leaf stays active and unchanged.
    assert tree.node_get(leaf["id"])["node"]["effective_status"] == "in_progress"


def test_output_and_sediment_can_be_read_in_full_by_id(tree, root_id, clock):
    plan = tree.branch_add(root_id, title="Plan")
    leaf = tree.leaf_add(plan["id"], title="Work")
    claim = tree.leaf_claim(leaf["id"])
    clock.advance(seconds=1)
    output = tree.output_add(
        leaf["id"],
        claim_id=claim["claim_id"],
        fence=claim["fence"],
        kind="finding",
        title="Complete finding",
        summary="First line with the full reusable detail.\nSecond line preserved unchanged.",
        ref="reports/finding.md",
    )
    doc = tree.doc_create(leaf["id"], title="Evidence", content="v1")
    clock.advance(seconds=1)
    from_output = tree.sediment_add(
        plan["id"],
        source_node_id=leaf["id"],
        summary="  Reusable conclusion from output.\nWith its boundary.  ",
        source_output_id=output["id"],
    )
    clock.advance(seconds=1)
    from_revision = tree.sediment_add(
        root_id,
        source_node_id=leaf["id"],
        summary="Reusable conclusion from a pinned revision.",
        source_doc_revision_id=doc["revision"]["id"],
    )

    events_before = tree.event_list(limit=100)
    read_output = tree.output_get(output["id"])
    assert read_output == {"output": output}
    assert set(read_output["output"]) == {
        "id",
        "node_id",
        "kind",
        "title",
        "summary",
        "ref",
        "created_by",
        "created_at",
    }
    assert read_output["output"]["summary"] == output["summary"]
    assert read_output["output"]["ref"] == "reports/finding.md"
    assert "claim_id" not in read_output["output"]
    assert "fence" not in read_output["output"]

    read_from_output = tree.sediment_get(from_output["id"])
    assert read_from_output == {"sediment": from_output}
    assert set(read_from_output["sediment"]) == {
        "id",
        "target_node_id",
        "source_node_id",
        "source_output_id",
        "source_doc_revision_id",
        "summary",
        "created_by",
        "created_at",
    }
    assert (
        read_from_output["sediment"]["summary"]
        == "Reusable conclusion from output.\nWith its boundary."
    )
    assert read_from_output["sediment"]["source_output_id"] == output["id"]
    assert read_from_output["sediment"]["source_doc_revision_id"] is None
    assert read_from_output["sediment"]["source_node_id"] == leaf["id"]
    assert read_from_output["sediment"]["target_node_id"] == plan["id"]

    read_from_revision = tree.sediment_get(from_revision["id"])
    assert read_from_revision["sediment"] == from_revision
    assert read_from_revision["sediment"]["source_output_id"] is None
    assert read_from_revision["sediment"]["source_doc_revision_id"] == doc["revision"]["id"]
    assert tree.event_list(limit=100) == events_before

    tree.leaf_finish(
        leaf["id"],
        claim_id=claim["claim_id"],
        fence=claim["fence"],
        outcome="done",
    )
    tree.branch_archive(plan["id"])
    for getter, record_id, field, owner in (
        (tree.output_get, output["id"], "output_id", leaf["id"]),
        (tree.sediment_get, from_output["id"], "sediment_id", plan["id"]),
    ):
        err = expect_error(ErrorCode.ARCHIVED, getter, record_id)
        assert err.details == {"node_id": owner}
        assert field not in err.details
        assert getter(record_id, include_archived=True) is not None
    # A readable target is not hidden merely because its evidence source is archived.
    assert tree.sediment_get(from_revision["id"])["sediment"] == from_revision
    assert tree.output_get(output["id"], include_archived=True)["output"] == output


def test_output_and_sediment_get_validate_ids_and_read_only_options(tree, root_id):
    plan = tree.branch_add(root_id, title="Plan")
    leaf = tree.leaf_add(plan["id"], title="Work")
    claim = tree.leaf_claim(leaf["id"])
    output = tree.output_add(
        leaf["id"],
        claim_id=claim["claim_id"],
        fence=claim["fence"],
        kind="note",
        title="Out",
    )
    sediment = tree.sediment_add(
        root_id,
        source_node_id=leaf["id"],
        summary="Lesson",
        source_output_id=output["id"],
    )
    unknown = "00000000-0000-0000-0000-000000000000"
    for getter, valid_id, field, entity in (
        (tree.output_get, output["id"], "output_id", "output"),
        (tree.sediment_get, sediment["id"], "sediment_id", "sediment"),
    ):
        for bad in ("", "not-a-uuid"):
            err = expect_error(ErrorCode.INVALID_ARGUMENT, getter, bad)
            assert err.details == {"field": field}
        err = expect_error(ErrorCode.NOT_FOUND, getter, unknown)
        assert err.details == {"entity": entity, "id": unknown}
        for bad_option in (None, 0, 1, "yes", [], {}):
            err = expect_error(
                ErrorCode.INVALID_ARGUMENT,
                getter,
                valid_id,
                include_archived=bad_option,
            )
            assert err.details == {"field": "include_archived"}
        # Input errors win before any lookup or option coercion.
        err = expect_error(
            ErrorCode.INVALID_ARGUMENT,
            getter,
            "",
            include_archived="yes",
        )
        assert err.details == {"field": field}
