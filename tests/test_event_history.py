from __future__ import annotations

import json
from datetime import datetime, timezone

import pytest

from task_tree import TaskTree, __version__
from task_tree.cli import main
from task_tree.errors import ErrorCode, TaskTreeError


def _json(capsys) -> dict:
    return json.loads(capsys.readouterr().out)


def _seed_events(workspace, db_path, clock) -> dict:
    initialized = TaskTree.initialize(workspace, actor="owner", project_name="Audit", clock=clock)
    root_id = initialized["project"]["root_node_id"]
    writer = TaskTree.open(db_path, actor="writer-a", clock=clock)
    try:
        branch = writer.branch_add(root_id, title="PRIVATE-BRANCH-TITLE-71bd")
        leaf = writer.leaf_add(
            parent_id=branch["id"],
            title="Audit a long-running task",
            brief="PRIVATE-BRIEF-5ca9",
            done_criteria="PRIVATE-CRITERIA-23ae",
        )
        claim = writer.leaf_claim(leaf["id"], lease_seconds=600)
        output = writer.output_add(
            leaf["id"],
            claim_id=claim["claim_id"],
            fence=claim["fence"],
            kind="report",
            title="PRIVATE-OUTPUT-TITLE-c8d2",
            summary="PRIVATE-OUTPUT-SUMMARY-14a7",
        )
    finally:
        writer.close()
    reviewer = TaskTree.open(db_path, actor="reviewer-b", clock=clock)
    try:
        writer = TaskTree.open(db_path, actor="writer-a", clock=clock)
        try:
            finished = writer.leaf_finish(
                leaf["id"],
                claim_id=claim["claim_id"],
                fence=claim["fence"],
                outcome="done",
                closing_note="PRIVATE-CLOSING-NOTE-90fe",
            )
            sediment = writer.sediment_add(
                branch["id"],
                source_node_id=leaf["id"],
                source_output_id=output["id"],
                summary="PRIVATE-SEDIMENT-SUMMARY-6db4",
            )
        finally:
            writer.close()
        follow_up = reviewer.branch_add(branch["id"], title="Reviewer follow-up branch")
    finally:
        reviewer.close()
    return {
        "root_id": root_id,
        "branch_id": branch["id"],
        "leaf_id": leaf["id"],
        "claim_id": claim["claim_id"],
        "reviewer_branch_id": follow_up["id"],
        "finished": finished,
        "output_id": output["id"],
        "sediment_id": sediment["id"],
    }


def _all_keys(value):
    if isinstance(value, dict):
        for key, child in value.items():
            yield key
            yield from _all_keys(child)
    elif isinstance(value, list):
        for child in value:
            yield from _all_keys(child)


def test_event_list_returns_newest_first_sanitized_envelopes_and_paginates(
    workspace, db_path, clock
):
    data = _seed_events(workspace, db_path, clock)
    tree = TaskTree.open(db_path, actor="reader", clock=clock)
    try:
        before = tree.export_snapshot()["data"]
        first = tree.event_list(limit=3)
        assert first["project"]["id"] == before["project"]["id"]
        assert first["schema_version"] == 3
        assert first["limit"] == 3
        assert first["filters"] == {
            "type": None,
            "actor": None,
            "types": [],
            "actors": [],
            "entity_type": None,
            "entity_id": None,
            "since": None,
            "until": None,
            "after_seq": None,
            "before_seq": None,
        }
        items = first["events"]
        assert len(items) == 3
        assert [item["seq"] for item in items] == [8, 7, 6]
        assert all(
            set(item) == {"seq", "type", "actor", "entity_type", "entity_id", "created_at"}
            for item in items
        )
        assert [item["actor"] for item in items] == ["reviewer-b", "writer-a", "writer-a"]
        assert first["next_before"] == 6

        second = tree.event_list(limit=3, before_seq=first["next_before"])
        assert [item["seq"] for item in second["events"]] == [5, 4, 3]
        assert second["next_before"] == 3
        third = tree.event_list(limit=3, before_seq=second["next_before"])
        assert [item["seq"] for item in third["events"]] == [2, 1]
        assert third["next_before"] is None
        assert tree.event_list(before_seq=1)["events"] == []

        combined = items + second["events"] + third["events"]
        assert len({item["seq"] for item in combined}) == 8
        assert (
            len(claim_events := [item for item in combined if item["type"] == "leaf.claimed"]) == 1
        )
        assert claim_events[0]["entity_type"] == "leaf"
        assert claim_events[0]["entity_id"] == data["leaf_id"]
        finished = [item for item in combined if item["type"] == "leaf.finished"]
        assert finished[0]["entity_type"] == "node"
        assert finished[0]["entity_id"] == data["leaf_id"]

        serialized = json.dumps(combined)
        for forbidden in (
            data["claim_id"],
            "payload_json",
            "PRIVATE-BRIEF-5ca9",
            "PRIVATE-CRITERIA-23ae",
            "PRIVATE-OUTPUT-TITLE-c8d2",
            "PRIVATE-OUTPUT-SUMMARY-14a7",
            "PRIVATE-CLOSING-NOTE-90fe",
            "PRIVATE-SEDIMENT-SUMMARY-6db4",
        ):
            assert forbidden not in serialized
        forbidden_keys = {"payload_json", "payload", "claim_id", "fence"}
        assert forbidden_keys.isdisjoint(set(_all_keys(first)))
        assert forbidden_keys.isdisjoint(set(_all_keys(second)))
        assert forbidden_keys.isdisjoint(set(_all_keys(third)))
        assert tree.export_snapshot()["data"] == before
    finally:
        tree.close()


def test_event_list_filters_by_type_and_actor_before_paging(workspace, db_path, clock):
    _seed_events(workspace, db_path, clock)
    tree = TaskTree.open(db_path, actor="reader", clock=clock)
    try:
        claimed = tree.event_list(event_type="leaf.claimed")
        assert [item["type"] for item in claimed["events"]] == ["leaf.claimed"]
        assert claimed["events"][0]["actor"] == "writer-a"
        assert claimed["filters"] == {
            "type": "leaf.claimed",
            "actor": None,
            "types": ["leaf.claimed"],
            "actors": [],
            "entity_type": None,
            "entity_id": None,
            "since": None,
            "until": None,
            "after_seq": None,
            "before_seq": None,
        }
        assert claimed["next_before"] is None

        reviewer = tree.event_list(actor="reviewer-b")
        assert [item["type"] for item in reviewer["events"]] == ["branch.created"]
        assert {item["actor"] for item in reviewer["events"]} == {"reviewer-b"}
        assert reviewer["filters"] == {
            "type": None,
            "actor": "reviewer-b",
            "types": [],
            "actors": ["reviewer-b"],
            "entity_type": None,
            "entity_id": None,
            "since": None,
            "until": None,
            "after_seq": None,
            "before_seq": None,
        }

        owner = tree.event_list(actor="owner", limit=1)
        assert [item["type"] for item in owner["events"]] == ["project.initialized"]
        assert (
            tree.event_list(actor="writer-a", event_type="output.created")["events"][0][
                "entity_type"
            ]
            == "output"
        )
        assert tree.event_list(actor="owner", event_type="leaf.claimed")["events"] == []
        assert tree.event_list(event_type="unknown.event")["events"] == []

        paged = tree.event_list(actor="writer-a", limit=2)
        assert [item["seq"] for item in paged["events"]] == [7, 6]
        assert paged["next_before"] == 6
        older = tree.event_list(actor="writer-a", limit=2, before_seq=6)
        assert [item["seq"] for item in older["events"]] == [5, 4]
        assert older["next_before"] == 4
    finally:
        tree.close()


def test_event_list_filters_by_multiple_types_and_actors_before_paging(workspace, db_path, clock):
    _seed_events(workspace, db_path, clock)
    tree = TaskTree.open(db_path, actor="reader", clock=clock)
    try:
        mixed = tree.event_list(
            event_types=["leaf.claimed", "branch.created", "leaf.claimed"],
            limit=2,
        )
        assert [item["seq"] for item in mixed["events"]] == [8, 4]
        assert [item["type"] for item in mixed["events"]] == ["branch.created", "leaf.claimed"]
        assert mixed["next_before"] == 4
        assert mixed["filters"] == {
            "type": None,
            "actor": None,
            "types": ["leaf.claimed", "branch.created"],
            "actors": [],
            "entity_type": None,
            "entity_id": None,
            "since": None,
            "until": None,
            "after_seq": None,
            "before_seq": None,
        }
        older = tree.event_list(
            event_types=("leaf.claimed", "branch.created"),
            limit=2,
            before_seq=mixed["next_before"],
        )
        assert [item["seq"] for item in older["events"]] == [2]
        assert older["next_before"] is None

        actors = tree.event_list(actors={"writer-a", "reviewer-b"}, limit=100)
        assert [item["seq"] for item in actors["events"]] == [8, 7, 6, 5, 4, 3, 2]
        assert actors["filters"] == {
            "type": None,
            "actor": None,
            "types": [],
            "actors": ["reviewer-b", "writer-a"],
            "entity_type": None,
            "entity_id": None,
            "since": None,
            "until": None,
            "after_seq": None,
            "before_seq": None,
        }

        combined = tree.event_list(
            event_types=("branch.created", "leaf.claimed", "output.created"),
            actors=("reviewer-b", "writer-a", "reviewer-b"),
            limit=100,
        )
        assert [item["seq"] for item in combined["events"]] == [8, 5, 4, 2]
        assert combined["filters"] == {
            "type": None,
            "actor": None,
            "types": ["branch.created", "leaf.claimed", "output.created"],
            "actors": ["reviewer-b", "writer-a"],
            "entity_type": None,
            "entity_id": None,
            "since": None,
            "until": None,
            "after_seq": None,
            "before_seq": None,
        }
        assert tree.event_list(event_types=["unknown.event"])["events"] == []
        assert tree.event_list(actors=["nobody"])["events"] == []
    finally:
        tree.close()


def test_event_list_filters_by_sanitized_entity_type_and_id_before_paging(
    workspace, db_path, clock
):
    data = _seed_events(workspace, db_path, clock)
    tree = TaskTree.open(db_path, actor="reader", clock=clock)
    try:
        claim_events = tree.event_list(entity_type="leaf")
        assert [item["seq"] for item in claim_events["events"]] == [4]
        assert claim_events["events"][0]["entity_id"] == data["leaf_id"]
        assert claim_events["filters"] == {
            "type": None,
            "actor": None,
            "types": [],
            "actors": [],
            "entity_type": "leaf",
            "entity_id": None,
            "since": None,
            "until": None,
            "after_seq": None,
            "before_seq": None,
        }

        output_events = tree.event_list(entity_id=data["output_id"])
        assert [item["seq"] for item in output_events["events"]] == [5]
        assert output_events["events"][0]["entity_type"] == "output"

        leaf_history = tree.event_list(entity_id=data["leaf_id"], limit=2)
        assert [item["seq"] for item in leaf_history["events"]] == [6, 4]
        assert [item["entity_type"] for item in leaf_history["events"]] == ["node", "leaf"]
        assert leaf_history["next_before"] == 4
        assert leaf_history["filters"]["entity_id"] == data["leaf_id"]
        older = tree.event_list(
            entity_id=data["leaf_id"].upper(), limit=2, before_seq=leaf_history["next_before"]
        )
        assert [item["seq"] for item in older["events"]] == [3]
        assert older["filters"]["entity_id"] == data["leaf_id"]
        assert older["next_before"] is None

        combined = tree.event_list(
            entity_type="node",
            entity_id=data["leaf_id"],
            event_types=("leaf.finished", "leaf.created"),
            actors=["writer-a"],
        )
        assert [item["seq"] for item in combined["events"]] == [6, 3]
        assert combined["filters"] == {
            "type": None,
            "actor": None,
            "types": ["leaf.finished", "leaf.created"],
            "actors": ["writer-a"],
            "entity_type": "node",
            "entity_id": data["leaf_id"],
            "since": None,
            "until": None,
            "after_seq": None,
            "before_seq": None,
        }
        assert tree.event_list(entity_type="leaf", entity_id=data["output_id"])["events"] == []

        # Filters match the sanitized projection, never the raw event or claim columns.
        assert tree.event_list(entity_type="claim")["events"] == []
        credential_lookup = tree.event_list(entity_id=data["claim_id"])
        assert credential_lookup["events"] == []
        assert credential_lookup["next_before"] is None
        assert tree.event_list(entity_type="unknown")["events"] == []
        assert tree.event_list(entity_id="00000000-0000-4000-8000-000000000000")["events"] == []
    finally:
        tree.close()


def test_event_list_keeps_history_when_entity_is_archived(workspace, db_path, clock):
    data = _seed_events(workspace, db_path, clock)
    tree = TaskTree.open(db_path, actor="archivist", clock=clock)
    try:
        archived = tree.branch_archive(data["branch_id"])
        assert archived["archived_at"] is not None
        before = tree.export_snapshot()["data"]
        listed = tree.event_list(limit=100)
        assert listed["next_before"] is None
        assert len(listed["events"]) == 9
        branch_events = [
            event for event in listed["events"] if event["entity_id"] == data["branch_id"]
        ]
        assert {event["type"] for event in branch_events} >= {"branch.created", "branch.archived"}
        claim_event = next(event for event in listed["events"] if event["type"] == "leaf.claimed")
        assert claim_event["entity_type"] == "leaf"
        assert claim_event["entity_id"] == data["leaf_id"]
        archived_history = tree.event_list(
            entity_type="node", entity_id=data["branch_id"], event_types=["branch.archived"]
        )
        assert [event["type"] for event in archived_history["events"]] == ["branch.archived"]
        assert tree.export_snapshot()["data"] == before
    finally:
        tree.close()


@pytest.mark.parametrize(
    ("kwargs", "field"),
    [
        ({"limit": 0}, "limit"),
        ({"limit": 101}, "limit"),
        ({"limit": True}, "limit"),
        ({"limit": "2"}, "limit"),
        ({"before_seq": 0}, "before_seq"),
        ({"before_seq": -3}, "before_seq"),
        ({"before_seq": True}, "before_seq"),
        ({"before_seq": "3"}, "before_seq"),
        ({"event_type": ""}, "event_type"),
        ({"event_type": "x" * 65}, "event_type"),
        ({"event_type": 7}, "event_type"),
        ({"event_type": "leaf.claimed\nraw"}, "event_type"),
        ({"actor": ""}, "actor"),
        ({"actor": "x" * 129}, "actor"),
        ({"actor": 7}, "actor"),
        ({"actor": "writer-a\nraw"}, "actor"),
        ({"event_types": []}, "event_types"),
        ({"event_types": ()}, "event_types"),
        ({"event_types": "leaf.claimed"}, "event_types"),
        ({"event_types": ["leaf.claimed", 7]}, "event_types"),
        ({"event_types": [""]}, "event_types"),
        ({"event_types": ["x" * 65]}, "event_types"),
        ({"event_types": ["leaf.claimed\nraw"]}, "event_types"),
        ({"actors": []}, "actors"),
        ({"actors": set()}, "actors"),
        ({"actors": "writer-a"}, "actors"),
        ({"actors": ["writer-a", 7]}, "actors"),
        ({"actors": [""]}, "actors"),
        ({"actors": ["x" * 129]}, "actors"),
        ({"actors": ["writer-a\nraw"]}, "actors"),
        ({"event_type": "leaf.claimed", "event_types": ["branch.created"]}, "event_types"),
        ({"actor": "writer-a", "actors": ["reviewer-b"]}, "actors"),
        ({"entity_type": ""}, "entity_type"),
        ({"entity_type": "x" * 65}, "entity_type"),
        ({"entity_type": 7}, "entity_type"),
        ({"entity_type": "leaf\nraw"}, "entity_type"),
        ({"entity_id": ""}, "entity_id"),
        ({"entity_id": "not-a-uuid"}, "entity_id"),
        ({"entity_id": "x" * 129}, "entity_id"),
        ({"entity_id": 7}, "entity_id"),
        ({"entity_id": "00000000-0000-4000-8000-000000000000\nraw"}, "entity_id"),
    ],
)
def test_event_list_rejects_invalid_arguments(workspace, db_path, clock, kwargs, field):
    _seed_events(workspace, db_path, clock)
    tree = TaskTree.open(db_path, actor="reader", clock=clock)
    try:
        with pytest.raises(TaskTreeError) as invalid:
            tree.event_list(**kwargs)
        assert invalid.value.code == ErrorCode.INVALID_ARGUMENT
        assert invalid.value.details == {"field": field}
    finally:
        tree.close()


def test_history_cli_json_and_human_output_expose_no_payloads(
    workspace, db_path, clock, monkeypatch, capsys
):
    data = _seed_events(workspace, db_path, clock)
    monkeypatch.setenv("TASK_TREE_WORKSPACE", str(workspace))

    assert main(["history", "--limit", "3", "--json"]) == 0
    first = _json(capsys)
    assert first["command"] == "history"
    assert first["version"] == __version__
    assert first["workspace"] == str(workspace.resolve())
    assert first["schema_version"] == 3
    assert [item["seq"] for item in first["events"]] == [8, 7, 6]
    assert first["next_before"] == 6
    assert first["filters"] == {
        "type": None,
        "actor": None,
        "types": [],
        "actors": [],
        "entity_type": None,
        "entity_id": None,
        "since": None,
        "until": None,
        "after_seq": None,
        "before_seq": None,
    }
    text = json.dumps(first)
    assert data["claim_id"] not in text
    assert "PRIVATE-" not in text
    assert {"claim_id", "fence", "payload_json", "payload"}.isdisjoint(_all_keys(first))

    assert (
        main(
            [
                "history",
                str(workspace),
                "--actor",
                "writer-a",
                "--type",
                "leaf.claimed",
                "--json",
            ]
        )
        == 0
    )
    filtered = _json(capsys)
    assert [item["type"] for item in filtered["events"]] == ["leaf.claimed"]
    assert filtered["events"][0]["entity_id"] == data["leaf_id"]
    assert filtered["filters"] == {
        "type": "leaf.claimed",
        "actor": "writer-a",
        "types": ["leaf.claimed"],
        "actors": ["writer-a"],
        "entity_type": None,
        "entity_id": None,
        "since": None,
        "until": None,
        "after_seq": None,
        "before_seq": None,
    }
    assert filtered["next_before"] is None

    assert main(["history", str(workspace), "--limit", "2"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    output = captured.out
    assert output.splitlines()[0] == f"task-tree history {__version__}"
    assert "Project: Audit (schema v3)" in output
    assert "Events: 2 shown (newest first, metadata only, payloads omitted)" in output
    assert "- #8 2026-01-01T00:00:00.000Z branch.created by reviewer-b" in output
    assert "  node " + data["reviewer_branch_id"] in output
    assert "- #7 2026-01-01T00:00:00.000Z sediment.created by writer-a" in output
    assert "  sediment " + data["sediment_id"] in output
    assert "#6 " not in output
    assert "Next page: --before 7" in output
    assert data["claim_id"] not in output
    assert "PRIVATE-" not in output

    assert main(["history", str(workspace), "--type", "leaf.claimed"]) == 0
    human = capsys.readouterr().out
    assert "Filters: type=leaf.claimed" in human
    assert "- #4 2026-01-01T00:00:00.000Z leaf.claimed by writer-a" in human
    assert "  leaf " + data["leaf_id"] in human

    common = [
        "history",
        str(workspace),
        "--type",
        "branch.created",
        "--type",
        "leaf.claimed",
        "--type",
        "output.created",
        "--actor",
        "writer-a",
        "--actor",
        "reviewer-b",
        "--limit",
        "2",
        "--json",
    ]
    assert main(common) == 0
    combined = _json(capsys)
    assert [item["seq"] for item in combined["events"]] == [8, 5]
    assert combined["next_before"] == 5
    assert combined["filters"] == {
        "type": None,
        "actor": None,
        "types": ["branch.created", "leaf.claimed", "output.created"],
        "actors": ["writer-a", "reviewer-b"],
        "entity_type": None,
        "entity_id": None,
        "since": None,
        "until": None,
        "after_seq": None,
        "before_seq": None,
    }
    assert {"claim_id", "fence", "payload_json", "payload"}.isdisjoint(_all_keys(combined))
    assert data["claim_id"] not in json.dumps(combined)
    assert main([*common[:2], "--before", "5", *common[2:]]) == 0
    older = _json(capsys)
    assert [item["seq"] for item in older["events"]] == [4, 2]
    assert older["next_before"] is None

    assert (
        main(
            [
                "history",
                str(workspace),
                "--type",
                "branch.created",
                "--type",
                "output.created",
                "--actor",
                "reviewer-b",
            ]
        )
        == 0
    )
    repeated_human = capsys.readouterr().out
    assert "Filters: types=branch.created,output.created, actor=reviewer-b" in repeated_human
    assert "- #8 " in repeated_human
    assert "- #2 " not in repeated_human

    assert (
        main(
            [
                "history",
                str(workspace),
                "--entity-type",
                "leaf",
                "--entity-id",
                data["leaf_id"],
                "--actor",
                "writer-a",
                "--json",
            ]
        )
        == 0
    )
    entity_scoped = _json(capsys)
    assert [item["seq"] for item in entity_scoped["events"]] == [4]
    assert entity_scoped["filters"] == {
        "type": None,
        "actor": "writer-a",
        "types": [],
        "actors": ["writer-a"],
        "entity_type": "leaf",
        "entity_id": data["leaf_id"],
        "since": None,
        "until": None,
        "after_seq": None,
        "before_seq": None,
    }
    assert data["claim_id"] not in json.dumps(entity_scoped)
    assert "PRIVATE-" not in json.dumps(entity_scoped)
    assert {"claim_id", "fence", "payload_json", "payload"}.isdisjoint(_all_keys(entity_scoped))

    assert (
        main(
            ["history", str(workspace), "--entity-type", "output", "--entity-id", data["output_id"]]
        )
        == 0
    )
    entity_human = capsys.readouterr().out
    assert f"Filters: entity_type=output, entity_id={data['output_id']}" in entity_human
    assert "- #5 " in entity_human
    assert "- #4 " not in entity_human

    assert (
        main(["history", str(workspace), "--entity-id", data["leaf_id"], "--limit", "2", "--json"])
        == 0
    )
    entity_page = _json(capsys)
    assert [item["seq"] for item in entity_page["events"]] == [6, 4]
    assert entity_page["next_before"] == 4


def test_history_cli_errors_and_missing_workspace(workspace, db_path, clock, capsys, tmp_path):
    _seed_events(workspace, db_path, clock)
    assert main(["history", str(workspace), "--limit", "0", "--json"]) == 1
    invalid = _json(capsys)
    assert invalid["ok"] is False
    assert invalid["error"]["code"] == "INVALID_ARGUMENT"
    assert invalid["error"]["message"] == "limit must be at least 1."
    assert invalid["error"]["details"] == {"field": "limit"}
    assert main(["history", str(workspace), "--before", "0"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "error [INVALID_ARGUMENT]" in captured.err
    assert main(["history", str(workspace), "--actor", "writer-a", "--actor", "", "--json"]) == 1
    blank_actor = _json(capsys)
    assert blank_actor["error"]["code"] == "INVALID_ARGUMENT"
    assert blank_actor["error"]["details"] == {"field": "actors"}
    assert main(["history", str(workspace), "--entity-id", "not-a-uuid", "--json"]) == 1
    invalid_entity_id = _json(capsys)
    assert invalid_entity_id["error"]["code"] == "INVALID_ARGUMENT"
    assert invalid_entity_id["error"]["details"] == {"field": "entity_id"}
    assert main(["history", str(workspace), "--entity-type", "", "--json"]) == 1
    invalid_entity_type = _json(capsys)
    assert invalid_entity_type["error"]["code"] == "INVALID_ARGUMENT"
    assert invalid_entity_type["error"]["details"] == {"field": "entity_type"}

    missing = tmp_path / "missing-history-workspace"
    assert main(["history", str(missing), "--json"]) == 1
    absent = _json(capsys)
    assert absent["ok"] is False
    assert absent["error"]["code"] == "NOT_FOUND"
    assert not (missing / ".task-tree").exists()
    assert main(["history", str(missing)]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "error [NOT_FOUND]" in captured.err
    assert not (missing / ".task-tree").exists()


def test_event_list_filters_by_half_open_time_window_before_paging(workspace, db_path, clock):
    clock.set(datetime(2026, 3, 1, 10, 0, 0, tzinfo=timezone.utc))
    initialized = TaskTree.initialize(workspace, actor="owner", project_name="Window", clock=clock)
    root_id = initialized["project"]["root_node_id"]
    with TaskTree.open(db_path, actor="owner", clock=clock) as tree:
        clock.set(datetime(2026, 3, 1, 10, 1, 0, tzinfo=timezone.utc))
        branch = tree.branch_add(root_id, title="Timed work")
        clock.set(datetime(2026, 3, 1, 10, 2, 0, tzinfo=timezone.utc))
        leaf = tree.leaf_add(branch["id"], title="Reviewed change")
        clock.set(datetime(2026, 3, 1, 10, 3, 0, tzinfo=timezone.utc))
        claim = tree.leaf_claim(leaf["id"])
        clock.set(datetime(2026, 3, 1, 10, 4, 0, tzinfo=timezone.utc))
        tree.leaf_finish(
            leaf["id"],
            claim_id=claim["claim_id"],
            fence=claim["fence"],
            outcome="done",
            closing_note="Finished inside the test.",
        )
        before = tree.export_snapshot()["data"]

        window = tree.event_list(
            since="2026-03-01T10:01:00Z",
            until="2026-03-01T18:04:00+08:00",
            limit=100,
        )
        assert [event["seq"] for event in window["events"]] == [4, 3, 2]
        assert [event["type"] for event in window["events"]] == [
            "leaf.claimed",
            "leaf.created",
            "branch.created",
        ]
        assert window["filters"]["since"] == "2026-03-01T10:01:00.000Z"
        assert window["filters"]["until"] == "2026-03-01T10:04:00.000Z"
        assert window["next_before"] is None
        fractional = tree.event_list(since="2026-03-01T18:01:00.123987+08:00", limit=1)
        assert fractional["filters"]["since"] == "2026-03-01T10:01:00.123Z"

        first = tree.event_list(since="2026-03-01T10:01:00Z", until="2026-03-01T10:04:00Z", limit=1)
        assert [event["seq"] for event in first["events"]] == [4]
        assert first["next_before"] == 4
        second = tree.event_list(
            since="2026-03-01T10:01:00Z",
            until="2026-03-01T10:04:00Z",
            before_seq=first["next_before"],
            limit=1,
        )
        assert [event["seq"] for event in second["events"]] == [3]
        assert second["next_before"] == 3
        third = tree.event_list(
            since="2026-03-01T10:01:00Z",
            until="2026-03-01T10:04:00Z",
            before_seq=second["next_before"],
            limit=1,
        )
        assert [event["seq"] for event in third["events"]] == [2]
        assert third["next_before"] is None

        assert [
            event["seq"] for event in tree.event_list(since="2026-03-01T18:02:00+08:00")["events"]
        ] == [5, 4, 3]
        assert [
            event["seq"] for event in tree.event_list(until="2026-03-01T10:03:00Z")["events"]
        ] == [3, 2, 1]
        assert [
            event["seq"] for event in tree.event_list(since="2026-03-01T10:04:00Z")["events"]
        ] == [5]
        assert (
            tree.event_list(since="2026-03-01T10:02:00Z", until="2026-03-01T10:02:00Z")["events"]
            == []
        )

        combined = tree.event_list(
            since="2026-03-01T10:01:00Z",
            until="2026-03-01T10:04:00Z",
            event_type="leaf.claimed",
            actor="owner",
            entity_type="leaf",
            entity_id=leaf["id"],
        )
        assert [event["seq"] for event in combined["events"]] == [4]
        assert combined["filters"] == {
            "type": "leaf.claimed",
            "actor": "owner",
            "types": ["leaf.claimed"],
            "actors": ["owner"],
            "entity_type": "leaf",
            "entity_id": leaf["id"],
            "since": "2026-03-01T10:01:00.000Z",
            "until": "2026-03-01T10:04:00.000Z",
            "after_seq": None,
            "before_seq": None,
        }
        assert (
            tree.event_list(
                since="2026-03-01T10:01:00Z",
                until="2026-03-01T10:04:00Z",
                event_type="leaf.claimed",
                actor="owner",
            )["events"][0]["seq"]
            == 4
        )
        assert (
            tree.event_list(
                since="2026-03-01T10:01:00Z",
                until="2026-03-01T10:04:00Z",
                entity_type="leaf",
            )["events"][0]["seq"]
            == 4
        )
        assert tree.export_snapshot()["data"] == before


@pytest.mark.parametrize(
    ("kwargs", "field"),
    [
        ({"since": "2026-03-01T10:00:00"}, "since"),
        ({"until": "2026-03-01"}, "until"),
        ({"since": "not-a-timestamp"}, "since"),
        ({"until": ""}, "until"),
        ({"since": 123}, "since"),
        ({"until": "2026-03-01T10:00:00.000" + "Z" * 70}, "until"),
        (
            {
                "since": "2026-03-01T10:00:00.001Z",
                "until": "2026-03-01T10:00:00.000Z",
            },
            "until",
        ),
    ],
)
def test_event_list_rejects_invalid_time_windows(workspace, db_path, clock, kwargs, field):
    _seed_events(workspace, db_path, clock)
    with TaskTree.open(db_path, actor="reader", clock=clock) as tree:
        with pytest.raises(TaskTreeError) as invalid:
            tree.event_list(**kwargs)
        assert invalid.value.code == ErrorCode.INVALID_ARGUMENT
        assert invalid.value.details == {"field": field}


def test_history_cli_time_window_json_human_and_errors(
    workspace, db_path, clock, monkeypatch, capsys
):
    data = _seed_events(workspace, db_path, clock)
    monkeypatch.setenv("TASK_TREE_WORKSPACE", str(workspace))
    assert (
        main(
            [
                "history",
                "--since",
                "2026-01-01T08:00:00+08:00",
                "--until",
                "2026-01-01T00:00:00.001Z",
                "--limit",
                "2",
                "--json",
            ]
        )
        == 0
    )
    first = _json(capsys)
    assert [event["seq"] for event in first["events"]] == [8, 7]
    assert first["next_before"] == 7
    assert first["filters"] == {
        "type": None,
        "actor": None,
        "types": [],
        "actors": [],
        "entity_type": None,
        "entity_id": None,
        "since": "2026-01-01T00:00:00.000Z",
        "until": "2026-01-01T00:00:00.001Z",
        "after_seq": None,
        "before_seq": None,
    }
    serialized = json.dumps(first)
    assert data["claim_id"] not in serialized
    assert "PRIVATE-" not in serialized
    assert {"claim_id", "fence", "payload_json", "payload"}.isdisjoint(_all_keys(first))

    assert (
        main(
            [
                "history",
                "--since",
                "2026-01-01T00:00:00Z",
                "--until",
                "2026-01-01T00:00:00.001Z",
                "--before",
                "7",
                "--json",
            ]
        )
        == 0
    )
    older = _json(capsys)
    assert [event["seq"] for event in older["events"]] == [6, 5, 4, 3, 2, 1]
    assert older["next_before"] is None

    assert (
        main(
            [
                "history",
                "--since",
                "2026-01-01T08:00:00+08:00",
                "--until",
                "2026-01-01T00:00:00.000Z",
            ]
        )
        == 0
    )
    empty = capsys.readouterr().out
    assert "Filters: since=2026-01-01T00:00:00.000Z, until=2026-01-01T00:00:00.000Z" in empty
    assert "Events: 0 shown" in empty
    assert "#8 " not in empty

    assert (
        main(
            [
                "history",
                "--since",
                "2026-01-01T08:00:00+08:00",
                "--until",
                "2026-01-01T00:00:00.001Z",
                "--limit",
                "2",
            ]
        )
        == 0
    )
    human = capsys.readouterr().out
    assert "Filters: since=2026-01-01T00:00:00.000Z, until=2026-01-01T00:00:00.001Z" in human
    assert "- #8 " in human
    assert "- #6 " not in human
    assert "Next page: --before 7" in human
    assert data["claim_id"] not in human
    assert "PRIVATE-" not in human

    assert main(["history", "--since", "2026-01-01T00:00:00", "--json"]) == 1
    invalid_since = _json(capsys)
    assert invalid_since["error"]["code"] == "INVALID_ARGUMENT"
    assert invalid_since["error"]["details"] == {"field": "since"}
    assert (
        main(
            [
                "history",
                "--since",
                "2026-01-01T00:00:01Z",
                "--until",
                "2026-01-01T00:00:00.001Z",
                "--json",
            ]
        )
        == 1
    )
    reversed_window = _json(capsys)
    assert reversed_window["error"]["code"] == "INVALID_ARGUMENT"
    assert reversed_window["error"]["message"] == "since must not be later than until."
    assert reversed_window["error"]["details"] == {"field": "until"}
    assert main(["history", "--until", "not-a-timestamp"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "error [INVALID_ARGUMENT]" in captured.err
    assert "until must be an ISO 8601 timestamp" in captured.err


def test_event_list_after_seq_is_strict_lower_bound_and_composes_before_paging(
    workspace, db_path, clock
):
    data = _seed_events(workspace, db_path, clock)
    tree = TaskTree.open(db_path, actor="reader", clock=clock)
    try:
        before = tree.export_snapshot()["data"]
        from_three = tree.event_list(after_seq=3)
        assert [item["seq"] for item in from_three["events"]] == [8, 7, 6, 5, 4]
        assert from_three["filters"]["after_seq"] == 3
        assert from_three["next_before"] is None
        assert [item["seq"] for item in tree.event_list(after_seq=0)["events"]] == [
            8,
            7,
            6,
            5,
            4,
            3,
            2,
            1,
        ]
        assert tree.event_list(after_seq=8)["events"] == []
        assert [item["seq"] for item in tree.event_list(after_seq=8, before_seq=8)["events"]] == []

        first = tree.event_list(after_seq=2, before_seq=7, limit=2)
        assert [item["seq"] for item in first["events"]] == [6, 5]
        assert first["filters"]["after_seq"] == 2
        assert first["next_before"] == 5
        second = tree.event_list(
            after_seq=first["filters"]["after_seq"],
            before_seq=first["next_before"],
            limit=2,
        )
        assert [item["seq"] for item in second["events"]] == [4, 3]
        assert second["next_before"] is None

        narrowed = tree.event_list(
            after_seq=2,
            before_seq=8,
            actor="writer-a",
            event_type="leaf.claimed",
            entity_type="leaf",
            entity_id=data["leaf_id"],
        )
        assert [item["seq"] for item in narrowed["events"]] == [4]
        assert narrowed["events"][0]["type"] == "leaf.claimed"
        assert data["claim_id"] not in json.dumps(narrowed)
        assert {"claim_id", "fence", "payload_json", "payload"}.isdisjoint(set(_all_keys(narrowed)))
        assert tree.export_snapshot()["data"] == before
    finally:
        tree.close()


@pytest.mark.parametrize("after_seq", [-1, True, 1.5, "1"])
def test_event_list_rejects_invalid_after_seq(workspace, db_path, clock, after_seq):
    _seed_events(workspace, db_path, clock)
    tree = TaskTree.open(db_path, actor="reader", clock=clock)
    try:
        with pytest.raises(TaskTreeError) as caught:
            tree.event_list(after_seq=after_seq)
        assert caught.value.code == ErrorCode.INVALID_ARGUMENT
        assert caught.value.details == {"field": "after_seq"}
    finally:
        tree.close()


def test_event_list_rejects_reversed_sequence_window(workspace, db_path, clock):
    _seed_events(workspace, db_path, clock)
    tree = TaskTree.open(db_path, actor="reader", clock=clock)
    try:
        with pytest.raises(TaskTreeError) as caught:
            tree.event_list(after_seq=5, before_seq=4)
        assert caught.value.code == ErrorCode.INVALID_ARGUMENT
        assert caught.value.message == "after_seq must not be greater than before_seq."
        assert caught.value.details == {"field": "before_seq"}
        assert tree.event_list(after_seq=4, before_seq=4)["events"] == []
    finally:
        tree.close()


def test_history_cli_after_seq_json_human_pagination_and_errors(
    workspace, db_path, clock, capsys, monkeypatch
):
    data = _seed_events(workspace, db_path, clock)
    monkeypatch.setenv("TASK_TREE_WORKSPACE", str(workspace))
    assert main(["history", "--after", "2", "--before", "7", "--limit", "2", "--json"]) == 0
    first = _json(capsys)
    assert first["command"] == "history"
    assert first["version"] == __version__
    assert [event["seq"] for event in first["events"]] == [6, 5]
    assert first["next_before"] == 5
    assert first["filters"] == {
        "type": None,
        "actor": None,
        "types": [],
        "actors": [],
        "entity_type": None,
        "entity_id": None,
        "since": None,
        "until": None,
        "after_seq": 2,
        "before_seq": 7,
    }
    serialized = json.dumps(first)
    assert data["claim_id"] not in serialized
    assert "PRIVATE-" not in serialized

    assert main(["history", "--after", "2", "--before", "5"]) == 0
    human = capsys.readouterr().out
    assert "Filters: after_seq=2, before_seq=5" in human
    assert "- #4 " in human
    assert "- #5 " not in human
    assert data["claim_id"] not in human
    assert "PRIVATE-" not in human

    assert main(["history", "--after", "8"]) == 0
    empty = capsys.readouterr().out
    assert "Filters: after_seq=8" in empty
    assert "Events: 0 shown" in empty

    assert main(["history", "--after", "-1", "--json"]) == 1
    invalid = _json(capsys)
    assert invalid["error"]["code"] == "INVALID_ARGUMENT"
    assert invalid["error"]["details"] == {"field": "after_seq"}
    assert main(["history", "--after", "5", "--before", "4"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "after_seq must not be greater than before_seq." in captured.err


def test_event_list_ascending_order_replays_forward_with_next_after(workspace, db_path, clock):
    data = _seed_events(workspace, db_path, clock)
    tree = TaskTree.open(db_path, actor="reader", clock=clock)
    try:
        before = tree.export_snapshot()["data"]
        newest = tree.event_list(limit=2)
        assert newest["order"] == "desc"
        assert [item["seq"] for item in newest["events"]] == [8, 7]
        assert newest["next_before"] == 7
        assert newest["next_after"] is None

        oldest = tree.event_list(limit=3, order="asc")
        assert oldest["order"] == "asc"
        assert [item["seq"] for item in oldest["events"]] == [1, 2, 3]
        assert oldest["next_before"] is None
        assert oldest["next_after"] == 3
        middle = tree.event_list(
            limit=3,
            order=oldest["order"],
            after_seq=oldest["next_after"],
        )
        assert [item["seq"] for item in middle["events"]] == [4, 5, 6]
        assert middle["next_after"] == 6
        newest_page = tree.event_list(
            limit=3,
            order=middle["order"],
            after_seq=middle["next_after"],
        )
        assert [item["seq"] for item in newest_page["events"]] == [7, 8]
        assert newest_page["next_after"] is None
        assert newest_page["next_before"] is None

        bounded = tree.event_list(limit=2, order="asc", after_seq=2, before_seq=8)
        replay = list(bounded["events"])
        while bounded["next_after"] is not None:
            bounded = tree.event_list(
                limit=2,
                order="asc",
                after_seq=bounded["next_after"],
                before_seq=8,
            )
            replay.extend(bounded["events"])
        assert [item["seq"] for item in replay] == [3, 4, 5, 6, 7]
        assert bounded["next_after"] is None
        assert tree.event_list(order="asc", after_seq=8, before_seq=8)["events"] == []

        filtered = tree.event_list(
            limit=1,
            order="asc",
            after_seq=2,
            before_seq=8,
            actor="writer-a",
            event_type="leaf.claimed",
            entity_type="leaf",
            entity_id=data["leaf_id"],
        )
        assert [item["seq"] for item in filtered["events"]] == [4]
        assert filtered["events"][0]["type"] == "leaf.claimed"
        assert filtered["next_after"] is None
        assert data["claim_id"] not in json.dumps(filtered)
        assert {"claim_id", "fence", "payload_json", "payload"}.isdisjoint(set(_all_keys(filtered)))
        assert tree.export_snapshot()["data"] == before
    finally:
        tree.close()


@pytest.mark.parametrize("order", [None, "", "ASC", "ascending", " asc ", True, 1, ["asc"]])
def test_event_list_rejects_invalid_order(workspace, db_path, clock, order):
    _seed_events(workspace, db_path, clock)
    tree = TaskTree.open(db_path, actor="reader", clock=clock)
    try:
        with pytest.raises(TaskTreeError) as caught:
            tree.event_list(order=order)
        assert caught.value.code == ErrorCode.INVALID_ARGUMENT
        assert caught.value.details == {"field": "order"}
    finally:
        tree.close()


def test_history_cli_order_json_human_pagination_and_errors(
    workspace, db_path, clock, capsys, monkeypatch
):
    data = _seed_events(workspace, db_path, clock)
    monkeypatch.setenv("TASK_TREE_WORKSPACE", str(workspace))
    assert (
        main(
            [
                "history",
                "--order",
                "asc",
                "--after",
                "2",
                "--before",
                "8",
                "--limit",
                "2",
                "--json",
            ]
        )
        == 0
    )
    first = _json(capsys)
    assert first["command"] == "history"
    assert first["version"] == __version__
    assert first["order"] == "asc"
    assert [event["seq"] for event in first["events"]] == [3, 4]
    assert first["next_after"] == 4
    assert first["next_before"] is None
    assert first["filters"] == {
        "type": None,
        "actor": None,
        "types": [],
        "actors": [],
        "entity_type": None,
        "entity_id": None,
        "since": None,
        "until": None,
        "after_seq": 2,
        "before_seq": 8,
    }
    serialized = json.dumps(first)
    assert data["claim_id"] not in serialized
    assert "PRIVATE-" not in serialized

    assert (
        main(
            [
                "history",
                "--order",
                "asc",
                "--after",
                str(first["next_after"]),
                "--before",
                "8",
                "--limit",
                "2",
                "--json",
            ]
        )
        == 0
    )
    second = _json(capsys)
    assert [event["seq"] for event in second["events"]] == [5, 6]
    assert second["next_after"] == 6
    assert second["filters"]["after_seq"] == 4

    assert (
        main(
            [
                "history",
                "--order",
                "asc",
                "--after",
                str(second["next_after"]),
                "--before",
                "8",
                "--limit",
                "2",
                "--json",
            ]
        )
        == 0
    )
    last = _json(capsys)
    assert [event["seq"] for event in last["events"]] == [7]
    assert last["next_after"] is None
    assert last["next_before"] is None

    assert main(["history", "--order", "asc", "--limit", "3"]) == 0
    human = capsys.readouterr().out
    assert "Events: 3 shown (oldest first, metadata only, payloads omitted)" in human
    assert "- #1 " in human and "- #2 " in human and "- #3 " in human
    assert "Next page: --after 3 --order asc" in human
    assert "Next page: --before" not in human
    assert data["claim_id"] not in human
    assert "PRIVATE-" not in human

    assert main(["history", "--limit", "2"]) == 0
    default_human = capsys.readouterr().out
    assert "Events: 2 shown (newest first, metadata only, payloads omitted)" in default_human
    assert "Next page: --before 7" in default_human

    assert main(["history", "--order", "sideways", "--json"]) == 1
    invalid = _json(capsys)
    assert invalid["error"]["code"] == "INVALID_ARGUMENT"
    assert invalid["error"]["details"] == {"field": "order"}
    assert main(["history", "--order", "sideways"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "order must be 'asc' or 'desc'." in captured.err


def test_history_filters_echo_effective_bounds_in_both_directions(
    workspace, db_path, clock, monkeypatch, capsys
):
    data = _seed_events(workspace, db_path, clock)
    monkeypatch.setenv("TASK_TREE_WORKSPACE", str(workspace))
    with TaskTree.open(db_path, actor="reader", clock=clock) as tree:
        first = tree.event_list(after_seq=2, before_seq=8, limit=2)
        assert [event["seq"] for event in first["events"]] == [7, 6]
        assert first["next_before"] == 6
        assert first["filters"]["after_seq"] == 2
        assert first["filters"]["before_seq"] == 8

        second = tree.event_list(after_seq=2, before_seq=first["next_before"], limit=2)
        assert [event["seq"] for event in second["events"]] == [5, 4]
        assert second["filters"]["after_seq"] == 2
        assert second["filters"]["before_seq"] == 6

        ascending = tree.event_list(order="asc", after_seq=2, before_seq=8, limit=2)
        assert [event["seq"] for event in ascending["events"]] == [3, 4]
        assert ascending["next_after"] == 4
        assert ascending["filters"]["after_seq"] == 2
        assert ascending["filters"]["before_seq"] == 8

        next_ascending = tree.event_list(
            order="asc", after_seq=ascending["next_after"], before_seq=8, limit=2
        )
        assert [event["seq"] for event in next_ascending["events"]] == [5, 6]
        assert next_ascending["filters"]["after_seq"] == 4
        assert next_ascending["filters"]["before_seq"] == 8
        assert tree.event_list(before_seq=5)["filters"]["before_seq"] == 5
        assert tree.event_list()["filters"]["before_seq"] is None

    assert main(["history", "--after", "2", "--before", "5"]) == 0
    bounded_desc = capsys.readouterr().out
    assert "Filters: after_seq=2, before_seq=5" in bounded_desc
    assert "Next page:" not in bounded_desc

    assert main(["history", "--order", "asc", "--after", "2", "--before", "8", "--limit", "2"]) == 0
    bounded_asc = capsys.readouterr().out
    assert "Filters: after_seq=2, before_seq=8" in bounded_asc
    assert "Next page: --after 4 --order asc" in bounded_asc
    assert data["claim_id"] not in bounded_desc + bounded_asc
    assert "PRIVATE-" not in bounded_desc + bounded_asc
