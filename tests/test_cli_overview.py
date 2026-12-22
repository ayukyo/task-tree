from __future__ import annotations

import copy
import json
import sqlite3
from datetime import datetime, timedelta, timezone

import pytest

from task_tree import TaskTree, __version__
from task_tree.cli import _print_overview, main
from task_tree.clock import SystemClock


class _FixedClock:
    def __init__(self, value: datetime) -> None:
        self.value = value

    def now(self) -> datetime:
        return self.value


def _json(capsys) -> dict:
    return json.loads(capsys.readouterr().out)


def _database_counts(db_path) -> dict[str, int]:
    with sqlite3.connect(db_path) as conn:
        return {
            table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            for table in ("nodes", "claims", "outputs", "sediments", "events")
        }


def _seed_overview_workspace(workspace, db_path) -> dict[str, dict]:
    now = SystemClock().now()
    initialized = TaskTree.initialize(
        workspace,
        actor="owner",
        project_name="CLI Overview",
        clock=SystemClock(),
    )
    root_id = initialized["project"]["root_node_id"]
    with TaskTree.open(db_path, actor="owner", clock=SystemClock()) as tree:
        branch_a = tree.branch_add(root_id, title="Branch A")
        nested = tree.branch_add(branch_a["id"], title="Nested A")
        branch_b = tree.branch_add(root_id, title="Branch B")
        archived_branch = tree.branch_add(root_id, title="Archived branch")
        open_leaf = tree.leaf_add(branch_a["id"], title="Ready leaf")
        claimed_leaf = tree.leaf_add(branch_a["id"], title="Active leaf")
        claim = tree.leaf_claim(claimed_leaf["id"])
        blocked_leaf = tree.leaf_add(branch_b["id"], title="Blocked leaf")
        tree.leaf_block(blocked_leaf["id"], reason="Waiting for hardware")
        archived_leaf = tree.leaf_add(archived_branch["id"], title="Archived leaf")
        tree.branch_archive(archived_branch["id"])
    with TaskTree.open(
        db_path,
        actor="owner",
        clock=_FixedClock(now - timedelta(days=90)),
    ) as old_tree:
        dormant_branch = old_tree.branch_add(root_id, title="Dormant branch")
        dormant_leaf = old_tree.leaf_add(dormant_branch["id"], title="Old leaf")
    return {
        "root": {"id": root_id},
        "branch_a": branch_a,
        "nested": nested,
        "branch_b": branch_b,
        "archived_branch": archived_branch,
        "open_leaf": open_leaf,
        "claimed_leaf": claimed_leaf,
        "claim": claim,
        "blocked_leaf": blocked_leaf,
        "archived_leaf": archived_leaf,
        "dormant_branch": dormant_branch,
        "dormant_leaf": dormant_leaf,
    }


def test_overview_json_scope_pagination_dormancy_and_read_only(workspace, db_path, capsys):
    nodes = _seed_overview_workspace(workspace, db_path)
    before_counts = _database_counts(db_path)
    expected_visible_ids = [
        nodes["root"]["id"],
        nodes["dormant_branch"]["id"],
        nodes["branch_a"]["id"],
        nodes["branch_b"]["id"],
        nodes["dormant_leaf"]["id"],
        nodes["nested"]["id"],
        nodes["open_leaf"]["id"],
        nodes["claimed_leaf"]["id"],
        nodes["blocked_leaf"]["id"],
    ]

    assert main(["overview", str(workspace), "--json"]) == 0
    payload = _json(capsys)
    assert payload["command"] == "overview"
    assert payload["version"] == __version__
    assert payload["workspace"] == str(workspace.resolve())
    assert payload["project"]["name"] == "CLI Overview"
    assert payload["schema_version"] == 3
    assert payload["include_archived"] is False
    assert payload["branch_id"] is None
    assert payload["max_depth"] == 2
    assert payload["limit"] == 100
    assert payload["dormant_after_days"] == 30
    assert payload["truncated"] is False
    assert payload["truncated_reasons"] == []
    assert payload["next_cursor"] is None
    assert payload["leaf_status_counts"] == {
        "open": 2,
        "in_progress": 1,
        "blocked": 1,
        "done": 0,
        "dropped": 0,
    }
    assert payload["total_visible_nodes"] == len(expected_visible_ids)
    assert [node["id"] for node in payload["nodes"]] == expected_visible_ids
    by_id = {node["id"]: node for node in payload["nodes"]}
    assert by_id[nodes["root"]["id"]]["child_count"] == 3
    assert by_id[nodes["branch_a"]["id"]]["child_count"] == 3
    assert by_id[nodes["claimed_leaf"]["id"]]["active_claim"] == {
        "actor": "owner",
        "expires_at": nodes["claim"]["expires_at"],
    }
    assert "claim_id" not in by_id[nodes["claimed_leaf"]["id"]]["active_claim"]
    assert "fence" not in by_id[nodes["claimed_leaf"]["id"]]["active_claim"]
    assert by_id[nodes["dormant_branch"]["id"]]["dormant"] is True
    assert by_id[nodes["branch_a"]["id"]]["dormant"] is False
    assert by_id[nodes["branch_b"]["id"]]["dormant"] is False
    assert all(node["archived"] is False for node in payload["nodes"])
    assert nodes["archived_branch"]["id"] not in by_id
    assert nodes["archived_leaf"]["id"] not in by_id

    assert main(["overview", str(workspace), "--include-archived", "--json"]) == 0
    archived = _json(capsys)
    archived_by_id = {node["id"]: node for node in archived["nodes"]}
    assert archived["include_archived"] is True
    assert archived["total_visible_nodes"] == 11
    assert archived_by_id[nodes["archived_branch"]["id"]]["archived"] is True
    assert archived_by_id[nodes["archived_leaf"]["id"]]["archived"] is True
    assert archived_by_id[nodes["root"]["id"]]["child_count"] == 4
    assert archived["leaf_status_counts"]["open"] == 3

    assert main(["overview", str(workspace), "--max-depth", "1", "--json"]) == 0
    shallow = _json(capsys)
    assert [node["id"] for node in shallow["nodes"]] == [
        nodes["root"]["id"],
        nodes["dormant_branch"]["id"],
        nodes["branch_a"]["id"],
        nodes["branch_b"]["id"],
    ]
    assert shallow["max_depth"] == 1
    assert shallow["total_visible_nodes"] == 4
    assert shallow["truncated"] is True
    assert shallow["truncated_reasons"] == ["max_depth"]
    assert shallow["next_cursor"] is None
    assert shallow["leaf_status_counts"] == {
        "open": 0,
        "in_progress": 0,
        "blocked": 0,
        "done": 0,
        "dropped": 0,
    }
    assert shallow["scope_leaf_status_counts"] == {
        "open": 2,
        "in_progress": 1,
        "blocked": 1,
        "done": 0,
        "dropped": 0,
    }

    assert main(["overview", str(workspace), "--dormant-after-days", "3650", "--json"]) == 0
    fresh = _json(capsys)
    assert fresh["dormant_after_days"] == 3650
    assert all(node["dormant"] is False for node in fresh["nodes"])

    paged_ids: list[str] = []
    cursor = None
    pages = 0
    while True:
        arguments = ["overview", str(workspace), "--limit", "2", "--json"]
        if cursor is not None:
            arguments += ["--cursor", cursor]
        assert main(arguments) == 0
        page = _json(capsys)
        pages += 1
        assert page["total_visible_nodes"] == len(expected_visible_ids)
        assert page["limit"] == 2
        paged_ids.extend(node["id"] for node in page["nodes"])
        if pages == 1:
            assert len(page["nodes"]) == 2
            assert page["truncated"] is True
            assert page["truncated_reasons"] == ["max_nodes"]
            assert page["next_cursor"] is not None
        cursor = page["next_cursor"]
        if cursor is None:
            assert page["truncated"] is False
            break
    assert pages == 5
    assert paged_ids == expected_visible_ids
    assert _database_counts(db_path) == before_counts
    assert main(["overview", str(workspace)]) == 0
    human_lines = capsys.readouterr().out.splitlines()
    assert (
        f"    - [branch; children=0; leaves: none] Nested A ({nodes['nested']['id']})"
        in human_lines
    )


def test_overview_human_output_hierarchy_filters_and_environment(
    workspace, db_path, monkeypatch, capsys
):
    now = SystemClock().now()
    initialized = TaskTree.initialize(
        workspace,
        actor="owner",
        project_name="首次接入项目",
        clock=SystemClock(),
    )
    root_id = initialized["project"]["root_node_id"]
    with TaskTree.open(db_path, actor="owner", clock=SystemClock()) as tree:
        active_branch = tree.branch_add(root_id, title="交付分支")
        running_leaf = tree.leaf_add(active_branch["id"], title="正在执行的叶子")
        running_claim = tree.leaf_claim(running_leaf["id"])
        blocked_leaf = tree.leaf_add(active_branch["id"], title="被阻塞的叶子")
        tree.leaf_block(blocked_leaf["id"], reason="等待串口设备")
    with TaskTree.open(
        db_path,
        actor="owner",
        clock=_FixedClock(now - timedelta(days=90)),
    ) as old_tree:
        dormant_branch = old_tree.branch_add(root_id, title="休眠分支")
        dormant_leaf = old_tree.leaf_add(dormant_branch["id"], title="旧叶子")

    monkeypatch.setenv("TASK_TREE_WORKSPACE", str(workspace))
    assert main(["overview"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    lines = captured.out.splitlines()
    assert lines[0] == f"task-tree overview {__version__}"
    assert lines[1] == "Project: 首次接入项目 (schema v3)"
    assert lines[2] == "Tree: 6 shown, 6 visible (max depth 2, limit 100)"
    assert lines[3] == "Visible leaf status: open=1, in_progress=1, blocked=1, done=0, dropped=0"
    assert lines[4] == "Scope leaf status: open=1, in_progress=1, blocked=1, done=0, dropped=0"
    assert lines[5] == (
        f"- [branch; children=2; leaves: open=1, in_progress=1, blocked=1] 首次接入项目 ({root_id})"
    )
    assert lines[6] == (
        f"  - [branch; children=1; leaves: open=1; dormant] 休眠分支 ({dormant_branch['id']})"
    )
    assert lines[7] == f"    - [leaf; open] 旧叶子 ({dormant_leaf['id']})"
    assert lines[8] == (
        f"  - [branch; children=2; leaves: in_progress=1, blocked=1] "
        f"交付分支 ({active_branch['id']})"
    )
    assert lines[9] == (
        f"    - [leaf; in_progress; claimed by owner until {running_claim['expires_at']}] "
        f"正在执行的叶子 ({running_leaf['id']})"
    )
    assert lines[10] == f"    - [leaf; blocked] 被阻塞的叶子 ({blocked_leaf['id']})"
    assert "expires_at=" not in captured.out

    assert main(["overview", "--max-depth", "1"]) == 0
    shallow = capsys.readouterr().out
    assert "Tree: 3 shown, 3 visible (max depth 1, limit 100)" in shallow
    assert "正在执行的叶子" not in shallow
    assert "Truncated: max_depth" in shallow
    assert "More results available" not in shallow
    assert "To continue:" not in shallow
    assert main(["overview", "--max-depth", "1", "--json"]) == 0
    shallow_json = _json(capsys)
    assert shallow_json["leaf_status_counts"] == {
        "open": 0,
        "in_progress": 0,
        "blocked": 0,
        "done": 0,
        "dropped": 0,
    }
    shallow_by_id = {node["id"]: node for node in shallow_json["nodes"]}
    assert shallow_by_id[root_id]["subtree_leaf_status_counts"] == {
        "open": 1,
        "in_progress": 1,
        "blocked": 1,
        "done": 0,
        "dropped": 0,
    }
    assert shallow_by_id[active_branch["id"]]["subtree_leaf_status_counts"] == {
        "open": 0,
        "in_progress": 1,
        "blocked": 1,
        "done": 0,
        "dropped": 0,
    }

    assert main(["overview", "--limit", "2"]) == 0
    first_page = capsys.readouterr().out
    assert "Tree: 2 shown, 6 visible (max depth 2, limit 2)" in first_page
    assert "Truncated: max_nodes" in first_page
    assert "More results available; next cursor:" in first_page
    assert (
        "To continue: repeat the same filters and options, "
        "passing the cursor above as --cursor." in first_page
    )
    assert root_id in first_page
    assert dormant_branch["id"] in first_page
    assert active_branch["id"] not in first_page

    assert main(["overview", "--dormant-after-days", "3650"]) == 0
    tuned = capsys.readouterr().out
    assert "Filters: dormant_after_days=3650" in tuned
    assert f"  - [branch; children=1; leaves: open=1] 休眠分支 ({dormant_branch['id']})" in tuned
    assert "[branch; children=1; dormant]" not in tuned

    assert main(["overview", "--include-archived", "--json"]) == 0
    data = _json(capsys)
    assert data["workspace"] == str(workspace.resolve())
    assert data["include_archived"] is True


@pytest.mark.parametrize(
    ("arguments", "code"),
    [
        (["--max-depth", "0"], "INVALID_ARGUMENT"),
        (["--max-depth", "11"], "INVALID_ARGUMENT"),
        (["--limit", "0"], "INVALID_ARGUMENT"),
        (["--limit", "501"], "INVALID_ARGUMENT"),
        (["--dormant-after-days", "0"], "INVALID_ARGUMENT"),
        (["--dormant-after-days", "3651"], "INVALID_ARGUMENT"),
        (["--cursor", "not-a-cursor"], "INVALID_ARGUMENT"),
    ],
)
def test_overview_json_domain_errors(workspace, arguments, code, capsys):
    TaskTree.initialize(workspace, actor="owner", project_name="Errors")
    assert main(["overview", str(workspace), *arguments, "--json"]) == 1
    payload = _json(capsys)
    assert payload["ok"] is False
    assert payload["error"]["code"] == code


def test_overview_missing_workspace_errors(workspace, capsys):
    assert main(["overview", str(workspace), "--json"]) == 1
    payload = _json(capsys)
    assert payload["ok"] is False
    assert payload["error"]["code"] == "NOT_FOUND"

    assert main(["overview", str(workspace)]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "error [NOT_FOUND]" in captured.err


def test_overview_branch_scope_json_depth_counts_pagination_and_human(workspace, db_path, capsys):
    nodes = _seed_overview_workspace(workspace, db_path)
    with TaskTree.open(db_path, actor="owner", clock=SystemClock()) as tree:
        grandchild = tree.leaf_add(nodes["nested"]["id"], title="Deep scoped leaf")

    assert main(["overview", str(workspace), "--branch", nodes["branch_a"]["id"], "--json"]) == 0
    payload = _json(capsys)
    assert payload["branch_id"] == nodes["branch_a"]["id"]
    assert [node["id"] for node in payload["nodes"]] == [
        nodes["branch_a"]["id"],
        nodes["nested"]["id"],
        nodes["open_leaf"]["id"],
        nodes["claimed_leaf"]["id"],
        grandchild["id"],
    ]
    assert [node["depth"] for node in payload["nodes"]] == [0, 1, 1, 1, 2]
    assert payload["total_visible_nodes"] == 5
    assert payload["leaf_status_counts"] == {
        "open": 2,
        "in_progress": 1,
        "blocked": 0,
        "done": 0,
        "dropped": 0,
    }
    assert payload["truncated"] is False
    assert payload["next_cursor"] is None
    by_id = {node["id"]: node for node in payload["nodes"]}
    assert by_id[nodes["branch_a"]["id"]]["parent_id"] == nodes["root"]["id"]
    assert by_id[nodes["nested"]["id"]]["child_count"] == 1
    assert by_id[nodes["branch_a"]["id"]]["subtree_leaf_status_counts"] == {
        "open": 2,
        "in_progress": 1,
        "blocked": 0,
        "done": 0,
        "dropped": 0,
    }
    assert by_id[nodes["nested"]["id"]]["subtree_leaf_status_counts"] == {
        "open": 1,
        "in_progress": 0,
        "blocked": 0,
        "done": 0,
        "dropped": 0,
    }
    assert nodes["root"]["id"] not in by_id
    assert nodes["branch_b"]["id"] not in by_id
    assert nodes["open_leaf"]["id"] in by_id
    assert by_id[nodes["claimed_leaf"]["id"]]["active_claim"]["actor"] == "owner"

    assert (
        main(
            [
                "overview",
                str(workspace),
                "--branch",
                nodes["branch_a"]["id"],
                "--max-depth",
                "1",
                "--json",
            ]
        )
        == 0
    )
    shallow = _json(capsys)
    assert [node["id"] for node in shallow["nodes"]] == [
        nodes["branch_a"]["id"],
        nodes["nested"]["id"],
        nodes["open_leaf"]["id"],
        nodes["claimed_leaf"]["id"],
    ]
    assert [node["depth"] for node in shallow["nodes"]] == [0, 1, 1, 1]
    assert shallow["total_visible_nodes"] == 4
    assert shallow["leaf_status_counts"]["open"] == 1
    assert shallow["leaf_status_counts"]["in_progress"] == 1
    assert shallow["truncated_reasons"] == ["max_depth"]
    assert grandchild["id"] not in {node["id"] for node in shallow["nodes"]}
    shallow_by_id = {node["id"]: node for node in shallow["nodes"]}
    assert shallow_by_id[nodes["branch_a"]["id"]]["subtree_leaf_status_counts"] == {
        "open": 2,
        "in_progress": 1,
        "blocked": 0,
        "done": 0,
        "dropped": 0,
    }
    assert shallow_by_id[nodes["nested"]["id"]]["subtree_leaf_status_counts"] == {
        "open": 1,
        "in_progress": 0,
        "blocked": 0,
        "done": 0,
        "dropped": 0,
    }

    assert (
        main(
            [
                "overview",
                str(workspace),
                "--branch",
                nodes["branch_a"]["id"],
                "--limit",
                "2",
                "--json",
            ]
        )
        == 0
    )
    first = _json(capsys)
    assert [node["id"] for node in first["nodes"]] == [
        nodes["branch_a"]["id"],
        nodes["nested"]["id"],
    ]
    assert first["total_visible_nodes"] == 5
    assert first["next_cursor"] is not None
    assert first["truncated_reasons"] == ["max_nodes"]
    first_by_id = {node["id"]: node for node in first["nodes"]}
    assert first_by_id[nodes["branch_a"]["id"]]["subtree_leaf_status_counts"] == {
        "open": 2,
        "in_progress": 1,
        "blocked": 0,
        "done": 0,
        "dropped": 0,
    }
    assert first_by_id[nodes["nested"]["id"]]["subtree_leaf_status_counts"] == {
        "open": 1,
        "in_progress": 0,
        "blocked": 0,
        "done": 0,
        "dropped": 0,
    }
    assert (
        main(
            [
                "overview",
                str(workspace),
                "--branch",
                nodes["branch_a"]["id"],
                "--limit",
                "2",
                "--cursor",
                first["next_cursor"],
                "--json",
            ]
        )
        == 0
    )
    second = _json(capsys)
    assert [node["id"] for node in second["nodes"]] == [
        nodes["open_leaf"]["id"],
        nodes["claimed_leaf"]["id"],
    ]
    assert second["total_visible_nodes"] == 5
    assert second["next_cursor"] is not None
    assert second["truncated_reasons"] == ["max_nodes"]
    assert (
        main(
            [
                "overview",
                str(workspace),
                "--branch",
                nodes["branch_a"]["id"],
                "--limit",
                "2",
                "--cursor",
                second["next_cursor"],
                "--json",
            ]
        )
        == 0
    )
    third = _json(capsys)
    assert [node["id"] for node in third["nodes"]] == [grandchild["id"]]
    assert third["total_visible_nodes"] == 5
    assert third["next_cursor"] is None
    assert third["truncated"] is False

    assert (
        main(
            [
                "overview",
                str(workspace),
                "--branch",
                nodes["branch_a"]["id"],
                "--max-depth",
                "1",
            ]
        )
        == 0
    )
    captured = capsys.readouterr()
    assert captured.err == ""
    lines = captured.out.splitlines()
    assert lines[0] == f"task-tree overview {__version__}"
    assert lines[2] == "Tree: 4 shown, 4 visible (max depth 1, limit 100)"
    assert lines[3] == f"Filters: branch_id={nodes['branch_a']['id']}"
    assert (
        f"- [branch; children=3; leaves: open=2, in_progress=1] "
        f"Branch A ({nodes['branch_a']['id']})" in lines
    )
    assert f"  - [branch; children=1; leaves: open=1] Nested A ({nodes['nested']['id']})" in lines
    assert "Branch B" not in captured.out
    assert "Deep scoped leaf" not in captured.out
    assert "Truncated: max_depth" in captured.out


@pytest.mark.parametrize(
    ("target", "code", "field"),
    [
        ("leaf", "INVALID_NODE_KIND", "branch_id"),
        ("archived", "ARCHIVED", None),
        ("missing", "NOT_FOUND", None),
    ],
)
def test_overview_branch_scope_json_errors(workspace, db_path, capsys, target, code, field):
    nodes = _seed_overview_workspace(workspace, db_path)
    branch_id = {
        "leaf": nodes["open_leaf"]["id"],
        "archived": nodes["archived_branch"]["id"],
        "missing": "00000000-0000-0000-0000-000000000000",
    }[target]
    assert main(["overview", str(workspace), "--branch", branch_id, "--json"]) == 1
    payload = _json(capsys)
    assert payload["ok"] is False
    assert payload["error"]["code"] == code
    if field is not None:
        assert payload["error"]["details"]["field"] == field


def test_overview_branch_depth_zero_and_cursor_scope_errors(workspace, db_path, capsys):
    nodes = _seed_overview_workspace(workspace, db_path)
    branch_id = nodes["branch_a"]["id"]

    assert (
        main(["overview", str(workspace), "--branch", branch_id, "--max-depth", "0", "--json"]) == 0
    )
    header = _json(capsys)
    assert header["max_depth"] == 0
    assert header["branch_id"] == branch_id
    assert [node["id"] for node in header["nodes"]] == [branch_id]
    assert header["nodes"][0]["depth"] == 0
    assert header["nodes"][0]["child_count"] == 3
    assert header["total_visible_nodes"] == 1
    assert header["truncated_reasons"] == ["max_depth"]

    assert main(["overview", str(workspace), "--max-depth", "0", "--json"]) == 1
    error = _json(capsys)
    assert error["error"]["code"] == "INVALID_ARGUMENT"
    assert error["error"]["details"]["field"] == "max_depth"

    assert main(["overview", str(workspace), "--branch", branch_id, "--limit", "1", "--json"]) == 0
    focused = _json(capsys)
    assert focused["next_cursor"] is not None
    assert (
        main(
            [
                "overview",
                str(workspace),
                "--branch",
                nodes["branch_b"]["id"],
                "--cursor",
                focused["next_cursor"],
                "--json",
            ]
        )
        == 1
    )
    error = _json(capsys)
    assert error["error"]["code"] == "INVALID_ARGUMENT"
    assert error["error"]["details"] == {"field": "cursor"}

    for changed_options in (
        ["--max-depth", "1"],
        ["--sort", "recent"],
        ["--include-archived"],
        ["--dormant-after-days", "31"],
    ):
        assert (
            main(
                [
                    "overview",
                    str(workspace),
                    "--branch",
                    branch_id,
                    "--cursor",
                    focused["next_cursor"],
                    *changed_options,
                    "--json",
                ]
            )
            == 1
        )
        error = _json(capsys)
        assert error["error"]["code"] == "INVALID_ARGUMENT"
        assert error["error"]["details"] == {"field": "cursor"}
        assert "different query context" in error["error"]["message"]

    assert (
        main(
            [
                "overview",
                str(workspace),
                "--branch",
                branch_id.upper(),
                "--limit",
                "2",
                "--cursor",
                focused["next_cursor"],
                "--json",
            ]
        )
        == 0
    )
    continued = _json(capsys)
    assert len(continued["nodes"]) == 2
    assert continued["nodes"][0]["id"] != focused["nodes"][0]["id"]


def test_overview_recent_sort_cli_json_human_and_cursor(workspace, db_path, capsys):
    clock = _FixedClock(datetime(2026, 1, 1, 0, 0, tzinfo=timezone.utc))
    initialized = TaskTree.initialize(
        workspace, actor="owner", project_name="Recent CLI overview", clock=clock
    )
    root_id = initialized["project"]["root_node_id"]
    with TaskTree.open(db_path, actor="owner", clock=clock) as tree:
        clock.value += timedelta(minutes=1)
        quiet = tree.branch_add(root_id, title="Quiet earlier branch")
        clock.value += timedelta(minutes=1)
        recent = tree.branch_add(root_id, title="Recently active branch")
        clock.value += timedelta(minutes=1)
        recent_leaf = tree.leaf_add(recent["id"], title="New leaf under recent branch")

    assert main(["overview", str(workspace), "--json"]) == 0
    default_payload = _json(capsys)
    assert default_payload["sort"] == "created"
    assert [node["id"] for node in default_payload["nodes"]] == [
        root_id,
        quiet["id"],
        recent["id"],
        recent_leaf["id"],
    ]
    assert [node["depth"] for node in default_payload["nodes"]] == [0, 1, 1, 2]

    assert main(["overview", str(workspace), "--sort", "recent", "--json"]) == 0
    recent_payload = _json(capsys)
    assert recent_payload["sort"] == "recent"
    assert [node["id"] for node in recent_payload["nodes"]] == [
        root_id,
        recent["id"],
        quiet["id"],
        recent_leaf["id"],
    ]
    assert [node["depth"] for node in recent_payload["nodes"]] == [0, 1, 1, 2]
    assert recent_payload["total_visible_nodes"] == default_payload["total_visible_nodes"]
    assert recent_payload["leaf_status_counts"] == default_payload["leaf_status_counts"]
    assert recent_payload["truncated"] == default_payload["truncated"]
    assert recent_payload["truncated_reasons"] == default_payload["truncated_reasons"]

    assert main(["overview", str(workspace)]) == 0
    default_human = capsys.readouterr().out
    assert "Filters: sort=" not in default_human
    assert default_human.index("Quiet earlier branch") < default_human.index(
        "Recently active branch"
    )

    assert main(["overview", str(workspace), "--sort", "recent"]) == 0
    recent_human = capsys.readouterr().out
    assert "Filters: sort=recent" in recent_human
    assert recent_human.index("Recently active branch") < recent_human.index("Quiet earlier branch")

    assert main(["overview", str(workspace), "--sort", "recent", "--limit", "2", "--json"]) == 0
    first = _json(capsys)
    assert [node["id"] for node in first["nodes"]] == [root_id, recent["id"]]
    assert first["next_cursor"] is not None
    assert main(["overview", str(workspace), "--cursor", first["next_cursor"], "--json"]) == 1
    mismatch = _json(capsys)
    assert mismatch["error"]["code"] == "INVALID_ARGUMENT"
    assert mismatch["error"]["details"] == {"field": "cursor"}
    assert (
        main(
            [
                "overview",
                str(workspace),
                "--sort",
                "recent",
                "--limit",
                "2",
                "--cursor",
                first["next_cursor"],
                "--json",
            ]
        )
        == 0
    )
    second = _json(capsys)
    assert [node["id"] for node in second["nodes"]] == [quiet["id"], recent_leaf["id"]]
    assert second["next_cursor"] is None
    assert second["sort"] == "recent"

    with pytest.raises(SystemExit) as caught:
        main(["overview", str(workspace), "--sort", "newest"])
    assert caught.value.code == 2


def test_overview_leaf_status_filter_cli_json_human_and_cursor(workspace, db_path, capsys):
    clock = _FixedClock(datetime(2026, 1, 1, 0, 0, tzinfo=timezone.utc))
    initialized = TaskTree.initialize(
        workspace, actor="owner", project_name="Filtered CLI overview", clock=clock
    )
    root_id = initialized["project"]["root_node_id"]
    with TaskTree.open(db_path, actor="owner", clock=clock) as tree:
        active = tree.branch_add(root_id, title="Active delivery")
        open_leaf = tree.leaf_add(active["id"], title="Ready item")
        blocked = tree.leaf_add(active["id"], title="Waiting item")
        tree.leaf_block(blocked["id"], reason="review pending")
        finished = tree.branch_add(root_id, title="Historical delivery")
        done_leaf = tree.leaf_add(finished["id"], title="Finished item")
        claim = tree.leaf_claim(done_leaf["id"])
        tree.leaf_finish(
            done_leaf["id"],
            claim_id=claim["claim_id"],
            fence=claim["fence"],
            outcome="done",
        )

    assert main(["overview", str(workspace), "--json"]) == 0
    default_payload = _json(capsys)
    assert default_payload["leaf_statuses"] == []
    assert {node["id"] for node in default_payload["nodes"]} == {
        root_id,
        active["id"],
        open_leaf["id"],
        blocked["id"],
        finished["id"],
        done_leaf["id"],
    }

    assert (
        main(
            [
                "overview",
                str(workspace),
                "--leaf-status",
                "blocked",
                "--leaf-status",
                "open",
                "--leaf-status",
                "open",
                "--json",
            ]
        )
        == 0
    )
    filtered = _json(capsys)
    assert filtered["leaf_statuses"] == ["open", "blocked"]
    assert [node["id"] for node in filtered["nodes"]] == [
        root_id,
        active["id"],
        open_leaf["id"],
        blocked["id"],
    ]
    assert filtered["leaf_status_counts"] == {
        "open": 1,
        "in_progress": 0,
        "blocked": 1,
        "done": 0,
        "dropped": 0,
    }
    full_scope = {"open": 1, "in_progress": 0, "blocked": 1, "done": 1, "dropped": 0}
    assert filtered["scope_leaf_status_counts"] == full_scope
    assert filtered["total_visible_nodes"] == len(filtered["nodes"])

    assert (
        main(
            [
                "overview",
                str(workspace),
                "--leaf-status",
                "blocked",
                "--leaf-status",
                "open",
            ]
        )
        == 0
    )
    filtered_human = capsys.readouterr().out
    assert "Filters: leaf_statuses=open,blocked" in filtered_human
    assert (
        "Visible leaf status: open=1, in_progress=0, blocked=1, done=0, dropped=0" in filtered_human
    )
    assert (
        "Scope leaf status: open=1, in_progress=0, blocked=1, done=1, dropped=0" in filtered_human
    )
    assert "Active delivery" in filtered_human
    assert "Historical delivery" not in filtered_human
    assert "Finished item" not in filtered_human
    assert "leaves: open=1, blocked=1" in filtered_human

    assert main(["overview", str(workspace), "--leaf-status", "done", "--max-depth", "1"]) == 0
    shallow_done = capsys.readouterr().out
    assert "Filters: leaf_statuses=done" in shallow_done
    assert "Historical delivery" in shallow_done
    assert "Active delivery" not in shallow_done
    assert (
        "Visible leaf status: open=0, in_progress=0, blocked=0, done=0, dropped=0" in shallow_done
    )
    assert "Scope leaf status: open=1, in_progress=0, blocked=1, done=1, dropped=0" in shallow_done
    assert "Truncated: max_depth" in shallow_done

    assert (
        main(
            [
                "overview",
                str(workspace),
                "--leaf-status",
                "open",
                "--max-depth",
                "1",
                "--json",
            ]
        )
        == 0
    )
    shallow = _json(capsys)
    assert [node["id"] for node in shallow["nodes"]] == [root_id, active["id"]]
    assert shallow["leaf_status_counts"] == {
        "open": 0,
        "in_progress": 0,
        "blocked": 0,
        "done": 0,
        "dropped": 0,
    }
    assert shallow["scope_leaf_status_counts"] == full_scope
    assert shallow["truncated_reasons"] == ["max_depth"]

    assert (
        main(["overview", str(workspace), "--leaf-status", "blocked", "--limit", "1", "--json"])
        == 0
    )
    first = _json(capsys)
    assert first["next_cursor"] is not None
    assert (
        main(
            ["overview", str(workspace), "--limit", "1", "--cursor", first["next_cursor"], "--json"]
        )
        == 1
    )
    mismatch = _json(capsys)
    assert mismatch["error"]["code"] == "INVALID_ARGUMENT"
    assert mismatch["error"]["details"] == {"field": "cursor"}
    assert (
        main(
            [
                "overview",
                str(workspace),
                "--leaf-status",
                "blocked",
                "--limit",
                "1",
                "--cursor",
                first["next_cursor"],
                "--json",
            ]
        )
        == 0
    )
    second = _json(capsys)
    assert [node["id"] for node in second["nodes"]] == [active["id"]]
    assert second["next_cursor"] is not None

    assert main(["overview", str(workspace), "--leaf-status", "open,blocked", "--json"]) == 1
    invalid = _json(capsys)
    assert invalid["error"]["code"] == "INVALID_ARGUMENT"
    assert invalid["error"]["details"] == {"field": "leaf_statuses"}
    assert "--leaf-status open --leaf-status blocked" in invalid["error"]["hint"]


def test_overview_human_show_activity_reveals_existing_last_activity_at(workspace, db_path, capsys):
    _seed_overview_workspace(workspace, db_path)
    before_counts = _database_counts(db_path)
    arguments = ["overview", str(workspace), "--include-archived"]

    assert main([*arguments, "--json"]) == 0
    expected = _json(capsys)
    assert main([*arguments, "--show-activity", "--json"]) == 0
    assert _json(capsys) == expected

    assert main(arguments) == 0
    assert "last activity:" not in capsys.readouterr().out

    assert main([*arguments, "--show-activity"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert len([line for line in lines if line.lstrip().startswith("last activity:")]) == len(
        expected["nodes"]
    )
    for node in expected["nodes"]:
        marker = f"({node['id']})"
        node_line = next(index for index, line in enumerate(lines) if line.endswith(marker))
        indent = "  " * node["depth"]
        assert lines[node_line + 1] == (
            f"{indent}  last activity: "
            f"{node['last_activity_at'] if node['last_activity_at'] is not None else 'none'}"
        )

    inactive = copy.deepcopy(expected)
    inactive["nodes"] = inactive["nodes"][:1]
    inactive["nodes"][0]["last_activity_at"] = None
    _print_overview(inactive, show_activity=True)
    assert "  last activity: none\n" in capsys.readouterr().out

    assert _database_counts(db_path) == before_counts


def test_overview_show_activity_applies_to_next_page_without_changing_cursor(
    workspace, db_path, capsys
):
    _seed_overview_workspace(workspace, db_path)
    before_counts = _database_counts(db_path)
    arguments = ["overview", str(workspace), "--limit", "2"]

    assert main([*arguments, "--json"]) == 0
    first = _json(capsys)
    assert first["next_cursor"] is not None
    assert main([*arguments, "--cursor", first["next_cursor"], "--json"]) == 0
    expected = _json(capsys)
    assert expected["nodes"]

    assert main([*arguments, "--cursor", first["next_cursor"], "--show-activity", "--json"]) == 0
    assert _json(capsys) == expected
    assert main([*arguments, "--cursor", first["next_cursor"], "--show-activity"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert len([line for line in lines if line.lstrip().startswith("last activity:")]) == len(
        expected["nodes"]
    )
    for node in expected["nodes"]:
        marker = f"({node['id']})"
        node_line = next(index for index, line in enumerate(lines) if line.endswith(marker))
        indent = "  " * node["depth"]
        assert lines[node_line + 1] == (
            f"{indent}  last activity: "
            f"{node['last_activity_at'] if node['last_activity_at'] is not None else 'none'}"
        )

    assert _database_counts(db_path) == before_counts
