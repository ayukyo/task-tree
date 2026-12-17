from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

import pytest

from task_tree import ErrorCode, TaskTree, TaskTreeError

pytestmark = pytest.mark.concurrency

WORKER = Path(__file__).with_name("worker.py")


def spawn_worker(*args: str) -> subprocess.Popen:
    return subprocess.Popen(
        [sys.executable, str(WORKER), *args],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
    )


def wait_for_file(path: Path, timeout: float = 30.0) -> None:
    deadline = time.monotonic() + timeout
    while not path.exists():
        if time.monotonic() > deadline:
            raise AssertionError(f"worker did not create {path.name} in time")
        time.sleep(0.01)


def finish(proc: subprocess.Popen, timeout: float = 30.0) -> tuple[int, str, str]:
    try:
        stdout, stderr = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        proc.kill()
        stdout, stderr = proc.communicate(timeout=10)
        raise AssertionError(f"worker timed out\nstdout={stdout}\nstderr={stderr}") from None
    return proc.returncode, stdout, stderr


@pytest.mark.parametrize("round_no", range(3))
def test_real_process_race_produces_exactly_one_claim(tree, root_id, db_path, tmp_path, round_no):
    leaf = tree.leaf_add(root_id, title=f"Contended task {round_no}")
    ready_dir = tmp_path / f"race-{round_no}"
    actors = [f"agent-{index}" for index in range(6)]
    processes = [
        spawn_worker("race", str(db_path), leaf["id"], actor, "300", str(ready_dir))
        for actor in actors
    ]
    try:
        for actor in actors:
            wait_for_file(ready_dir / f"ready-{actor}.flag")
        (ready_dir / "go.flag").write_text("go", encoding="utf-8")
        results = []
        for proc in processes:
            returncode, stdout, stderr = finish(proc)
            assert returncode == 0, f"worker failed: {stderr}"
            lines = [line for line in stdout.splitlines() if line.strip()]
            assert len(lines) == 1, f"unexpected worker output: {stdout!r} stderr={stderr!r}"
            results.append(json.loads(lines[0]))
    finally:
        for proc in processes:
            if proc.poll() is None:
                proc.kill()
                proc.wait(timeout=10)

    winners = [result for result in results if result["ok"]]
    losers = [result for result in results if not result["ok"]]
    assert len(winners) == 1, results
    assert len(losers) == len(actors) - 1
    winner = winners[0]
    assert winner["actor"] == winner["claim"]["actor"]
    assert winner["claim"]["fence"] == 1
    assert winner["claim"]["effective_status"] == "in_progress"
    for loser in losers:
        assert loser["error"]["code"] == "CLAIM_HELD"
        assert loser["error"]["details"]["held_by"] == winner["actor"]
    assert {loser["actor"] for loser in losers} | {winner["actor"]} == set(actors)

    detail = tree.node_get(leaf["id"])
    assert detail["node"]["effective_status"] == "in_progress"
    assert detail["active_claim"]["actor"] == winner["actor"]
    with TaskTree.open(db_path, actor=winner["actor"]) as winner_tree:
        winner_tree.leaf_finish(
            leaf["id"], claim_id=winner["claim"]["claim_id"], fence=1, outcome="done"
        )
    with tree.db.read_tx() as conn:
        rows = conn.execute(
            "SELECT actor, fence, released_at, release_reason FROM claims WHERE leaf_id = ?",
            (leaf["id"],),
        ).fetchall()
        assert [(row["actor"], row["fence"], row["release_reason"]) for row in rows] == [
            (winner["actor"], 1, "completed")
        ]


def test_busy_timeout_reports_store_busy_and_killed_writer_rolls_back_uncommitted_work(
    tree, root_id, db_path, tmp_path, clock
):
    holder_leaf = tree.leaf_add(root_id, title="Lock holder")
    contender_leaf = tree.leaf_add(root_id, title="Contender")
    ready_file = tmp_path / "lock-ready.json"
    proc = spawn_worker(
        "hold_lock", str(db_path), holder_leaf["id"], "holder", "300", str(ready_file)
    )
    contender = None
    try:
        wait_for_file(ready_file)
        held = json.loads(ready_file.read_text(encoding="utf-8"))
        assert held["claim"]["fence"] == 1

        contender = TaskTree.open(db_path, actor="contender", clock=clock, busy_timeout_ms=200)
        started = time.perf_counter()
        with pytest.raises(TaskTreeError) as caught:
            contender.leaf_claim(contender_leaf["id"])
        elapsed = time.perf_counter() - started
        assert caught.value.code == ErrorCode.STORE_BUSY
        assert elapsed >= 0.1, f"busy_timeout was not honored: {elapsed:.3f}s"
        assert elapsed < 5.0, f"busy_timeout waited too long: {elapsed:.3f}s"
    finally:
        if proc.poll() is None:
            proc.terminate()
        try:
            proc.wait(timeout=15)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=10)
        if contender is not None:
            contender.close()

    # The child died while holding a real BEGIN IMMEDIATE write transaction.
    # SQLite must roll back its uncommitted work and release the lock.
    claim = tree.leaf_claim(contender_leaf["id"])
    assert claim["fence"] == 1
    assert claim["actor"] == "owner"
    with tree.db.read_tx() as conn:
        assert (
            conn.execute(
                "SELECT COUNT(*) FROM claims WHERE leaf_id = ?", (contender_leaf["id"],)
            ).fetchone()[0]
            == 1
        )
        holder_claim = conn.execute(
            "SELECT actor, fence, released_at FROM claims WHERE leaf_id = ?",
            (holder_leaf["id"],),
        ).fetchone()
        assert dict(holder_claim) == {
            "actor": "holder",
            "fence": 1,
            "released_at": None,
        }
        # Holder's committed claim remains visible and keeps the leaf in progress.
    assert tree.node_get(holder_leaf["id"])["node"]["effective_status"] == "in_progress"
    tree.leaf_finish(
        contender_leaf["id"],
        claim_id=claim["claim_id"],
        fence=claim["fence"],
        outcome="done",
    )
