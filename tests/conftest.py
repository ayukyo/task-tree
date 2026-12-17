from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from task_tree import TaskTree


class FakeClock:
    """Controllable time source used for deterministic lease tests."""

    def __init__(self, current: datetime | None = None) -> None:
        self.current = current or datetime(2026, 1, 1, 0, 0, 0, tzinfo=timezone.utc)

    def now(self) -> datetime:
        return self.current

    def advance(self, *, seconds: float = 0, minutes: float = 0, hours: float = 0) -> None:
        self.current += timedelta(seconds=seconds, minutes=minutes, hours=hours)

    def set(self, value: datetime) -> None:
        self.current = value


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock()


@pytest.fixture
def workspace(tmp_path):
    return tmp_path / "workspace"


@pytest.fixture
def initialized(workspace, clock):
    return TaskTree.initialize(workspace, actor="owner", project_name="Test project", clock=clock)


@pytest.fixture
def db_path(workspace):
    return workspace / ".task-tree" / "tree.db"


@pytest.fixture
def tree(workspace, clock, initialized, db_path):
    service = TaskTree.open(db_path, actor="owner", clock=clock)
    yield service
    service.close()


@pytest.fixture
def root_id(initialized):
    return initialized["project"]["root_node_id"]
