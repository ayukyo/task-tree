from __future__ import annotations

import json
import sqlite3

from task_tree import __version__
from task_tree.cli import main


def test_init_json_success_and_repeat(workspace, capsys):
    code = main(
        [
            "init",
            str(workspace),
            "--actor",
            "cli-user",
            "--project-name",
            "CLI Demo",
            "--json",
        ]
    )
    assert code == 0
    out = capsys.readouterr().out
    payload = json.loads(out)
    assert payload["ok"] is True
    assert payload["already_initialized"] is False
    assert payload["project"]["name"] == "CLI Demo"
    assert payload["schema_version"] == 2

    code = main(["init", str(workspace), "--actor", "cli-user", "--json"])
    assert code == 0
    again = json.loads(capsys.readouterr().out)
    assert again["ok"] is True
    assert again["already_initialized"] is True
    assert again["project"] == payload["project"]
    with sqlite3.connect(workspace / ".task-tree" / "tree.db") as conn:
        assert (
            conn.execute("SELECT actor FROM events WHERE type = 'project.initialized'").fetchone()[
                0
            ]
            == "cli-user"
        )


def test_init_human_output(workspace, capsys):
    assert main(["init", str(workspace), "--actor", "human", "--project-name", "Human"]) == 0
    first = capsys.readouterr().out
    assert "Initialized task tree 'Human'" in first
    assert "Trunk:" in first
    assert main(["init", str(workspace), "--actor", "human"]) == 0
    second = capsys.readouterr().out
    assert "already initialized" in second
    assert "nothing changed" in second


def test_init_domain_error_json(workspace, capsys):
    code = main(["init", str(workspace), "--actor", "x", "--project-name", "", "--json"])
    assert code == 1
    payload = json.loads(capsys.readouterr().out)
    assert payload["ok"] is False
    assert payload["error"]["code"] == "INVALID_ARGUMENT"
    assert payload["error"]["details"] == {"field": "project_name"}


def test_init_domain_error_human(workspace, tmp_path, capsys):
    path = tmp_path / "file-target"
    path.write_text("x", encoding="utf-8")
    code = main(["init", str(path), "--actor", "x"])
    assert code == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "error [INVALID_ARGUMENT]" in captured.err


def test_version_commands(capsys):
    assert main(["version"]) == 0
    assert capsys.readouterr().out.strip() == __version__


def test_default_actor_from_environment(monkeypatch, workspace, capsys):
    monkeypatch.setenv("TASK_TREE_ACTOR", "env-agent")
    assert main(["init", str(workspace), "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["ok"] is True
    with sqlite3.connect(workspace / ".task-tree" / "tree.db") as conn:
        assert conn.execute("SELECT actor FROM events").fetchone()[0] == "env-agent"
