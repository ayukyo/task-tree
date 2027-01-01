from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timedelta, timezone

import pytest

from task_tree import TaskTree, __version__
from task_tree.cli import _print_leaves, main


def _json(capsys) -> dict:
    return json.loads(capsys.readouterr().out)


def _database_counts(db_path) -> dict[str, int]:
    with sqlite3.connect(db_path) as conn:
        return {
            table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            for table in ("nodes", "claims", "outputs", "sediments", "events")
        }


def test_leaves_json_filters_pagination_and_preserves_state(workspace, db_path, capsys):
    initialized = TaskTree.initialize(workspace, actor="owner", project_name="CLI Leaves")
    root_id = initialized["project"]["root_node_id"]
    tree = TaskTree.open(db_path, actor="owner")
    try:
        branch_a = tree.branch_add(root_id, title="Branch A")
        nested = tree.branch_add(branch_a["id"], title="Nested A")
        branch_b = tree.branch_add(root_id, title="Branch B")
        archived_branch = tree.branch_add(root_id, title="Archived branch")

        open_leaf = tree.leaf_add(branch_a["id"], title="Ready leaf")
        owner_leaf = tree.leaf_add(nested["id"], title="Owner active leaf")
        owner_claim = tree.leaf_claim(owner_leaf["id"])
        blocked_leaf = tree.leaf_add(branch_a["id"], title="Blocked leaf")
        tree.leaf_block(blocked_leaf["id"], reason="Waiting for hardware")
        alice_leaf = tree.leaf_add(branch_b["id"], title="Alice active leaf")
        alice_tree = TaskTree.open(db_path, actor="alice")
        try:
            alice_claim = alice_tree.leaf_claim(alice_leaf["id"])
        finally:
            alice_tree.close()
        archived_leaf = tree.leaf_add(archived_branch["id"], title="Archived leaf")
        tree.branch_archive(archived_branch["id"])
        before_list = tree.leaf_list(include_archived=True)
    finally:
        tree.close()
    expected_all = [leaf["id"] for leaf in before_list["leaves"] if not leaf["archived"]]
    branch_expected = [
        leaf["id"]
        for leaf in before_list["leaves"]
        if leaf["id"] in {open_leaf["id"], owner_leaf["id"], blocked_leaf["id"]}
    ]
    before_counts = _database_counts(db_path)

    assert main(["leaves", str(workspace), "--json"]) == 0
    payload = _json(capsys)
    assert payload["command"] == "leaves"
    assert payload["version"] == __version__
    assert payload["workspace"] == str(workspace.resolve())
    assert payload["project"]["name"] == "CLI Leaves"
    assert payload["schema_version"] == 3
    assert payload["total_matches"] == 4
    assert [leaf["id"] for leaf in payload["leaves"]] == expected_all
    assert payload["truncated"] is False
    assert payload["next_cursor"] is None

    by_id = {leaf["id"]: leaf for leaf in payload["leaves"]}
    assert by_id[owner_leaf["id"]]["active_claim"] == {
        "actor": "owner",
        "expires_at": owner_claim["expires_at"],
    }
    assert by_id[alice_leaf["id"]]["active_claim"] == {
        "actor": "alice",
        "expires_at": alice_claim["expires_at"],
    }
    assert "claim_id" not in by_id[owner_leaf["id"]]["active_claim"]
    assert "fence" not in by_id[owner_leaf["id"]]["active_claim"]

    assert main(["leaves", str(workspace), "--status", "open", "--json"]) == 0
    open_only = _json(capsys)
    assert [leaf["id"] for leaf in open_only["leaves"]] == [open_leaf["id"]]
    assert open_only["filters"] == {
        "status": "open",
        "statuses": ["open"],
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

    assert (
        main(
            [
                "leaves",
                str(workspace),
                "--status",
                "blocked",
                "--status",
                "open",
                "--status",
                "blocked",
                "--json",
            ]
        )
        == 0
    )
    unfinished = _json(capsys)
    assert [leaf["id"] for leaf in unfinished["leaves"]] == [open_leaf["id"], blocked_leaf["id"]]
    assert unfinished["total_matches"] == 2
    assert unfinished["filters"] == {
        "status": None,
        "statuses": ["open", "blocked"],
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
    assert (
        main(
            [
                "leaves",
                str(workspace),
                "--status",
                "open",
                "--status",
                "blocked",
                "--limit",
                "1",
                "--json",
            ]
        )
        == 0
    )
    multi_page = _json(capsys)
    assert [leaf["id"] for leaf in multi_page["leaves"]] == [open_leaf["id"]]
    assert multi_page["total_matches"] == 2
    assert multi_page["truncated"] is True
    assert (
        main(
            [
                "leaves",
                str(workspace),
                "--status",
                "open",
                "--status",
                "blocked",
                "--limit",
                "1",
                "--cursor",
                multi_page["next_cursor"],
                "--json",
            ]
        )
        == 0
    )
    assert [leaf["id"] for leaf in _json(capsys)["leaves"]] == [blocked_leaf["id"]]

    assert main(["leaves", str(workspace), "--claimed-by", "alice", "--json"]) == 0
    alice_only = _json(capsys)
    assert [leaf["id"] for leaf in alice_only["leaves"]] == [alice_leaf["id"]]

    assert main(["leaves", str(workspace), "--branch", branch_a["id"], "--json"]) == 0
    branch_scope = _json(capsys)
    assert [leaf["id"] for leaf in branch_scope["leaves"]] == branch_expected

    assert (
        main(
            [
                "leaves",
                str(workspace),
                "--branch",
                nested["id"],
                "--status",
                "blocked",
                "--json",
            ]
        )
        == 0
    )
    assert _json(capsys)["leaves"] == []

    assert main(["leaves", str(workspace), "--limit", "2", "--json"]) == 0
    first_page = _json(capsys)
    assert [leaf["id"] for leaf in first_page["leaves"]] == expected_all[:2]
    assert first_page["total_matches"] == 4
    assert first_page["truncated"] is True
    cursor = first_page["next_cursor"]
    assert cursor

    assert main(["leaves", str(workspace), "--limit", "2", "--cursor", cursor, "--json"]) == 0
    second_page = _json(capsys)
    assert [leaf["id"] for leaf in second_page["leaves"]] == expected_all[2:]
    assert second_page["truncated"] is False
    assert second_page["next_cursor"] is None

    assert (
        main(
            [
                "leaves",
                str(workspace),
                "--branch",
                archived_branch["id"],
                "--json",
            ]
        )
        == 1
    )
    archived_error = _json(capsys)
    assert archived_error["ok"] is False
    assert archived_error["error"]["code"] == "ARCHIVED"

    assert (
        main(
            [
                "leaves",
                str(workspace),
                "--branch",
                archived_branch["id"],
                "--include-archived",
                "--json",
            ]
        )
        == 0
    )
    archived_page = _json(capsys)
    assert [leaf["id"] for leaf in archived_page["leaves"]] == [archived_leaf["id"]]
    assert archived_page["leaves"][0]["archived"] is True
    assert archived_page["filters"]["include_archived"] is True

    assert main(["leaves", str(workspace), "--include-archived", "--json"]) == 0
    all_leaves = _json(capsys)
    assert len(all_leaves["leaves"]) == 5
    assert all_leaves["total_matches"] == 5
    assert _database_counts(db_path) == before_counts
    after_tree = TaskTree.open(db_path, actor="owner")
    try:
        assert after_tree.leaf_list(include_archived=True) == before_list
    finally:
        after_tree.close()


def test_leaves_created_at_json_human_lifecycle_and_read_only(workspace, db_path, clock, capsys):
    initialized = TaskTree.initialize(
        workspace, actor="owner", project_name="Created time CLI", clock=clock
    )
    root_id = initialized["project"]["root_node_id"]
    with TaskTree.open(db_path, actor="owner", clock=clock) as tree:
        branch = tree.branch_add(root_id, title="Queue parent")
        first = tree.leaf_add(branch["id"], title="First created leaf")
        clock.advance(seconds=90)
        second = tree.leaf_add(branch["id"], title="Second created leaf")
        clock.advance(seconds=90)
        tree.leaf_edit(first["id"], revision=first["revision"], title="Edited leaf")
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
    before_counts = _database_counts(db_path)
    assert main(["leaves", str(workspace), "--json"]) == 0
    payload = _json(capsys)
    assert payload["sort"] == "created"
    assert [leaf["id"] for leaf in payload["leaves"]] == [first["id"], second["id"]]
    by_id = {leaf["id"]: leaf for leaf in payload["leaves"]}
    for leaf_id in (first["id"], second["id"]):
        assert by_id[leaf_id]["created_at"] == stored[leaf_id]
    assert by_id[first["id"]]["created_at"] < by_id[first["id"]]["updated_at"]

    assert main(["leaves", str(workspace)]) == 0
    human = capsys.readouterr().out
    assert f"  created: {stored[first['id']]}" in human
    assert f"  created: {stored[second['id']]}" in human
    lines = [line for line in human.splitlines()]
    first_index = next(index for index, line in enumerate(lines) if f"- {first['id']} " in line)
    assert lines[first_index + 2].strip() == "branch: Queue parent"
    assert lines[first_index + 3] == f"  created: {stored[first['id']]}"
    assert lines[first_index + 4].startswith("  updated: ")

    assert main(["leaves", str(workspace), "--status", "done", "--json"]) == 0
    done = _json(capsys)
    assert [leaf["id"] for leaf in done["leaves"]] == [first["id"]]
    assert done["leaves"][0]["created_at"] == stored[first["id"]]
    assert _database_counts(db_path) == before_counts


def test_leaves_human_output_and_workspace_environment(workspace, db_path, monkeypatch, capsys):
    initialized = TaskTree.initialize(workspace, actor="owner", project_name="人类可读队列")
    root_id = initialized["project"]["root_node_id"]
    tree = TaskTree.open(db_path, actor="owner")
    try:
        branch = tree.branch_add(root_id, title="运维分支")
        running_leaf = tree.leaf_add(branch["id"], title="正在运行的叶子")
        running_claim = tree.leaf_claim(running_leaf["id"])
        second_running_leaf = tree.leaf_add(branch["id"], title="第二个运行中的叶子")
        tree.leaf_claim(second_running_leaf["id"])
        blocked_leaf = tree.leaf_add(branch["id"], title="等待硬件的叶子")
        tree.leaf_block(blocked_leaf["id"], reason="等待串口设备")
    finally:
        tree.close()

    monkeypatch.setenv("TASK_TREE_WORKSPACE", str(workspace))
    assert main(["leaves", "--status", "blocked"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    assert f"task-tree leaves {__version__}" in captured.out
    assert "Project: 人类可读队列 (schema v3)" in captured.out
    assert "Filters: status=blocked" in captured.out
    assert "Leaves: 1 shown, 1 matched (limit 50)" in captured.out
    assert f"- {blocked_leaf['id']} [blocked]" in captured.out
    assert "  等待硬件的叶子" in captured.out
    assert "  branch: 运维分支" in captured.out
    assert "  blocked: 等待串口设备" in captured.out
    assert running_leaf["id"] not in captured.out

    assert main(["leaves", "--status", "blocked", "--status", "in_progress"]) == 0
    mixed_out = capsys.readouterr().out
    assert "Filters: statuses=in_progress,blocked" in mixed_out
    assert "Leaves: 3 shown, 3 matched (limit 50)" in mixed_out
    assert blocked_leaf["id"] in mixed_out
    assert running_leaf["id"] in mixed_out
    assert second_running_leaf["id"] in mixed_out

    assert main(["leaves", "--claimed-by", "owner", "--limit", "1"]) == 0
    claimed_out = capsys.readouterr().out
    assert "Filters: claimed_by=owner" in claimed_out
    assert "Leaves: 1 shown, 2 matched (limit 1)" in claimed_out
    assert "[in_progress; claimed by owner until " in claimed_out
    assert f"  expires_at={running_claim['expires_at']}" not in claimed_out
    assert "More results available; next cursor:" in claimed_out
    assert (
        "To continue: repeat the same filters and options, "
        "passing the cursor above as --cursor." in claimed_out
    )
    assert blocked_leaf["id"] not in claimed_out

    assert main(["leaves", "--include-archived", "--json"]) == 0
    data = _json(capsys)
    assert data["workspace"] == str(workspace.resolve())
    assert data["total_matches"] == 3
    assert {leaf["parent_title"] for leaf in data["leaves"]} == {"运维分支"}


@pytest.mark.parametrize(
    ("arguments", "code"),
    [
        (["--status", "waiting"], "INVALID_ARGUMENT"),
        (["--limit", "0"], "INVALID_ARGUMENT"),
        (["--limit", "201"], "INVALID_ARGUMENT"),
        (["--branch", "not-a-uuid"], "INVALID_ARGUMENT"),
        (["--cursor", "not-a-cursor"], "INVALID_ARGUMENT"),
    ],
)
def test_leaves_json_domain_errors(workspace, arguments, code, capsys):
    TaskTree.initialize(workspace, actor="owner", project_name="Errors")
    assert main(["leaves", str(workspace), *arguments, "--json"]) == 1
    payload = _json(capsys)
    assert payload["ok"] is False
    assert payload["error"]["code"] == code


def test_leaves_missing_workspace_errors(workspace, capsys):
    assert main(["leaves", str(workspace), "--json"]) == 1
    payload = _json(capsys)
    assert payload["ok"] is False
    assert payload["error"]["code"] == "NOT_FOUND"

    assert main(["leaves", str(workspace)]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "error [NOT_FOUND]" in captured.err


def test_leaves_updated_sort_json_human_and_cursor(workspace, db_path, clock, capsys):
    initialized = TaskTree.initialize(
        workspace, actor="owner", project_name="Updated leaves CLI", clock=clock
    )
    root_id = initialized["project"]["root_node_id"]
    with TaskTree.open(db_path, actor="owner", clock=clock) as tree:
        branch = tree.branch_add(root_id, title="Queue branch")
        first = tree.leaf_add(branch["id"], title="First created")
        second = tree.leaf_add(branch["id"], title="Second created")
        clock.advance(seconds=10)
        third = tree.leaf_add(branch["id"], title="Third created")
        clock.advance(seconds=10)
        tree.leaf_block(first["id"], reason="Waiting for review")

    assert main(["leaves", str(workspace), "--json"]) == 0
    default_payload = _json(capsys)
    assert default_payload["sort"] == "created"
    assert [leaf["id"] for leaf in default_payload["leaves"]] == [
        first["id"],
        second["id"],
        third["id"],
    ]
    assert main(["leaves", str(workspace)]) == 0
    default_human = capsys.readouterr().out
    assert "Filters: sort=" not in default_human

    assert main(["leaves", str(workspace), "--sort", "updated", "--json"]) == 0
    updated_payload = _json(capsys)
    assert updated_payload["sort"] == "updated"
    assert [leaf["id"] for leaf in updated_payload["leaves"]] == [
        first["id"],
        third["id"],
        second["id"],
    ]
    assert updated_payload["total_matches"] == 3

    assert main(["leaves", str(workspace), "--sort", "updated"]) == 0
    human = capsys.readouterr().out
    assert f"task-tree leaves {__version__}" in human
    assert "Filters: sort=updated" in human
    assert human.index(first["title"]) < human.index(third["title"]) < human.index(second["title"])
    for leaf in updated_payload["leaves"]:
        expected = (
            f"  {leaf['title']}\n"
            f"  branch: {leaf['parent_title']}\n"
            f"  created: {leaf['created_at']}\n"
            f"  updated: {leaf['updated_at']}\n"
        )
        if leaf["effective_status"] == "blocked" and leaf["blocked_reason"]:
            expected += f"  blocked: {leaf['blocked_reason']}\n"
        assert expected in human

    assert main(["leaves", str(workspace), "--sort", "updated", "--limit", "1", "--json"]) == 0
    first_page = _json(capsys)
    assert [leaf["id"] for leaf in first_page["leaves"]] == [first["id"]]
    assert first_page["sort"] == "updated"
    assert first_page["truncated"] is True
    cursor = first_page["next_cursor"]
    assert cursor
    assert main(["leaves", str(workspace), "--limit", "1", "--cursor", cursor, "--json"]) == 1
    mismatch = _json(capsys)
    assert mismatch["error"]["code"] == "INVALID_ARGUMENT"
    assert mismatch["error"]["details"] == {"field": "cursor"}
    assert (
        main(
            [
                "leaves",
                str(workspace),
                "--sort",
                "updated",
                "--limit",
                "2",
                "--cursor",
                cursor,
                "--json",
            ]
        )
        == 0
    )
    second_page = _json(capsys)
    assert [leaf["id"] for leaf in second_page["leaves"]] == [third["id"], second["id"]]
    assert second_page["sort"] == "updated"
    assert second_page["next_cursor"] is None

    with pytest.raises(SystemExit) as caught:
        main(["leaves", str(workspace), "--sort", "newest"])
    assert caught.value.code == 2


def test_leaves_closed_sort_json_human_and_cursor(workspace, db_path, clock, capsys):
    initialized = TaskTree.initialize(
        workspace, actor="owner", project_name="Closed leaves CLI", clock=clock
    )
    root_id = initialized["project"]["root_node_id"]
    with TaskTree.open(db_path, actor="owner", clock=clock) as tree:
        branch = tree.branch_add(root_id, title="Completed queue")
        open_leaf = tree.leaf_add(branch["id"], title="Still open leaf")
        first_done = tree.leaf_add(branch["id"], title="First finished leaf")
        second_done = tree.leaf_add(branch["id"], title="Second finished leaf")
        clock.advance(seconds=10)
        latest_done = tree.leaf_add(branch["id"], title="Latest finished leaf")
        for leaf, wait in ((first_done, 10), (second_done, 10), (latest_done, 10)):
            clock.advance(seconds=wait)
            claim = tree.leaf_claim(leaf["id"])
            tree.leaf_finish(
                leaf["id"],
                claim_id=claim["claim_id"],
                fence=claim["fence"],
                outcome="done",
            )
        claim = tree.leaf_claim(open_leaf["id"])
        active_payload = tree.leaf_list(sort="updated")
        tree.leaf_release(open_leaf["id"], claim_id=claim["claim_id"], fence=claim["fence"])

    _print_leaves(active_payload)
    active_human = capsys.readouterr().out
    active = next(leaf for leaf in active_payload["leaves"] if leaf["id"] == open_leaf["id"])
    assert active["effective_status"] == "in_progress"
    assert active["active_claim"] is not None
    assert active["closed_at"] is None
    assert f"claimed by owner until {active['active_claim']['expires_at']}" in active_human
    active_block = (
        f"  {active['title']}\n"
        f"  branch: {active['parent_title']}\n"
        f"  created: {active['created_at']}\n"
        f"  updated: {active['updated_at']}\n"
    )
    assert active_block in active_human
    assert f"{active_block}  closed:" not in active_human

    assert main(["leaves", str(workspace), "--sort", "closed", "--json"]) == 0
    closed_payload = _json(capsys)
    assert closed_payload["sort"] == "closed"
    assert [leaf["id"] for leaf in closed_payload["leaves"]] == [
        latest_done["id"],
        second_done["id"],
        first_done["id"],
        open_leaf["id"],
    ]
    assert [leaf["closed_at"] is None for leaf in closed_payload["leaves"]] == [
        False,
        False,
        False,
        True,
    ]
    active = closed_payload["leaves"][-1]
    assert active["effective_status"] == "open"
    assert active["active_claim"] is None
    assert closed_payload["total_matches"] == 4

    assert main(["leaves", str(workspace), "--sort", "closed"]) == 0
    human = capsys.readouterr().out
    assert f"task-tree leaves {__version__}" in human
    assert "Filters: sort=closed" in human
    assert (
        human.index(latest_done["title"])
        < human.index(second_done["title"])
        < human.index(first_done["title"])
        < human.index(open_leaf["title"])
    )
    for leaf in closed_payload["leaves"]:
        expected = (
            f"  {leaf['title']}\n"
            f"  branch: {leaf['parent_title']}\n"
            f"  created: {leaf['created_at']}\n"
            f"  updated: {leaf['updated_at']}\n"
        )
        if leaf["closed_at"] is not None:
            expected += f"  closed: {leaf['closed_at']}\n"
        assert expected in human

    assert main(["leaves", str(workspace), "--sort", "closed", "--limit", "2", "--json"]) == 0
    first_page = _json(capsys)
    assert [leaf["id"] for leaf in first_page["leaves"]] == [
        latest_done["id"],
        second_done["id"],
    ]
    assert first_page["sort"] == "closed"
    assert first_page["truncated"] is True
    cursor = first_page["next_cursor"]
    assert cursor
    assert main(["leaves", str(workspace), "--limit", "2", "--cursor", cursor, "--json"]) == 1
    mismatch = _json(capsys)
    assert mismatch["error"]["code"] == "INVALID_ARGUMENT"
    assert mismatch["error"]["details"] == {"field": "cursor"}
    assert (
        main(
            [
                "leaves",
                str(workspace),
                "--sort",
                "closed",
                "--limit",
                "3",
                "--cursor",
                cursor,
                "--json",
            ]
        )
        == 0
    )
    second_page = _json(capsys)
    assert [leaf["id"] for leaf in second_page["leaves"]] == [first_done["id"], open_leaf["id"]]
    assert second_page["sort"] == "closed"
    assert second_page["limit"] == 3
    assert second_page["next_cursor"] is None

    assert main(["leaves", str(workspace), "--sort", "closed_asc", "--json"]) == 0
    ascending_payload = _json(capsys)
    assert ascending_payload["sort"] == "closed_asc"
    assert [leaf["id"] for leaf in ascending_payload["leaves"]] == [
        first_done["id"],
        second_done["id"],
        latest_done["id"],
        open_leaf["id"],
    ]
    assert [leaf["closed_at"] is None for leaf in ascending_payload["leaves"]] == [
        False,
        False,
        False,
        True,
    ]
    assert ascending_payload["status_counts"] == closed_payload["status_counts"]
    assert main(["leaves", str(workspace), "--sort", "closed_asc"]) == 0
    ascending_human = capsys.readouterr().out
    assert "Filters: sort=closed_asc" in ascending_human
    assert (
        ascending_human.index(first_done["title"])
        < ascending_human.index(second_done["title"])
        < ascending_human.index(latest_done["title"])
        < ascending_human.index(open_leaf["title"])
    )
    assert (
        main(
            [
                "leaves",
                str(workspace),
                "--sort",
                "closed_asc",
                "--status",
                "done",
                "--limit",
                "1",
                "--json",
            ]
        )
        == 0
    )
    ascending_first = _json(capsys)
    assert [leaf["id"] for leaf in ascending_first["leaves"]] == [first_done["id"]]
    assert ascending_first["total_matches"] == 3
    assert ascending_first["filters"]["status"] == "done"
    assert ascending_first["next_cursor"]
    assert (
        main(
            [
                "leaves",
                str(workspace),
                "--sort",
                "closed_asc",
                "--status",
                "done",
                "--limit",
                "2",
                "--cursor",
                ascending_first["next_cursor"],
                "--json",
            ]
        )
        == 0
    )
    ascending_second = _json(capsys)
    assert [leaf["id"] for leaf in ascending_second["leaves"]] == [
        second_done["id"],
        latest_done["id"],
    ]
    assert ascending_second["sort"] == "closed_asc"
    assert ascending_second["next_cursor"] is None
    assert (
        main(
            [
                "leaves",
                str(workspace),
                "--sort",
                "closed",
                "--status",
                "done",
                "--limit",
                "2",
                "--cursor",
                ascending_first["next_cursor"],
                "--json",
            ]
        )
        == 1
    )
    error = _json(capsys)
    assert error["error"]["code"] == "INVALID_ARGUMENT"
    assert error["error"]["details"] == {"field": "cursor"}


def test_leaves_title_contains_json_human_errors_and_cursor(workspace, db_path, capsys):
    initialized = TaskTree.initialize(workspace, actor="owner", project_name="Title filter CLI")
    root_id = initialized["project"]["root_node_id"]
    with TaskTree.open(db_path, actor="owner") as tree:
        branch = tree.branch_add(root_id, title="Firmware queue")
        first = tree.leaf_add(branch["id"], title="Firmware Update Planner")
        second = tree.leaf_add(branch["id"], title="Review firmware update checklist")
        unrelated = tree.leaf_add(branch["id"], title="Unrelated task")
        wide = tree.leaf_add(branch["id"], title="ＦＩＲＭＷＡＲＥ Straße")

    assert main(["leaves", str(workspace), "--title-contains", "  firmware  ", "--json"]) == 0
    payload = _json(capsys)
    assert payload["command"] == "leaves"
    assert payload["filters"]["title_contains"] == "firmware"
    assert [leaf["id"] for leaf in payload["leaves"]] == [
        first["id"],
        second["id"],
        wide["id"],
    ]
    assert payload["total_matches"] == 3
    assert payload["next_cursor"] is None

    assert main(["leaves", str(workspace), "--title-contains", "firmware update"]) == 0
    human = capsys.readouterr().out
    assert f"task-tree leaves {__version__}" in human
    assert "Filters: title_contains=firmware update" in human
    assert human.index(first["title"]) < human.index(second["title"])
    assert unrelated["title"] not in human
    assert wide["title"] not in human

    assert (
        main(
            [
                "leaves",
                str(workspace),
                "--title-contains",
                "firmware update",
                "--limit",
                "1",
                "--json",
            ]
        )
        == 0
    )
    first_page = _json(capsys)
    assert [leaf["id"] for leaf in first_page["leaves"]] == [first["id"]]
    cursor = first_page["next_cursor"]
    assert cursor
    assert (
        main(
            [
                "leaves",
                str(workspace),
                "--title-contains",
                "ＦＩＲＭＷＡＲＥ UPDATE",
                "--limit",
                "2",
                "--cursor",
                cursor,
                "--json",
            ]
        )
        == 0
    )
    resumed = _json(capsys)
    assert resumed["filters"]["title_contains"] == "ＦＩＲＭＷＡＲＥ UPDATE"
    assert [leaf["id"] for leaf in resumed["leaves"]] == [second["id"]]
    assert resumed["next_cursor"] is None
    assert (
        main(
            [
                "leaves",
                str(workspace),
                "--title-contains",
                "firmware",
                "--limit",
                "2",
                "--cursor",
                cursor,
                "--json",
            ]
        )
        == 1
    )
    mismatch = _json(capsys)
    assert mismatch["error"]["code"] == "INVALID_ARGUMENT"
    assert mismatch["error"]["details"] == {"field": "cursor"}

    for invalid in ("", "   "):
        assert main(["leaves", str(workspace), "--title-contains", invalid, "--json"]) == 1
        error = _json(capsys)
        assert error["error"]["code"] == "INVALID_ARGUMENT"
        assert error["error"]["details"] == {"field": "title_contains"}


def test_leaves_unclaimed_json_human_cursor_and_read_only(workspace, db_path, capsys):
    initialized = TaskTree.initialize(workspace, actor="owner", project_name="Unclaimed CLI")
    root_id = initialized["project"]["root_node_id"]
    with TaskTree.open(db_path, actor="owner") as tree:
        branch = tree.branch_add(root_id, title="Shared queue")
        first = tree.leaf_add(branch["id"], title="First available leaf")
        second = tree.leaf_add(branch["id"], title="Second available leaf")
        claimed = tree.leaf_add(branch["id"], title="Actively claimed leaf")
        tree.leaf_claim(claimed["id"])
        blocked = tree.leaf_add(branch["id"], title="Blocked without a claim")
        tree.leaf_block(blocked["id"], reason="Waiting for a decision")
    before_counts = _database_counts(db_path)

    assert main(["leaves", str(workspace), "--json"]) == 0
    default_view = _json(capsys)
    assert default_view["filters"]["unclaimed"] is False
    assert [leaf["id"] for leaf in default_view["leaves"]] == [
        first["id"],
        second["id"],
        claimed["id"],
        blocked["id"],
    ]

    assert main(["leaves", str(workspace), "--unclaimed", "--json"]) == 0
    payload = _json(capsys)
    assert payload["filters"] == {
        "status": None,
        "statuses": [],
        "claimed_by": None,
        "unclaimed": True,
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
    assert [leaf["id"] for leaf in payload["leaves"]] == [
        first["id"],
        second["id"],
        blocked["id"],
    ]
    assert payload["total_matches"] == 3
    assert payload["next_cursor"] is None

    assert main(["leaves", str(workspace), "--unclaimed", "--status", "open"]) == 0
    human = capsys.readouterr().out
    assert f"task-tree leaves {__version__}" in human
    assert "Filters: status=open, unclaimed=true" in human
    assert first["title"] in human
    assert second["title"] in human
    assert claimed["title"] not in human
    assert blocked["title"] not in human

    assert (
        main(
            ["leaves", str(workspace), "--unclaimed", "--status", "open", "--limit", "1", "--json"]
        )
        == 0
    )
    first_page = _json(capsys)
    assert [leaf["id"] for leaf in first_page["leaves"]] == [first["id"]]
    cursor = first_page["next_cursor"]
    assert cursor
    assert (
        main(
            [
                "leaves",
                str(workspace),
                "--unclaimed",
                "--status",
                "open",
                "--limit",
                "2",
                "--cursor",
                cursor,
                "--json",
            ]
        )
        == 0
    )
    resumed = _json(capsys)
    assert [leaf["id"] for leaf in resumed["leaves"]] == [second["id"]]
    assert resumed["next_cursor"] is None

    assert (
        main(
            [
                "leaves",
                str(workspace),
                "--status",
                "open",
                "--limit",
                "1",
                "--cursor",
                cursor,
                "--json",
            ]
        )
        == 1
    )
    mismatch = _json(capsys)
    assert mismatch["error"]["code"] == "INVALID_ARGUMENT"
    assert mismatch["error"]["details"] == {"field": "cursor"}

    assert _database_counts(db_path) == before_counts


def test_leaves_claimable_json_human_cursor_and_read_only(workspace, db_path, capsys):
    initialized = TaskTree.initialize(workspace, actor="owner", project_name="Claimable CLI")
    root_id = initialized["project"]["root_node_id"]
    with TaskTree.open(db_path, actor="owner") as tree:
        branch = tree.branch_add(root_id, title="Shared executable queue")
        first = tree.leaf_add(branch["id"], title="First claimable leaf")
        second = tree.leaf_add(branch["id"], title="Second claimable leaf")
        claimed = tree.leaf_add(branch["id"], title="Actively claimed leaf")
        tree.leaf_claim(claimed["id"])
        blocked = tree.leaf_add(branch["id"], title="Blocked leaf")
        tree.leaf_block(blocked["id"], reason="Waiting for a decision")
        done = tree.leaf_add(branch["id"], title="Finished leaf")
        done_claim = tree.leaf_claim(done["id"])
        tree.leaf_finish(
            done["id"],
            claim_id=done_claim["claim_id"],
            fence=done_claim["fence"],
            outcome="done",
        )
        archived_branch = tree.branch_add(root_id, title="Archived queue")
        archived = tree.leaf_add(archived_branch["id"], title="Open archived leaf")
        tree.branch_archive(archived_branch["id"])
    before_counts = _database_counts(db_path)

    assert main(["leaves", str(workspace), "--json"]) == 0
    default_view = _json(capsys)
    assert default_view["filters"]["claimable"] is False
    assert [leaf["id"] for leaf in default_view["leaves"]] == [
        first["id"],
        second["id"],
        claimed["id"],
        blocked["id"],
        done["id"],
    ]

    assert main(["leaves", str(workspace), "--unclaimed", "--json"]) == 0
    unclaimed = _json(capsys)
    assert [leaf["id"] for leaf in unclaimed["leaves"]] == [
        first["id"],
        second["id"],
        blocked["id"],
        done["id"],
    ]

    assert main(["leaves", str(workspace), "--claimable", "--json"]) == 0
    payload = _json(capsys)
    assert payload["filters"] == {
        "status": None,
        "statuses": [],
        "claimed_by": None,
        "unclaimed": False,
        "claimed": False,
        "claimable": True,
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
    assert [leaf["id"] for leaf in payload["leaves"]] == [first["id"], second["id"]]
    assert payload["total_matches"] == 2
    assert payload["next_cursor"] is None
    assert all(leaf["effective_status"] == "open" for leaf in payload["leaves"])

    assert main(["leaves", str(workspace), "--claimable"]) == 0
    human = capsys.readouterr().out
    assert f"task-tree leaves {__version__}" in human
    assert "Filters: claimable=true" in human
    assert first["title"] in human
    assert second["title"] in human
    assert claimed["title"] not in human
    assert blocked["title"] not in human
    assert done["title"] not in human

    assert main(["leaves", str(workspace), "--claimable", "--status", "open", "--json"]) == 0
    assert _json(capsys)["leaves"] == payload["leaves"]
    assert main(["leaves", str(workspace), "--claimable", "--status", "blocked", "--json"]) == 0
    assert _json(capsys)["leaves"] == []
    assert main(["leaves", str(workspace), "--claimable", "--include-archived", "--json"]) == 0
    archive_inclusive = _json(capsys)
    assert archive_inclusive["filters"]["include_archived"] is True
    assert [leaf["id"] for leaf in archive_inclusive["leaves"]] == [first["id"], second["id"]]
    assert archived["title"] not in json.dumps(archive_inclusive)

    assert main(["leaves", str(workspace), "--claimable", "--limit", "1", "--json"]) == 0
    first_page = _json(capsys)
    assert [leaf["id"] for leaf in first_page["leaves"]] == [first["id"]]
    cursor = first_page["next_cursor"]
    assert cursor
    assert (
        main(
            [
                "leaves",
                str(workspace),
                "--claimable",
                "--limit",
                "2",
                "--cursor",
                cursor,
                "--json",
            ]
        )
        == 0
    )
    resumed = _json(capsys)
    assert [leaf["id"] for leaf in resumed["leaves"]] == [second["id"]]
    assert resumed["next_cursor"] is None
    for changed in ([], ["--claimable", "--status", "blocked"]):
        assert (
            main(
                [
                    "leaves",
                    str(workspace),
                    *changed,
                    "--limit",
                    "1",
                    "--cursor",
                    cursor,
                    "--json",
                ]
            )
            == 1
        )
        mismatch = _json(capsys)
        assert mismatch["error"]["code"] == "INVALID_ARGUMENT"
        assert mismatch["error"]["details"] == {"field": "cursor"}

    assert _database_counts(db_path) == before_counts


def test_leaves_title_sort_json_human_errors_and_cursor(workspace, db_path, capsys):
    initialized = TaskTree.initialize(workspace, actor="owner", project_name="Title sort CLI")
    root_id = initialized["project"]["root_node_id"]
    with TaskTree.open(db_path, actor="owner") as tree:
        branch = tree.branch_add(root_id, title="Title sorting queue")
        zeta = tree.leaf_add(branch["id"], title="zeta")
        wide_alpha = tree.leaf_add(branch["id"], title="ＡＬＰＨＡ")
        alpha = tree.leaf_add(branch["id"], title="alpha")
        punctuation = tree.leaf_add(branch["id"], title="! alpha")
        beta = tree.leaf_add(branch["id"], title="Beta")
        numeric = tree.leaf_add(branch["id"], title="10 tasks")

    expected = [
        punctuation["id"],
        numeric["id"],
        wide_alpha["id"],
        alpha["id"],
        beta["id"],
        zeta["id"],
    ]
    assert main(["leaves", str(workspace), "--json"]) == 0
    default_payload = _json(capsys)
    assert default_payload["sort"] == "created"
    assert [leaf["id"] for leaf in default_payload["leaves"]] == [
        zeta["id"],
        wide_alpha["id"],
        alpha["id"],
        punctuation["id"],
        beta["id"],
        numeric["id"],
    ]

    assert main(["leaves", str(workspace), "--sort", "title", "--json"]) == 0
    payload = _json(capsys)
    assert payload["sort"] == "title"
    assert payload["total_matches"] == 6
    assert [leaf["id"] for leaf in payload["leaves"]] == expected
    titles = {leaf["id"]: leaf["title"] for leaf in payload["leaves"]}
    assert titles[wide_alpha["id"]] == "ＡＬＰＨＡ"
    assert titles[alpha["id"]] == "alpha"

    assert main(["leaves", str(workspace), "--sort", "title"]) == 0
    human = capsys.readouterr().out
    assert f"task-tree leaves {__version__}" in human
    assert "Filters: sort=title" in human
    lines = [line.strip() for line in human.splitlines()]
    positions = [
        lines.index(title)
        for title in ("! alpha", "10 tasks", "ＡＬＰＨＡ", "alpha", "Beta", "zeta")
    ]
    assert positions == sorted(positions)

    assert main(["leaves", str(workspace), "--sort", "title", "--limit", "2", "--json"]) == 0
    first_page = _json(capsys)
    assert [leaf["id"] for leaf in first_page["leaves"]] == expected[:2]
    assert first_page["sort"] == "title"
    assert first_page["total_matches"] == 6
    assert first_page["truncated"] is True
    cursor = first_page["next_cursor"]
    assert cursor
    assert main(["leaves", str(workspace), "--limit", "2", "--cursor", cursor, "--json"]) == 1
    mismatch = _json(capsys)
    assert mismatch["error"]["code"] == "INVALID_ARGUMENT"
    assert mismatch["error"]["details"] == {"field": "cursor"}
    assert (
        main(
            [
                "leaves",
                str(workspace),
                "--sort",
                "title",
                "--limit",
                "4",
                "--cursor",
                cursor,
                "--json",
            ]
        )
        == 0
    )
    second_page = _json(capsys)
    assert [leaf["id"] for leaf in second_page["leaves"]] == expected[2:]
    assert second_page["sort"] == "title"
    assert second_page["next_cursor"] is None

    with pytest.raises(SystemExit) as caught:
        main(["leaves", str(workspace), "--sort", "alphabetical"])
    assert caught.value.code == 2


def test_leaves_updated_asc_json_human_filters_errors_and_cursor(workspace, db_path, clock, capsys):
    initialized = TaskTree.initialize(
        workspace, actor="owner", project_name="Oldest update CLI", clock=clock
    )
    root_id = initialized["project"]["root_node_id"]
    with TaskTree.open(db_path, actor="owner", clock=clock) as tree:
        branch = tree.branch_add(root_id, title="Staleness queue")
        oldest = tree.leaf_add(branch["id"], title="Oldest open leaf")
        tie = tree.leaf_add(branch["id"], title="Same-time open leaf")
        clock.advance(seconds=10)
        middle = tree.leaf_add(branch["id"], title="Middle open leaf")
        clock.advance(seconds=10)
        latest = tree.leaf_add(branch["id"], title="Later open leaf")
        clock.advance(seconds=10)
        finished_claim = tree.leaf_claim(middle["id"])
        tree.leaf_finish(
            middle["id"],
            claim_id=finished_claim["claim_id"],
            fence=finished_claim["fence"],
            outcome="done",
        )

    expected = [oldest["id"], tie["id"], latest["id"], middle["id"]]
    assert main(["leaves", str(workspace), "--json"]) == 0
    default_payload = _json(capsys)
    assert default_payload["sort"] == "created"
    assert [leaf["id"] for leaf in default_payload["leaves"]] == [
        oldest["id"],
        tie["id"],
        middle["id"],
        latest["id"],
    ]

    assert main(["leaves", str(workspace), "--sort", "updated_asc", "--json"]) == 0
    payload = _json(capsys)
    assert payload["sort"] == "updated_asc"
    assert payload["total_matches"] == 4
    assert [leaf["id"] for leaf in payload["leaves"]] == expected
    output = json.dumps(payload)
    assert "claim_id" not in output
    assert '"fence"' not in output

    assert main(["leaves", str(workspace), "--sort", "updated_asc"]) == 0
    human = capsys.readouterr().out
    assert f"task-tree leaves {__version__}" in human
    assert "Filters: sort=updated_asc" in human
    lines = [line.strip() for line in human.splitlines()]
    positions = [
        lines.index(title)
        for title in (
            "Oldest open leaf",
            "Same-time open leaf",
            "Later open leaf",
            "Middle open leaf",
        )
    ]
    assert positions == sorted(positions)

    assert (
        main(
            [
                "leaves",
                str(workspace),
                "--sort",
                "updated_asc",
                "--unclaimed",
                "--status",
                "open",
                "--json",
            ]
        )
        == 0
    )
    filtered = _json(capsys)
    assert filtered["sort"] == "updated_asc"
    assert filtered["filters"]["unclaimed"] is True
    assert [leaf["id"] for leaf in filtered["leaves"]] == expected[:3]

    assert main(["leaves", str(workspace), "--sort", "updated_asc", "--limit", "2", "--json"]) == 0
    first_page = _json(capsys)
    assert [leaf["id"] for leaf in first_page["leaves"]] == expected[:2]
    assert first_page["sort"] == "updated_asc"
    assert first_page["truncated"] is True
    cursor = first_page["next_cursor"]
    assert cursor
    assert main(["leaves", str(workspace), "--limit", "2", "--cursor", cursor, "--json"]) == 1
    mismatch = _json(capsys)
    assert mismatch["error"]["code"] == "INVALID_ARGUMENT"
    assert mismatch["error"]["details"] == {"field": "cursor"}
    assert (
        main(
            [
                "leaves",
                str(workspace),
                "--sort",
                "updated_asc",
                "--limit",
                "3",
                "--cursor",
                cursor,
                "--json",
            ]
        )
        == 0
    )
    second_page = _json(capsys)
    assert [leaf["id"] for leaf in second_page["leaves"]] == expected[2:]
    assert second_page["sort"] == "updated_asc"
    assert second_page["next_cursor"] is None

    with pytest.raises(SystemExit) as caught:
        main(["leaves", str(workspace), "--sort", "oldest"])
    assert caught.value.code == 2


def test_leaves_created_window_json_human_errors_cursor_and_read_only(
    workspace, db_path, clock, capsys
):
    initialized = TaskTree.initialize(
        workspace, actor="owner", project_name="Created window CLI", clock=clock
    )
    root_id = initialized["project"]["root_node_id"]
    with TaskTree.open(db_path, actor="owner", clock=clock) as tree:
        branch = tree.branch_add(root_id, title="Creation review")
        old = tree.leaf_add(branch["id"], title="Old open leaf")
        clock.advance(seconds=10)
        fresh = tree.leaf_add(branch["id"], title="Fresh open leaf")
        clock.advance(seconds=10)
        later = tree.leaf_add(branch["id"], title="Later claimed leaf")
        clock.advance(seconds=5)
        tree.leaf_claim(later["id"])
        before_counts = _database_counts(db_path)

    window_args = [
        "--created-since",
        "2026-01-01T08:00:10+08:00",
        "--created-before",
        "2026-01-01T08:00:20+08:00",
    ]
    assert main(["leaves", str(workspace), *window_args, "--json"]) == 0
    payload = _json(capsys)
    assert [leaf["id"] for leaf in payload["leaves"]] == [fresh["id"]]
    assert payload["filters"]["created_since"] == "2026-01-01T00:00:10.000Z"
    assert payload["filters"]["created_before"] == "2026-01-01T00:00:20.000Z"
    assert payload["filters"]["updated_since"] is None
    assert payload["total_matches"] == 1
    assert payload["status_counts"]["open"] == 1
    output = json.dumps(payload)
    assert "claim_id" not in output
    assert '"fence"' not in output

    assert main(["leaves", str(workspace), *window_args]) == 0
    human = capsys.readouterr().out
    assert f"task-tree leaves {__version__}" in human
    assert (
        "Filters: created_since=2026-01-01T00:00:10.000Z, created_before=2026-01-01T00:00:20.000Z"
    ) in human
    assert "Fresh open leaf" in human
    assert "Old open leaf" not in human
    assert "Later claimed leaf" not in human

    assert (
        main(["leaves", str(workspace), "--created-before", "2026-01-01T00:00:20Z", "--json"]) == 0
    )
    upper_only = _json(capsys)
    assert [leaf["id"] for leaf in upper_only["leaves"]] == [old["id"], fresh["id"]]
    assert upper_only["filters"]["created_since"] is None
    assert (
        main(["leaves", str(workspace), "--created-since", "2026-01-01T00:00:10Z", "--json"]) == 0
    )
    lower_only = _json(capsys)
    assert [leaf["id"] for leaf in lower_only["leaves"]] == [fresh["id"], later["id"]]
    assert lower_only["filters"]["created_before"] is None

    assert (
        main(
            [
                "leaves",
                str(workspace),
                "--created-since",
                "2026-01-01T00:00:10Z",
                "--limit",
                "1",
                "--json",
            ]
        )
        == 0
    )
    first_page = _json(capsys)
    assert [leaf["id"] for leaf in first_page["leaves"]] == [fresh["id"]]
    assert first_page["total_matches"] == 2
    assert first_page["truncated"] is True
    cursor = first_page["next_cursor"]
    assert cursor
    assert (
        main(
            [
                "leaves",
                str(workspace),
                "--created-since",
                "2026-01-01T08:00:10+08:00",
                "--limit",
                "1",
                "--cursor",
                cursor,
                "--json",
            ]
        )
        == 0
    )
    second_page = _json(capsys)
    assert [leaf["id"] for leaf in second_page["leaves"]] == [later["id"]]
    assert second_page["total_matches"] == 2
    assert second_page["next_cursor"] is None

    assert (
        main(
            [
                "leaves",
                str(workspace),
                "--created-since",
                "2026-01-01T00:00:00Z",
                "--limit",
                "1",
                "--cursor",
                cursor,
                "--json",
            ]
        )
        == 1
    )
    mismatch = _json(capsys)
    assert mismatch["error"]["code"] == "INVALID_ARGUMENT"
    assert mismatch["error"]["details"] == {"field": "cursor"}

    assert (
        main(
            [
                "leaves",
                str(workspace),
                "--created-since",
                "2026-01-01T00:00:20Z",
                "--created-before",
                "2026-01-01T00:00:10Z",
                "--json",
            ]
        )
        == 1
    )
    reverse = _json(capsys)
    assert reverse["error"]["code"] == "INVALID_ARGUMENT"
    assert reverse["error"]["details"] == {"field": "created_before"}

    for option, value in (
        ("--created-since", "2026-01-01T00:00:10"),
        ("--created-before", "9999-12-31T23:59:59-08:00"),
        ("--created-since", "2026-W01-4T00:00:10Z"),
    ):
        assert main(["leaves", str(workspace), option, value, "--json"]) == 1
        invalid = _json(capsys)
        assert invalid["error"]["code"] == "INVALID_ARGUMENT"
        assert invalid["error"]["details"] == {"field": option.removeprefix("--").replace("-", "_")}
    assert _database_counts(db_path) == before_counts


def test_leaves_updated_window_json_human_filters_errors_and_cursor(
    workspace, db_path, clock, capsys
):
    initialized = TaskTree.initialize(
        workspace, actor="owner", project_name="Updated window CLI", clock=clock
    )
    root_id = initialized["project"]["root_node_id"]
    with TaskTree.open(db_path, actor="owner", clock=clock) as tree:
        branch = tree.branch_add(root_id, title="Update review")
        old = tree.leaf_add(branch["id"], title="Old open leaf")
        clock.advance(seconds=10)
        fresh = tree.leaf_add(branch["id"], title="Fresh open leaf")
        clock.advance(seconds=10)
        later = tree.leaf_add(branch["id"], title="Later open leaf")
        before_counts = _database_counts(db_path)

    window_args = [
        "--updated-since",
        "2026-01-01T08:00:10+08:00",
        "--updated-before",
        "2026-01-01T08:00:20+08:00",
    ]
    assert main(["leaves", str(workspace), *window_args, "--json"]) == 0
    payload = _json(capsys)
    assert [leaf["id"] for leaf in payload["leaves"]] == [fresh["id"]]
    assert payload["total_matches"] == 1
    assert payload["filters"]["updated_since"] == "2026-01-01T00:00:10.000Z"
    assert payload["filters"]["updated_before"] == "2026-01-01T00:00:20.000Z"
    output = json.dumps(payload)
    assert "claim_id" not in output
    assert '"fence"' not in output

    assert main(["leaves", str(workspace), *window_args]) == 0
    human = capsys.readouterr().out
    assert f"task-tree leaves {__version__}" in human
    assert (
        "Filters: updated_since=2026-01-01T00:00:10.000Z, updated_before=2026-01-01T00:00:20.000Z"
    ) in human
    assert "Fresh open leaf" in human
    assert "Old open leaf" not in human
    assert "Later open leaf" not in human

    assert (
        main(
            [
                "leaves",
                str(workspace),
                "--updated-since",
                "2026-01-01T00:00:00Z",
                "--updated-before",
                "2026-01-01T00:00:20Z",
                "--sort",
                "updated_asc",
                "--limit",
                "1",
                "--json",
            ]
        )
        == 0
    )
    first_page = _json(capsys)
    assert [leaf["id"] for leaf in first_page["leaves"]] == [old["id"]]
    assert first_page["total_matches"] == 2
    assert first_page["truncated"] is True
    cursor = first_page["next_cursor"]
    assert cursor
    assert (
        main(
            [
                "leaves",
                str(workspace),
                "--updated-since",
                "2026-01-01T08:00:00+08:00",
                "--updated-before",
                "2026-01-01T08:00:20+08:00",
                "--sort",
                "updated_asc",
                "--limit",
                "1",
                "--cursor",
                cursor,
                "--json",
            ]
        )
        == 0
    )
    second_page = _json(capsys)
    assert [leaf["id"] for leaf in second_page["leaves"]] == [fresh["id"]]
    assert second_page["next_cursor"] is None

    assert (
        main(
            [
                "leaves",
                str(workspace),
                "--updated-before",
                "2026-01-01T00:00:20Z",
                "--sort",
                "updated_asc",
                "--limit",
                "1",
                "--cursor",
                cursor,
                "--json",
            ]
        )
        == 1
    )
    mismatch = _json(capsys)
    assert mismatch["error"]["code"] == "INVALID_ARGUMENT"
    assert mismatch["error"]["details"] == {"field": "cursor"}

    assert (
        main(
            [
                "leaves",
                str(workspace),
                "--updated-since",
                "2026-01-01T00:00:20Z",
                "--updated-before",
                "2026-01-01T00:00:10Z",
                "--json",
            ]
        )
        == 1
    )
    reverse = _json(capsys)
    assert reverse["error"]["code"] == "INVALID_ARGUMENT"
    assert reverse["error"]["details"] == {"field": "updated_before"}

    for option, value in (
        ("--updated-since", "2026-01-01T00:00:10"),
        ("--updated-before", "9999-12-31T23:59:59-08:00"),
        ("--updated-since", "2026-W01-4T00:00:10Z"),
    ):
        assert main(["leaves", str(workspace), option, value, "--json"]) == 1
        invalid = _json(capsys)
        assert invalid["error"]["code"] == "INVALID_ARGUMENT"
        assert invalid["error"]["details"] == {"field": option.removeprefix("--").replace("-", "_")}
    assert _database_counts(db_path) == before_counts
    assert later["id"] not in json.dumps(payload)


def test_leaves_closed_window_json_human_errors_and_cursor(workspace, db_path, clock, capsys):
    initialized = TaskTree.initialize(
        workspace, actor="owner", project_name="Closed window CLI", clock=clock
    )
    root_id = initialized["project"]["root_node_id"]
    with TaskTree.open(db_path, actor="owner", clock=clock) as tree:
        branch = tree.branch_add(root_id, title="Completion review")
        first = tree.leaf_add(branch["id"], title="First completed")
        second = tree.leaf_add(branch["id"], title="Second dropped")
        third = tree.leaf_add(branch["id"], title="Third completed")
        open_leaf = tree.leaf_add(branch["id"], title="Still open")

        def finish(leaf: dict, outcome: str) -> dict:
            claim = tree.leaf_claim(leaf["id"])
            return tree.leaf_finish(
                leaf["id"],
                claim_id=claim["claim_id"],
                fence=claim["fence"],
                outcome=outcome,
            )

        clock.advance(seconds=10)
        first_closed = finish(first, "done")["closed_at"]
        clock.advance(seconds=10)
        second_closed = finish(second, "dropped")["closed_at"]
        clock.advance(seconds=10)
        third_closed = finish(third, "done")["closed_at"]
        assert first_closed == "2026-01-01T00:00:10.000Z"
        assert second_closed == "2026-01-01T00:00:20.000Z"
        assert third_closed == "2026-01-01T00:00:30.000Z"
        before_counts = _database_counts(db_path)

    window_args = [
        "--closed-since",
        "2026-01-01T08:00:10+08:00",
        "--closed-before",
        "2026-01-01T08:00:30+08:00",
    ]
    assert main(["leaves", str(workspace), *window_args, "--json"]) == 0
    payload = _json(capsys)
    assert [leaf["id"] for leaf in payload["leaves"]] == [first["id"], second["id"]]
    assert payload["total_matches"] == 2
    assert payload["status_counts"]["done"] == 1
    assert payload["status_counts"]["dropped"] == 1
    assert payload["filters"]["closed_since"] == first_closed
    assert payload["filters"]["closed_before"] == third_closed
    assert payload["filters"]["updated_since"] is None
    assert payload["filters"]["updated_before"] is None
    output = json.dumps(payload)
    assert "claim_id" not in output
    assert '"fence"' not in output
    assert open_leaf["id"] not in output

    assert main(["leaves", str(workspace), *window_args]) == 0
    human = capsys.readouterr().out
    assert f"task-tree leaves {__version__}" in human
    assert (
        "Filters: closed_since=2026-01-01T00:00:10.000Z, closed_before=2026-01-01T00:00:30.000Z"
    ) in human
    assert "First completed" in human
    assert "Second dropped" in human
    assert "Third completed" not in human
    assert "Still open" not in human

    assert main(["leaves", str(workspace), "--closed-before", third_closed, "--json"]) == 0
    upper_only = _json(capsys)
    assert [leaf["id"] for leaf in upper_only["leaves"]] == [first["id"], second["id"]]
    assert upper_only["filters"]["closed_since"] is None
    assert upper_only["filters"]["closed_before"] == third_closed
    assert main(["leaves", str(workspace), "--closed-since", second_closed, "--json"]) == 0
    lower_only = _json(capsys)
    assert [leaf["id"] for leaf in lower_only["leaves"]] == [second["id"], third["id"]]
    assert lower_only["filters"]["closed_since"] == second_closed
    assert lower_only["filters"]["closed_before"] is None

    assert (
        main(
            [
                "leaves",
                str(workspace),
                "--closed-since",
                first_closed,
                "--closed-before",
                "2026-01-01T00:00:40Z",
                "--limit",
                "1",
                "--json",
            ]
        )
        == 0
    )
    first_page = _json(capsys)
    assert [leaf["id"] for leaf in first_page["leaves"]] == [first["id"]]
    assert first_page["total_matches"] == 3
    assert first_page["truncated"] is True
    cursor = first_page["next_cursor"]
    assert cursor
    assert (
        main(
            [
                "leaves",
                str(workspace),
                "--closed-since",
                "2026-01-01T08:00:10+08:00",
                "--closed-before",
                "2026-01-01T08:00:40+08:00",
                "--limit",
                "2",
                "--cursor",
                cursor,
                "--json",
            ]
        )
        == 0
    )
    second_page = _json(capsys)
    assert [leaf["id"] for leaf in second_page["leaves"]] == [second["id"], third["id"]]
    assert second_page["total_matches"] == 3
    assert second_page["next_cursor"] is None
    assert second_page["filters"]["closed_before"] == "2026-01-01T00:00:40.000Z"

    for changed in (
        ["--closed-before", "2026-01-01T00:00:40Z"],
        ["--closed-since", first_closed, "--closed-before", "2026-01-01T00:00:30Z"],
    ):
        assert (
            main(
                [
                    "leaves",
                    str(workspace),
                    *changed,
                    "--limit",
                    "1",
                    "--cursor",
                    cursor,
                    "--json",
                ]
            )
            == 1
        )
        mismatch = _json(capsys)
        assert mismatch["error"]["code"] == "INVALID_ARGUMENT"
        assert mismatch["error"]["details"] == {"field": "cursor"}

    assert (
        main(
            [
                "leaves",
                str(workspace),
                "--closed-since",
                third_closed,
                "--closed-before",
                second_closed,
                "--json",
            ]
        )
        == 1
    )
    reverse = _json(capsys)
    assert reverse["error"]["code"] == "INVALID_ARGUMENT"
    assert reverse["error"]["details"] == {"field": "closed_before"}
    assert (
        main(
            [
                "leaves",
                str(workspace),
                "--closed-since",
                second_closed,
                "--closed-before",
                second_closed,
                "--json",
            ]
        )
        == 0
    )
    equal = _json(capsys)
    assert equal["leaves"] == []
    assert equal["total_matches"] == 0
    assert set(equal["status_counts"].values()) == {0}

    for option, value in (
        ("--closed-since", "2026-01-01T00:00:10"),
        ("--closed-before", "9999-12-31T23:59:59-08:00"),
        ("--closed-since", "2026-W01-4T00:00:10Z"),
        ("--closed-before", "2026-01-01"),
    ):
        assert main(["leaves", str(workspace), option, value, "--json"]) == 1
        invalid = _json(capsys)
        assert invalid["error"]["code"] == "INVALID_ARGUMENT"
        assert invalid["error"]["details"] == {"field": option.removeprefix("--").replace("-", "_")}
    assert _database_counts(db_path) == before_counts


def test_leaves_lease_expiry_json_human_errors_cursor_and_read_only(
    workspace, db_path, clock, capsys
):
    # Seed in the recent past so CLI's real clock observes the short lease as
    # expired while the longer leases remain active.
    clock.set(datetime.now(timezone.utc).replace(microsecond=0) - timedelta(seconds=100))
    initialized = TaskTree.initialize(
        workspace, actor="owner", project_name="Lease expiry CLI", clock=clock
    )
    root_id = initialized["project"]["root_node_id"]
    with TaskTree.open(db_path, actor="owner", clock=clock) as tree:
        branch = tree.branch_add(root_id, title="Lease expiry CLI review")
        early = tree.leaf_add(branch["id"], title="Charlie early")
        boundary = tree.leaf_add(branch["id"], title="Alpha boundary")
        late = tree.leaf_add(branch["id"], title="Bravo late")
        expired = tree.leaf_add(branch["id"], title="Already expired")
        released = tree.leaf_add(branch["id"], title="Already released")
        tree.leaf_add(branch["id"], title="Never claimed")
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
        before_counts = _database_counts(db_path)
        claims_before = conn.execute(
            "SELECT id, actor, expires_at, released_at, release_reason, fence "
            "FROM claims ORDER BY id"
        ).fetchall()

    def plus_eight(timestamp: str) -> str:
        parsed = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
        return parsed.astimezone(timezone(timedelta(hours=8))).isoformat(timespec="milliseconds")

    assert main(["leaves", str(workspace), "--json"]) == 0
    baseline = _json(capsys)
    assert baseline["filters"]["lease_expires_before"] is None
    by_id = {item["id"]: item for item in baseline["leaves"]}
    assert by_id[expired["id"]]["active_claim"] is None
    assert by_id[released["id"]]["active_claim"] is None
    early_expires = by_id[early["id"]]["active_claim"]["expires_at"]
    boundary_expires = by_id[boundary["id"]]["active_claim"]["expires_at"]
    late_expires = by_id[late["id"]]["active_claim"]["expires_at"]
    assert early_expires < boundary_expires < late_expires
    cutoff = plus_eight(boundary_expires)

    lease_args = ["--lease-expires-before", cutoff]
    assert main(["leaves", str(workspace), *lease_args, "--json"]) == 0
    due = _json(capsys)
    assert [item["id"] for item in due["leaves"]] == [early["id"]]
    assert due["total_matches"] == 1
    assert due["status_counts"] == {
        "open": 0,
        "in_progress": 1,
        "blocked": 0,
        "done": 0,
        "dropped": 0,
    }
    assert due["filters"]["lease_expires_before"] == boundary_expires
    assert due["filters"]["closed_before"] is None
    encoded = json.dumps(due)
    assert "claim_id" not in encoded
    assert '"fence"' not in encoded
    for title in ("Alpha boundary", "Bravo late", "Already expired", "Already released"):
        assert title not in encoded

    assert main(["leaves", str(workspace), *lease_args]) == 0
    human = capsys.readouterr().out
    assert f"task-tree leaves {__version__}" in human
    assert f"Filters: lease_expires_before={boundary_expires}" in human
    assert "Charlie early" in human
    assert "Alpha boundary" not in human
    assert "Already expired" not in human
    assert "Already released" not in human

    late_after = late_expires[:-4] + "001Z"
    all_cutoff = plus_eight(late_after)
    assert main(["leaves", str(workspace), "--lease-expires-before", all_cutoff, "--json"]) == 0
    all_due = _json(capsys)
    assert [item["id"] for item in all_due["leaves"]] == [
        early["id"],
        boundary["id"],
        late["id"],
    ]
    assert all_due["filters"]["lease_expires_before"] == late_after
    assert all_due["total_matches"] == 3
    assert all_due["status_counts"] == {**due["status_counts"], "in_progress": 3}

    assert (
        main(
            [
                "leaves",
                str(workspace),
                "--lease-expires-before",
                all_cutoff,
                "--sort",
                "title",
                "--limit",
                "1",
                "--json",
            ]
        )
        == 0
    )
    first_page = _json(capsys)
    assert [item["id"] for item in first_page["leaves"]] == [boundary["id"]]
    assert first_page["truncated"] is True
    cursor = first_page["next_cursor"]
    assert cursor
    assert (
        main(
            [
                "leaves",
                str(workspace),
                "--lease-expires-before",
                late_after,
                "--sort",
                "title",
                "--limit",
                "2",
                "--cursor",
                cursor,
                "--json",
            ]
        )
        == 0
    )
    second_page = _json(capsys)
    assert [item["id"] for item in second_page["leaves"]] == [late["id"], early["id"]]
    assert second_page["next_cursor"] is None
    assert second_page["total_matches"] == 3
    assert second_page["filters"]["lease_expires_before"] == late_after

    for changed in (["--lease-expires-before", boundary_expires], []):
        assert (
            main(
                [
                    "leaves",
                    str(workspace),
                    *changed,
                    "--sort",
                    "title",
                    "--limit",
                    "1",
                    "--cursor",
                    cursor,
                    "--json",
                ]
            )
            == 1
        )
        mismatch = _json(capsys)
        assert mismatch["error"]["code"] == "INVALID_ARGUMENT"
        assert mismatch["error"]["details"] == {"field": "cursor"}

    for value in (
        "2026-01-01T00:00:00",
        "2026-01-01",
        "20260101T000000Z",
        "9999-12-31T23:59:59-08:00",
        "",
        "2026-01-01T00:00:00Z\nextra",
    ):
        assert main(["leaves", str(workspace), "--lease-expires-before", value, "--json"]) == 1
        invalid = _json(capsys)
        assert invalid["error"]["code"] == "INVALID_ARGUMENT"
        assert invalid["error"]["details"] == {"field": "lease_expires_before"}

    assert _database_counts(db_path) == before_counts
    with sqlite3.connect(db_path) as conn:
        assert (
            conn.execute(
                "SELECT id, actor, expires_at, released_at, release_reason, fence "
                "FROM claims ORDER BY id"
            ).fetchall()
            == claims_before
        )


def test_leaves_lease_expiry_sort_json_human_cursor_and_read_only(
    workspace, db_path, clock, capsys
):
    # CLI reads use the real clock, so seed shortly in the past to distinguish
    # current from already expired claims without sleeping.
    clock.set(datetime.now(timezone.utc).replace(microsecond=0) - timedelta(seconds=100))
    initialized = TaskTree.initialize(
        workspace, actor="owner", project_name="Lease priority CLI", clock=clock
    )
    root_id = initialized["project"]["root_node_id"]
    with TaskTree.open(db_path, actor="owner", clock=clock) as tree:
        branch = tree.branch_add(root_id, title="Lease priority CLI review")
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
        before_counts = _database_counts(db_path)
        claims_before = conn.execute(
            "SELECT id, actor, expires_at, released_at, release_reason, fence "
            "FROM claims ORDER BY id"
        ).fetchall()

    assert main(["leaves", str(workspace), "--json"]) == 0
    baseline = _json(capsys)
    assert baseline["sort"] == "created"
    assert [leaf["id"] for leaf in baseline["leaves"]] == created_order
    by_id = {leaf["id"]: leaf for leaf in baseline["leaves"]}
    assert (
        by_id[fast["id"]]["active_claim"]["expires_at"]
        < by_id[late["id"]]["active_claim"]["expires_at"]
    )
    assert by_id[expired["id"]]["active_claim"] is None
    assert by_id[released["id"]]["active_claim"] is None

    assert main(["leaves", str(workspace), "--sort", "lease_expires_asc", "--json"]) == 0
    priority = _json(capsys)
    assert priority["sort"] == "lease_expires_asc"
    assert [leaf["id"] for leaf in priority["leaves"]] == priority_order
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

    assert (
        main(["leaves", str(workspace), "--sort", "lease_expires_asc", "--unclaimed", "--json"])
        == 0
    )
    assert [leaf["id"] for leaf in _json(capsys)["leaves"]] == [
        free_first["id"],
        released["id"],
        expired["id"],
        free_last["id"],
    ]

    assert main(["leaves", str(workspace), "--sort", "lease_expires_asc"]) == 0
    human = capsys.readouterr().out
    assert f"task-tree leaves {__version__}" in human
    assert "Filters: sort=lease_expires_asc" in human
    positions = [
        human.index(title)
        for title in (
            "Fast active",
            "Late active",
            "First free",
            "Released tail",
            "Expired tail",
            "Last free",
        )
    ]
    assert positions == sorted(positions)
    assert "claimed by owner until " in human
    assert "claim_id" not in human
    assert "fence" not in human

    assert (
        main(["leaves", str(workspace), "--sort", "lease_expires_asc", "--limit", "1", "--json"])
        == 0
    )
    first_page = _json(capsys)
    assert [leaf["id"] for leaf in first_page["leaves"]] == [fast["id"]]
    assert first_page["truncated"] is True
    cursor = first_page["next_cursor"]
    assert cursor
    assert (
        main(
            [
                "leaves",
                str(workspace),
                "--sort",
                "lease_expires_asc",
                "--limit",
                "4",
                "--cursor",
                cursor,
                "--json",
            ]
        )
        == 0
    )
    resumed = _json(capsys)
    assert [leaf["id"] for leaf in resumed["leaves"]] == [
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
        assert (
            main(
                [
                    "leaves",
                    str(workspace),
                    "--sort",
                    different_sort,
                    "--limit",
                    "4",
                    "--cursor",
                    cursor,
                    "--json",
                ]
            )
            == 1
        )
        mismatch = _json(capsys)
        assert mismatch["error"]["code"] == "INVALID_ARGUMENT"
        assert mismatch["error"]["details"] == {"field": "cursor"}
    assert main(["leaves", str(workspace), "--limit", "4", "--cursor", cursor, "--json"]) == 1
    assert _json(capsys)["error"]["details"] == {"field": "cursor"}
    assert _database_counts(db_path) == before_counts
    with sqlite3.connect(db_path) as conn:
        assert (
            conn.execute(
                "SELECT id, actor, expires_at, released_at, release_reason, fence "
                "FROM claims ORDER BY id"
            ).fetchall()
            == claims_before
        )


def test_leaves_lease_expiry_sort_places_finished_claims_in_tail(workspace, db_path, clock, capsys):
    clock.set(datetime.now(timezone.utc).replace(microsecond=0) - timedelta(seconds=100))
    initialized = TaskTree.initialize(
        workspace, actor="owner", project_name="Finished lease priority CLI", clock=clock
    )
    root_id = initialized["project"]["root_node_id"]
    with TaskTree.open(db_path, actor="owner", clock=clock) as tree:
        branch = tree.branch_add(root_id, title="Completed lease CLI")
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
        before_counts = _database_counts(db_path)
        claims_before = conn.execute(
            "SELECT id, actor, expires_at, released_at, release_reason, fence "
            "FROM claims ORDER BY id"
        ).fetchall()

    assert main(["leaves", str(workspace), "--sort", "lease_expires_asc", "--json"]) == 0
    priority = _json(capsys)
    assert priority["sort"] == "lease_expires_asc"
    assert [leaf["id"] for leaf in priority["leaves"]] == [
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
    by_id = {leaf["id"]: leaf for leaf in priority["leaves"]}
    assert by_id[done_leaf["id"]]["effective_status"] == "done"
    assert by_id[dropped_leaf["id"]]["effective_status"] == "dropped"
    assert by_id[done_leaf["id"]]["active_claim"] is None
    assert by_id[dropped_leaf["id"]]["active_claim"] is None
    assert by_id[free_leaf["id"]]["active_claim"] is None
    assert by_id[active_leaf["id"]]["active_claim"] is not None
    assert _database_counts(db_path) == before_counts
    with sqlite3.connect(db_path) as conn:
        assert (
            conn.execute(
                "SELECT id, actor, expires_at, released_at, release_reason, fence "
                "FROM claims ORDER BY id"
            ).fetchall()
            == claims_before
        )


def test_leaves_include_details_json_human_cursor_and_read_only(workspace, db_path, capsys):
    initialized = TaskTree.initialize(workspace, actor="owner", project_name="CLI Details")
    root_id = initialized["project"]["root_node_id"]
    rich_brief = "第一行  \n\n    第二行\t结束\n尾行 😀\u2028仍是说明"
    rich_criteria = "条件 A  \n    条件 B"
    tree = TaskTree.open(db_path, actor="owner")
    try:
        branch = tree.branch_add(root_id, title="Details queue")
        sparse = tree.leaf_add(branch["id"], title="alpha sparse")
        rich = tree.leaf_add(
            branch["id"],
            title="beta detailed",
            brief=f"  {rich_brief}\n",
            done_criteria=f"{rich_criteria}\n",
        )
        claim = tree.leaf_claim(sparse["id"])
        stored = tree.node_get(rich["id"])["node"]
        assert stored["brief"] == rich_brief
        assert stored["done_criteria"] == rich_criteria
    finally:
        tree.close()
    before_counts = _database_counts(db_path)

    assert main(["leaves", str(workspace), "--json"]) == 0
    compact = _json(capsys)
    assert [leaf["id"] for leaf in compact["leaves"]] == [sparse["id"], rich["id"]]
    assert all("brief" not in leaf and "done_criteria" not in leaf for leaf in compact["leaves"])

    assert main(["leaves", str(workspace), "--sort", "title"]) == 0
    compact_human = capsys.readouterr().out
    assert "  brief:" not in compact_human
    assert "  done criteria:" not in compact_human

    assert main(["leaves", str(workspace), "--sort", "title", "--include-details"]) == 0
    human = capsys.readouterr().out
    assert human.count("  brief:") == 1
    assert human.count("  done criteria:") == 1
    between = human.split("alpha sparse", 1)[1].split("beta detailed", 1)[0]
    assert "brief:" not in between
    assert "done criteria:" not in between

    def indented(label, value):
        lines = [f"  {label}:"] + [f"    {line}" for line in (value.splitlines() or [""])]
        return "\n".join(lines)

    assert indented("brief", rich_brief) in human
    assert indented("done criteria", rich_criteria) in human
    assert human.index("alpha sparse") < human.index("beta detailed") < human.index("  brief:")

    assert (
        main(
            [
                "leaves",
                str(workspace),
                "--sort",
                "title",
                "--limit",
                "1",
                "--include-details",
                "--json",
            ]
        )
        == 0
    )
    first = _json(capsys)
    assert [leaf["id"] for leaf in first["leaves"]] == [sparse["id"]]
    assert first["leaves"][0]["brief"] == ""
    assert first["leaves"][0]["done_criteria"] is None
    assert first["leaves"][0]["active_claim"] == {
        "actor": "owner",
        "expires_at": claim["expires_at"],
    }
    assert claim["claim_id"] not in json.dumps(first)
    assert '"fence"' not in json.dumps(first)
    cursor = first["next_cursor"]
    assert cursor is not None

    assert (
        main(
            [
                "leaves",
                str(workspace),
                "--sort",
                "title",
                "--limit",
                "1",
                "--cursor",
                cursor,
                "--json",
            ]
        )
        == 0
    )
    plain_second = _json(capsys)
    assert [leaf["id"] for leaf in plain_second["leaves"]] == [rich["id"]]
    assert "brief" not in plain_second["leaves"][0]
    assert "done_criteria" not in plain_second["leaves"][0]

    assert (
        main(
            [
                "leaves",
                str(workspace),
                "--sort",
                "title",
                "--limit",
                "1",
                "--cursor",
                cursor,
                "--include-details",
                "--json",
            ]
        )
        == 0
    )
    detailed_second = _json(capsys)
    assert [leaf["id"] for leaf in detailed_second["leaves"]] == [rich["id"]]
    assert detailed_second["leaves"][0]["brief"] == rich_brief
    assert detailed_second["leaves"][0]["done_criteria"] == rich_criteria
    assert detailed_second["total_matches"] == plain_second["total_matches"] == 2
    assert detailed_second["next_cursor"] is None
    assert detailed_second["filters"] == plain_second["filters"]
    assert compact["filters"] == first["filters"] == detailed_second["filters"]

    assert (
        main(
            [
                "leaves",
                str(workspace),
                "--sort",
                "title",
                "--include-details",
                "--json",
            ]
        )
        == 0
    )
    both = _json(capsys)
    both_by_id = {leaf["id"]: leaf for leaf in both["leaves"]}
    assert (both_by_id[rich["id"]]["brief"], both_by_id[rich["id"]]["done_criteria"]) == (
        rich_brief,
        rich_criteria,
    )
    assert (both_by_id[sparse["id"]]["brief"], both_by_id[sparse["id"]]["done_criteria"]) == (
        "",
        None,
    )
    assert _database_counts(db_path) == before_counts


def test_leaves_status_counts_json_human_filters_and_read_only(workspace, db_path, capsys):
    initialized = TaskTree.initialize(workspace, actor="owner", project_name="CLI Counts")
    root_id = initialized["project"]["root_node_id"]
    tree = TaskTree.open(db_path, actor="owner")
    try:
        branch = tree.branch_add(root_id, title="Counted CLI queue")
        tree.leaf_add(branch["id"], title="Idle")
        active = tree.leaf_add(branch["id"], title="Active")
        tree.leaf_claim(active["id"])
        blocked = tree.leaf_add(branch["id"], title="Blocked")
        tree.leaf_block(blocked["id"], reason="Waiting")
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
        archived_branch = tree.branch_add(root_id, title="Archived CLI counts")
        tree.leaf_add(archived_branch["id"], title="Archived idle")
        tree.branch_archive(archived_branch["id"])
    finally:
        tree.close()
    before_counts = _database_counts(db_path)
    expected = {
        "open": 1,
        "in_progress": 1,
        "blocked": 1,
        "done": 1,
        "dropped": 1,
    }
    expected_line = "Matched leaf status: open=1, in_progress=1, blocked=1, done=1, dropped=1"

    assert main(["leaves", str(workspace), "--json"]) == 0
    payload = _json(capsys)
    assert list(payload["status_counts"]) == [
        "open",
        "in_progress",
        "blocked",
        "done",
        "dropped",
    ]
    assert payload["status_counts"] == expected
    assert payload["total_matches"] == 5
    assert payload["filters"]["statuses"] == []

    assert main(["leaves", str(workspace)]) == 0
    human = capsys.readouterr().out.splitlines()
    assert expected_line in human
    assert human.index(expected_line) < next(
        index for index, line in enumerate(human) if line.startswith("- ")
    )

    assert main(["leaves", str(workspace), "--limit", "1"]) == 0
    paged_human = capsys.readouterr().out.splitlines()
    assert expected_line in paged_human
    assert "More results available" in "\n".join(paged_human)

    assert main(["leaves", str(workspace), "--limit", "1", "--json"]) == 0
    first = _json(capsys)
    assert first["total_matches"] == 5
    assert first["status_counts"] == expected
    cursor = first["next_cursor"]
    assert cursor is not None
    assert main(["leaves", str(workspace), "--limit", "1", "--cursor", cursor, "--json"]) == 0
    second = _json(capsys)
    assert second["total_matches"] == 5
    assert second["status_counts"] == expected
    assert [item["id"] for item in first["leaves"]] != [item["id"] for item in second["leaves"]]

    assert (
        main(
            [
                "leaves",
                str(workspace),
                "--status",
                "open",
                "--status",
                "blocked",
                "--json",
            ]
        )
        == 0
    )
    selected = _json(capsys)
    assert selected["total_matches"] == 2
    assert selected["status_counts"] == {
        "open": 1,
        "in_progress": 0,
        "blocked": 1,
        "done": 0,
        "dropped": 0,
    }

    assert main(["leaves", str(workspace), "--claimable", "--json"]) == 0
    claimable = _json(capsys)
    assert claimable["filters"]["claimable"] is True
    assert claimable["status_counts"] == {
        "open": 1,
        "in_progress": 0,
        "blocked": 0,
        "done": 0,
        "dropped": 0,
    }

    assert main(["leaves", str(workspace), "--include-archived", "--json"]) == 0
    archived = _json(capsys)
    assert archived["total_matches"] == 6
    assert archived["status_counts"] == {**expected, "open": 2}

    assert main(["leaves", str(workspace), "--title-contains", "no such leaf", "--json"]) == 0
    empty = _json(capsys)
    assert empty["total_matches"] == 0
    assert empty["status_counts"] == {
        "open": 0,
        "in_progress": 0,
        "blocked": 0,
        "done": 0,
        "dropped": 0,
    }

    assert main(["leaves", str(workspace), "--status", "blocked"]) == 0
    filtered_human = capsys.readouterr().out
    assert (
        "Matched leaf status: open=0, in_progress=0, blocked=1, done=0, dropped=0" in filtered_human
    )
    assert _database_counts(db_path) == before_counts


def test_leaves_claimed_flag_json_human_errors_cursor_and_preserves_state(
    workspace, db_path, capsys
):
    initialized = TaskTree.initialize(workspace, actor="owner", project_name="Claimed queue")
    root_id = initialized["project"]["root_node_id"]
    tree = TaskTree.open(db_path, actor="owner")
    try:
        branch = tree.branch_add(root_id, title="Current claims")
        first = tree.leaf_add(branch["id"], title="First actively claimed")
        second = tree.leaf_add(branch["id"], title="Second actively claimed")
        released = tree.leaf_add(branch["id"], title="Released claim")
        idle = tree.leaf_add(branch["id"], title="Never claimed")
        tree.leaf_claim(first["id"], lease_seconds=600)
        tree.leaf_claim(second["id"], lease_seconds=900)
        released_claim = tree.leaf_claim(released["id"], lease_seconds=600)
        tree.leaf_release(
            released["id"],
            claim_id=released_claim["claim_id"],
            fence=released_claim["fence"],
        )
        before_counts = _database_counts(db_path)
    finally:
        tree.close()

    assert main(["leaves", str(workspace), "--claimed", "--json"]) == 0
    selected = _json(capsys)
    assert selected["filters"]["claimed"] is True
    assert selected["filters"]["unclaimed"] is False
    assert [item["id"] for item in selected["leaves"]] == [first["id"], second["id"]]
    assert selected["total_matches"] == 2
    assert selected["status_counts"] == {
        "open": 0,
        "in_progress": 2,
        "blocked": 0,
        "done": 0,
        "dropped": 0,
    }
    assert all(item["active_claim"] is not None for item in selected["leaves"])
    assert "claim_id" not in json.dumps(selected)
    assert main(["leaves", str(workspace), "--json"]) == 0
    baseline = _json(capsys)
    assert baseline["filters"]["claimed"] is False
    assert len(baseline["leaves"]) == 4
    assert main(["leaves", str(workspace), "--claimed"]) == 0
    human = capsys.readouterr().out
    assert "Filters: claimed=true" in human
    assert first["title"] in human and second["title"] in human
    assert idle["title"] not in human and released["title"] not in human
    assert "Matched leaf status: open=0, in_progress=2, blocked=0, done=0, dropped=0" in human

    assert main(["leaves", str(workspace), "--claimed", "--unclaimed", "--json"]) == 1
    conflict = _json(capsys)
    assert conflict["error"]["code"] == "INVALID_ARGUMENT"
    assert conflict["error"]["details"] == {"field": "claimed"}
    assert main(["leaves", str(workspace), "--claimed", "--limit", "1", "--json"]) == 0
    first_page = _json(capsys)
    assert [item["id"] for item in first_page["leaves"]] == [first["id"]]
    assert first_page["total_matches"] == 2
    assert first_page["truncated"] is True
    cursor = first_page["next_cursor"]
    assert cursor is not None
    assert (
        main(["leaves", str(workspace), "--claimed", "--limit", "1", "--cursor", cursor, "--json"])
        == 0
    )
    second_page = _json(capsys)
    assert [item["id"] for item in second_page["leaves"]] == [second["id"]]
    assert second_page["total_matches"] == 2
    assert second_page["next_cursor"] is None
    assert main(["leaves", str(workspace), "--limit", "1", "--cursor", cursor, "--json"]) == 1
    mismatch = _json(capsys)
    assert mismatch["error"]["code"] == "INVALID_ARGUMENT"
    assert mismatch["error"]["details"] == {"field": "cursor"}
    assert _database_counts(db_path) == before_counts


def test_leaves_parent_title_sort_json_human_errors_cursor_and_read_only(
    workspace, db_path, capsys
):
    initialized = TaskTree.initialize(workspace, actor="owner", project_name="Parent group CLI")
    root_id = initialized["project"]["root_node_id"]
    with TaskTree.open(db_path, actor="owner") as tree:
        zeta = tree.branch_add(root_id, title="Zeta parent")
        zeta_first = tree.leaf_add(zeta["id"], title="zeta first")
        wide = tree.branch_add(root_id, title="ＡＬＰＨＡ")
        wide_leaf = tree.leaf_add(wide["id"], title="wide alpha leaf")
        alpha = tree.branch_add(root_id, title="alpha")
        alpha_leaf = tree.leaf_add(alpha["id"], title="plain alpha leaf")
        punctuation = tree.branch_add(root_id, title="! Group")
        punctuated = tree.leaf_add(punctuation["id"], title="punctuation leaf")
        done_claim = tree.leaf_claim(punctuated["id"])
        tree.leaf_finish(
            punctuated["id"],
            claim_id=done_claim["claim_id"],
            fence=done_claim["fence"],
            outcome="done",
        )
        zeta_second = tree.leaf_add(zeta["id"], title="zeta second")
        chinese = tree.branch_add(root_id, title="任务组")
        chinese_leaf = tree.leaf_add(chinese["id"], title="中文叶")

    before_counts = _database_counts(db_path)
    created_order = [
        zeta_first["id"],
        wide_leaf["id"],
        alpha_leaf["id"],
        punctuated["id"],
        zeta_second["id"],
        chinese_leaf["id"],
    ]
    grouped = [
        punctuated["id"],
        wide_leaf["id"],
        alpha_leaf["id"],
        zeta_first["id"],
        zeta_second["id"],
        chinese_leaf["id"],
    ]
    assert main(["leaves", str(workspace), "--json"]) == 0
    default_payload = _json(capsys)
    assert default_payload["sort"] == "created"
    assert [leaf["id"] for leaf in default_payload["leaves"]] == created_order

    assert main(["leaves", str(workspace), "--sort", "parent_title", "--json"]) == 0
    payload = _json(capsys)
    assert payload["sort"] == "parent_title"
    assert payload["total_matches"] == 6
    assert [leaf["id"] for leaf in payload["leaves"]] == grouped
    parent_titles = {leaf["id"]: leaf["parent_title"] for leaf in payload["leaves"]}
    assert parent_titles[wide_leaf["id"]] == "ＡＬＰＨＡ"
    assert parent_titles[alpha_leaf["id"]] == "alpha"
    assert parent_titles[punctuated["id"]] == "! Group"

    assert main(["leaves", str(workspace), "--sort", "parent_title"]) == 0
    human = capsys.readouterr().out
    assert f"task-tree leaves {__version__}" in human
    assert "Filters: sort=parent_title" in human
    lines = [line.strip() for line in human.splitlines()]
    positions = [
        lines.index(title)
        for title in (
            "punctuation leaf",
            "wide alpha leaf",
            "plain alpha leaf",
            "zeta first",
            "zeta second",
            "中文叶",
        )
    ]
    assert positions == sorted(positions)

    assert (
        main(
            [
                "leaves",
                str(workspace),
                "--status",
                "open",
                "--sort",
                "parent_title",
                "--limit",
                "2",
                "--json",
            ]
        )
        == 0
    )
    open_first = _json(capsys)
    assert open_first["filters"]["status"] == "open"
    assert [leaf["id"] for leaf in open_first["leaves"]] == [
        wide_leaf["id"],
        alpha_leaf["id"],
    ]
    assert open_first["total_matches"] == 5
    assert open_first["status_counts"] == {
        "open": 5,
        "in_progress": 0,
        "blocked": 0,
        "done": 0,
        "dropped": 0,
    }
    open_cursor = open_first["next_cursor"]
    assert open_cursor
    assert (
        main(
            [
                "leaves",
                str(workspace),
                "--status",
                "open",
                "--sort",
                "parent_title",
                "--limit",
                "3",
                "--cursor",
                open_cursor,
                "--json",
            ]
        )
        == 0
    )
    open_second = _json(capsys)
    assert [leaf["id"] for leaf in open_second["leaves"]] == [
        zeta_first["id"],
        zeta_second["id"],
        chinese_leaf["id"],
    ]
    assert open_second["total_matches"] == 5
    assert open_second["status_counts"] == open_first["status_counts"]
    assert open_second["next_cursor"] is None

    assert main(["leaves", str(workspace), "--sort", "parent_title", "--limit", "2", "--json"]) == 0
    first_page = _json(capsys)
    assert [leaf["id"] for leaf in first_page["leaves"]] == grouped[:2]
    assert first_page["sort"] == "parent_title"
    assert first_page["total_matches"] == 6
    assert first_page["truncated"] is True
    cursor = first_page["next_cursor"]
    assert cursor
    assert main(["leaves", str(workspace), "--limit", "2", "--cursor", cursor, "--json"]) == 1
    mismatch = _json(capsys)
    assert mismatch["error"]["code"] == "INVALID_ARGUMENT"
    assert mismatch["error"]["details"] == {"field": "cursor"}
    assert (
        main(
            [
                "leaves",
                str(workspace),
                "--sort",
                "parent_title",
                "--limit",
                "4",
                "--cursor",
                cursor,
                "--json",
            ]
        )
        == 0
    )
    second_page = _json(capsys)
    assert [leaf["id"] for leaf in second_page["leaves"]] == grouped[2:]
    assert second_page["sort"] == "parent_title"
    assert second_page["total_matches"] == 6
    assert second_page["next_cursor"] is None
    assert _database_counts(db_path) == before_counts

    for invalid_sort in ("parent", "PARENT_TITLE", "parent_title "):
        with pytest.raises(SystemExit) as caught:
            main(["leaves", str(workspace), "--sort", invalid_sort])
        assert caught.value.code == 2


def test_leaves_parent_title_contains_json_human_errors_and_cursor(workspace, db_path, capsys):
    initialized = TaskTree.initialize(workspace, actor="owner", project_name="Parent filter CLI")
    root_id = initialized["project"]["root_node_id"]
    with TaskTree.open(db_path, actor="owner") as tree:
        alpha = tree.branch_add(root_id, title="Firmware Program")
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
    before_counts = _database_counts(db_path)

    assert (
        main(["leaves", str(workspace), "--parent-title-contains", "  firmware  ", "--json"]) == 0
    )
    payload = _json(capsys)
    assert payload["command"] == "leaves"
    assert payload["filters"]["parent_title_contains"] == "firmware"
    assert payload["filters"]["title_contains"] is None
    assert [leaf["id"] for leaf in payload["leaves"]] == [first["id"], second["id"]]
    assert payload["total_matches"] == 2
    assert payload["status_counts"] == {
        "open": 1,
        "in_progress": 0,
        "blocked": 1,
        "done": 0,
        "dropped": 0,
    }
    assert payload["next_cursor"] is None

    assert (
        main(
            [
                "leaves",
                str(workspace),
                "--parent-title-contains",
                "firmware",
                "--include-archived",
                "--json",
            ]
        )
        == 0
    )
    included = _json(capsys)
    assert [leaf["id"] for leaf in included["leaves"]] == [
        first["id"],
        second["id"],
        archived["id"],
    ]
    assert included["filters"]["include_archived"] is True

    assert (
        main(
            [
                "leaves",
                str(workspace),
                "--parent-title-contains",
                "firmware",
                "--title-contains",
                "blocked",
                "--json",
            ]
        )
        == 0
    )
    both = _json(capsys)
    assert [leaf["id"] for leaf in both["leaves"]] == [second["id"]]
    assert both["filters"]["parent_title_contains"] == "firmware"
    assert both["filters"]["title_contains"] == "blocked"

    assert (
        main(
            [
                "leaves",
                str(workspace),
                "--parent-title-contains",
                "firmware",
                "--branch",
                nested["id"],
                "--json",
            ]
        )
        == 0
    )
    assert _json(capsys)["leaves"] == []

    assert main(["leaves", str(workspace), "--parent-title-contains", "  FIRMWARE program  "]) == 0
    human = capsys.readouterr().out
    assert f"task-tree leaves {__version__}" in human
    assert "Filters: parent_title_contains=FIRMWARE program" in human
    assert first["title"] in human
    assert second["title"] not in human
    assert nested_leaf["title"] not in human
    assert garden_leaf["title"] not in human
    assert archived["title"] not in human

    assert (
        main(
            [
                "leaves",
                str(workspace),
                "--parent-title-contains",
                "firmware",
                "--limit",
                "1",
                "--json",
            ]
        )
        == 0
    )
    first_page = _json(capsys)
    assert [leaf["id"] for leaf in first_page["leaves"]] == [first["id"]]
    assert first_page["truncated"] is True
    assert first_page["total_matches"] == 2
    assert (
        main(
            [
                "leaves",
                str(workspace),
                "--parent-title-contains",
                "  ＦＩＲＭＷＡＲＥ  ",
                "--limit",
                "1",
                "--cursor",
                first_page["next_cursor"],
                "--json",
            ]
        )
        == 0
    )
    resumed = _json(capsys)
    assert resumed["filters"]["parent_title_contains"] == "ＦＩＲＭＷＡＲＥ"
    assert [leaf["id"] for leaf in resumed["leaves"]] == [second["id"]]
    assert resumed["total_matches"] == 2
    assert resumed["status_counts"] == first_page["status_counts"]
    assert resumed["truncated"] is False
    assert resumed["next_cursor"] is None
    assert (
        main(
            [
                "leaves",
                str(workspace),
                "--parent-title-contains",
                "beta",
                "--cursor",
                first_page["next_cursor"],
                "--json",
            ]
        )
        == 1
    )
    mismatch = _json(capsys)
    assert mismatch["error"]["code"] == "INVALID_ARGUMENT"
    assert mismatch["error"]["details"] == {"field": "cursor"}

    for invalid in ("", "   ", "a\nb"):
        assert main(["leaves", str(workspace), "--parent-title-contains", invalid, "--json"]) == 1
        error = _json(capsys)
        assert error["error"]["code"] == "INVALID_ARGUMENT"
        assert error["error"]["details"] == {"field": "parent_title_contains"}
    assert _database_counts(db_path) == before_counts


def test_leaves_include_ancestor_path_json_human_cursor_and_read_only(workspace, db_path, capsys):
    initialized = TaskTree.initialize(workspace, actor="owner", project_name="CLI Ancestor Path")
    root_id = initialized["project"]["root_node_id"]
    tree = TaskTree.open(db_path, actor="owner")
    try:
        root_title = tree.node_get(root_id)["node"]["title"]
        top = tree.branch_add(root_id, title="Top / 顶层")
        nested = tree.branch_add(top["id"], title='Nested " / \\ 🚀')
        deep = tree.leaf_add(
            nested["id"], title="Deep node", brief="deep brief", done_criteria="deep done"
        )
        shallow = tree.leaf_add(top["id"], title="Shallow node")
        retired = tree.branch_add(top["id"], title="Retired branch")
        archived_leaf = tree.leaf_add(retired["id"], title="Archived leaf")
        tree.branch_archive(retired["id"])
        claim = tree.leaf_claim(deep["id"])
    finally:
        tree.close()
    before_counts = _database_counts(db_path)
    root_path = [{"id": root_id, "title": root_title}]
    top_path = root_path + [{"id": top["id"], "title": top["title"]}]
    deep_path = top_path + [{"id": nested["id"], "title": nested["title"]}]
    retired_path = top_path + [{"id": retired["id"], "title": retired["title"]}]

    assert main(["leaves", str(workspace), "--sort", "title", "--json"]) == 0
    compact = _json(capsys)
    assert [leaf["id"] for leaf in compact["leaves"]] == [deep["id"], shallow["id"]]
    assert all("ancestor_path" not in leaf for leaf in compact["leaves"])
    assert "include_ancestor_path" not in compact["filters"]

    assert (
        main(
            [
                "leaves",
                str(workspace),
                "--sort",
                "title",
                "--include-ancestor-path",
                "--json",
            ]
        )
        == 0
    )
    projected = _json(capsys)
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
    assert [leaf["id"] for leaf in projected["leaves"]] == [deep["id"], shallow["id"]]
    assert {leaf["id"]: leaf["ancestor_path"] for leaf in projected["leaves"]} == {
        deep["id"]: deep_path,
        shallow["id"]: top_path,
    }
    assert all("brief" not in leaf and "done_criteria" not in leaf for leaf in projected["leaves"])
    serialized = json.dumps(projected, ensure_ascii=False)
    assert claim["claim_id"] not in serialized
    assert '"fence"' not in serialized

    assert main(["leaves", str(workspace), "--sort", "title"]) == 0
    assert "  path:" not in capsys.readouterr().out
    assert (
        main(
            [
                "leaves",
                str(workspace),
                "--sort",
                "title",
                "--include-ancestor-path",
            ]
        )
        == 0
    )
    human = capsys.readouterr().out
    assert human.count("  path:") == 2
    path_lines = [line for line in human.splitlines() if line.startswith("  path: ")]
    assert [json.loads(line.removeprefix("  path: ")) for line in path_lines] == [
        [root_title, top["title"], nested["title"]],
        [root_title, top["title"]],
    ]
    assert (
        f"  path: {json.dumps([root_title, top['title'], nested['title']], ensure_ascii=False)}\n"
        in human
    )
    assert f"  path: {json.dumps([root_title, top['title']], ensure_ascii=False)}\n" in human
    assert human.index("  branch:") < human.index("  path:") < human.index("  created:")

    assert main(["leaves", str(workspace), "--sort", "title", "--limit", "1", "--json"]) == 0
    plain_first = _json(capsys)
    assert (
        main(
            [
                "leaves",
                str(workspace),
                "--sort",
                "title",
                "--limit",
                "1",
                "--include-details",
                "--include-ancestor-path",
                "--json",
            ]
        )
        == 0
    )
    first = _json(capsys)
    assert [leaf["id"] for leaf in first["leaves"]] == [deep["id"]]
    assert first["leaves"][0]["brief"] == "deep brief"
    assert first["leaves"][0]["done_criteria"] == "deep done"
    assert first["leaves"][0]["ancestor_path"] == deep_path
    assert first["next_cursor"] == plain_first["next_cursor"]
    cursor = first["next_cursor"]

    assert (
        main(
            [
                "leaves",
                str(workspace),
                "--sort",
                "title",
                "--limit",
                "1",
                "--cursor",
                cursor,
                "--json",
            ]
        )
        == 0
    )
    plain_second = _json(capsys)
    assert [leaf["id"] for leaf in plain_second["leaves"]] == [shallow["id"]]
    assert "ancestor_path" not in plain_second["leaves"][0]
    assert (
        main(
            [
                "leaves",
                str(workspace),
                "--sort",
                "title",
                "--limit",
                "1",
                "--cursor",
                cursor,
                "--include-ancestor-path",
                "--json",
            ]
        )
        == 0
    )
    resumed = _json(capsys)
    assert [leaf["id"] for leaf in resumed["leaves"]] == [shallow["id"]]
    assert resumed["leaves"][0]["ancestor_path"] == top_path
    assert resumed["total_matches"] == plain_second["total_matches"] == 2
    assert resumed["status_counts"] == plain_second["status_counts"]
    assert resumed["next_cursor"] is None
    assert resumed["truncated"] is False

    assert (
        main(
            [
                "leaves",
                str(workspace),
                "--status",
                "open",
                "--sort",
                "title",
                "--include-archived",
                "--include-ancestor-path",
                "--json",
            ]
        )
        == 0
    )
    archived = _json(capsys)
    archived_by_id = {leaf["id"]: leaf for leaf in archived["leaves"]}
    assert set(archived_by_id) == {shallow["id"], archived_leaf["id"]}
    assert archived_by_id[shallow["id"]]["ancestor_path"] == top_path
    assert archived_by_id[archived_leaf["id"]]["archived"] is True
    assert archived_by_id[archived_leaf["id"]]["ancestor_path"] == retired_path
    assert _database_counts(db_path) == before_counts


def test_leaves_help_describes_current_ancestor_path_rendering(capsys):
    with pytest.raises(SystemExit) as exc_info:
        main(["leaves", "--help"])

    assert exc_info.value.code == 0
    help_text = " ".join(capsys.readouterr().out.split())
    assert "Human output joins titles with ' / '." not in help_text
    assert (
        "Human output prints a 'path:' line containing a JSON array of current ancestor titles."
        in help_text
    )
    assert (
        "Quotes, backslashes, and control characters are escaped as standard JSON; "
        "non-ASCII titles remain readable." in help_text
    )
    # argparse may wrap after the hyphen in "current-page".
    normalized = help_text.replace("current- page", "current-page")
    assert "This is a current-page projection, not a filter or cursor option." in normalized
    assert "Use --json for structured data." in help_text


def test_leaves_created_desc_json_human_cursor_and_read_only_command(
    workspace, db_path, clock, capsys
):
    initialized = TaskTree.initialize(
        workspace, actor="owner", project_name="Created descending leaves CLI", clock=clock
    )
    root_id = initialized["project"]["root_node_id"]
    with TaskTree.open(db_path, actor="owner", clock=clock) as tree:
        branch = tree.branch_add(root_id, title="Creation review CLI")
        oldest = tree.leaf_add(branch["id"], title="Zeta oldest")
        old_tie = tree.leaf_add(branch["id"], title="Alpha same old time")
        clock.advance(seconds=10)
        middle = tree.leaf_add(branch["id"], title="Middle created")
        clock.advance(seconds=10)
        newest = tree.leaf_add(branch["id"], title="Newest created")
        new_tie = tree.leaf_add(branch["id"], title="Beta same new time")
        tree.leaf_edit(oldest["id"], revision=oldest["revision"], title="Edited oldest zeta")
    before = list(db_path.read_bytes())

    assert main(["leaves", str(workspace), "--json"]) == 0
    default_payload = _json(capsys)
    assert default_payload["sort"] == "created"
    assert [leaf["id"] for leaf in default_payload["leaves"]] == [
        oldest["id"],
        old_tie["id"],
        middle["id"],
        newest["id"],
        new_tie["id"],
    ]

    assert main(["leaves", str(workspace), "--sort", "created_desc", "--json"]) == 0
    newest_payload = _json(capsys)
    expected = [
        newest["id"],
        new_tie["id"],
        middle["id"],
        oldest["id"],
        old_tie["id"],
    ]
    assert newest_payload["sort"] == "created_desc"
    assert [leaf["id"] for leaf in newest_payload["leaves"]] == expected
    assert newest_payload["total_matches"] == 5
    assert newest_payload["truncated"] is False
    by_id = {leaf["id"]: leaf for leaf in newest_payload["leaves"]}
    assert by_id[newest["id"]]["created_at"] == by_id[new_tie["id"]]["created_at"]
    assert by_id[newest["id"]]["created_at"] > by_id[middle["id"]]["created_at"]
    assert by_id[oldest["id"]]["updated_at"] > by_id[oldest["id"]]["created_at"]

    assert main(["leaves", str(workspace), "--sort", "created_desc"]) == 0
    human = capsys.readouterr().out
    assert f"task-tree leaves {__version__}" in human
    assert "Filters: sort=created_desc" in human
    positions = [human.index(f"  {by_id[leaf_id]['title']}\n") for leaf_id in expected]
    assert positions == sorted(positions)
    assert f"  created: {by_id[newest['id']]['created_at']}\n" in human

    assert main(["leaves", str(workspace), "--sort", "created_desc", "--limit", "2", "--json"]) == 0
    first_page = _json(capsys)
    assert [leaf["id"] for leaf in first_page["leaves"]] == expected[:2]
    cursor = first_page["next_cursor"]
    assert cursor
    assert main(["leaves", str(workspace), "--limit", "2", "--cursor", cursor, "--json"]) == 1
    mismatch = _json(capsys)
    assert mismatch["error"]["code"] == "INVALID_ARGUMENT"
    assert mismatch["error"]["details"] == {"field": "cursor"}
    assert (
        main(
            [
                "leaves",
                str(workspace),
                "--sort",
                "created_desc",
                "--limit",
                "3",
                "--cursor",
                cursor,
                "--json",
            ]
        )
        == 0
    )
    second_page = _json(capsys)
    assert [leaf["id"] for leaf in second_page["leaves"]] == expected[2:]
    assert second_page["sort"] == "created_desc"
    assert second_page["total_matches"] == 5
    assert second_page["next_cursor"] is None
    assert list(db_path.read_bytes()) == before
