"""Subprocess worker used by real multi-process coordination tests.

This file is intentionally a plain script (not a pytest module) so Windows
spawn semantics cannot change which code runs in the child process.
"""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from task_tree import TaskTree, TaskTreeError


def emit(payload: dict) -> None:
    print(json.dumps(payload, ensure_ascii=False), flush=True)


def wait_for(path: Path, timeout: float = 30.0) -> None:
    deadline = time.monotonic() + timeout
    while not path.exists():
        if time.monotonic() > deadline:
            raise TimeoutError(f"Timed out waiting for {path.name}")
        time.sleep(0.005)


def race(db_path: str, leaf_id: str, actor: str, ttl: int, ready_dir: str) -> None:
    ready = Path(ready_dir)
    ready.mkdir(parents=True, exist_ok=True)
    tree = TaskTree.open(db_path, actor=actor, busy_timeout_ms=20_000)
    try:
        (ready / f"ready-{actor}.flag").write_text("ready", encoding="utf-8")
        wait_for(ready / "go.flag")
        try:
            claim = tree.leaf_claim(leaf_id, lease_seconds=ttl)
            emit({"ok": True, "actor": actor, "claim": claim})
        except TaskTreeError as exc:
            emit({"ok": False, "actor": actor, "error": exc.to_dict()})
    finally:
        tree.close()


def hold_lock(db_path: str, leaf_id: str, actor: str, ttl: int, ready_file: str) -> None:
    tree = TaskTree.open(db_path, actor=actor, busy_timeout_ms=20_000)
    claim = tree.leaf_claim(leaf_id, lease_seconds=ttl)
    # Keep a real SQLite write transaction open until the parent kills us.
    tree.db.conn.execute("BEGIN IMMEDIATE")
    tree.db.conn.execute("UPDATE nodes SET updated_at = updated_at WHERE id = ?", (leaf_id,))
    # Publish the complete JSON atomically: on Windows the parent can observe a
    # newly created file before a direct write has filled it.
    ready_path = Path(ready_file)
    temporary_ready = ready_path.with_name(ready_path.name + ".tmp")
    temporary_ready.write_text(json.dumps({"claim": claim}), encoding="utf-8")
    os.replace(temporary_ready, ready_path)
    time.sleep(300)


def main() -> int:
    mode = sys.argv[1]
    if mode == "race":
        race(sys.argv[2], sys.argv[3], sys.argv[4], int(sys.argv[5]), sys.argv[6])
        return 0
    if mode == "hold_lock":
        hold_lock(sys.argv[2], sys.argv[3], sys.argv[4], int(sys.argv[5]), sys.argv[6])
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
