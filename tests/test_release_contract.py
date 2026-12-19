"""Static release-chain contracts for GitHub Actions workflows."""

from __future__ import annotations

import ast
import re
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = ROOT / ".github" / "workflows"


def _registered_mcp_tool_names() -> list[str]:
    module = ast.parse((ROOT / "src" / "task_tree" / "mcp_server.py").read_text(encoding="utf-8"))
    register = next(
        node
        for node in ast.walk(module)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        and node.name == "_register_tools"
    )
    names: list[str] = []
    for node in register.body:
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        for decorator in node.decorator_list:
            if not (
                isinstance(decorator, ast.Call)
                and isinstance(decorator.func, ast.Attribute)
                and decorator.func.attr == "tool"
            ):
                continue
            name = next(
                (
                    keyword.value.value
                    for keyword in decorator.keywords
                    if keyword.arg == "name"
                    and isinstance(keyword.value, ast.Constant)
                    and isinstance(keyword.value.value, str)
                ),
                None,
            )
            if name is not None:
                names.append(name)
    return names


def test_release_smoke_expected_tools_match_registered_tool_surface() -> None:
    smoke_path = ROOT / "scripts" / "smoke_installed.py"
    module = ast.parse(smoke_path.read_text(encoding="utf-8"))
    assigned = next(
        node.value
        for node in module.body
        if isinstance(node, ast.Assign)
        and any(
            isinstance(target, ast.Name) and target.id == "EXPECTED_TOOLS"
            for target in node.targets
        )
    )
    smoke_tools = ast.literal_eval(assigned)
    assert smoke_tools == _registered_mcp_tool_names()


def _load(name: str) -> dict[str, Any]:
    return yaml.safe_load((WORKFLOWS / name).read_text(encoding="utf-8"))


def _on(workflow: dict[str, Any]) -> dict[str, Any] | list[Any] | str:
    # PyYAML implements YAML 1.1 and reads an unquoted ``on`` key as boolean true.
    return workflow.get("on", workflow.get(True))  # type: ignore[arg-type]


def _action_uses(workflow: dict[str, Any]) -> list[tuple[str, str, dict[str, Any]]]:
    found: list[tuple[str, str, dict[str, Any]]] = []
    for job_name, job in workflow["jobs"].items():
        for step in job["steps"]:
            if "uses" in step:
                found.append((job_name, step["uses"], step))
    return found


def test_all_workflow_actions_are_pinned_to_full_commit_shas() -> None:
    workflows = sorted(WORKFLOWS.glob("*.yml"))
    assert {path.name for path in workflows} >= {"ci.yml", "release.yml"}
    for path in workflows:
        for job_name, uses, _step in _action_uses(_load(path.name)):
            assert re.fullmatch(r"[^@\s]+@[0-9a-f]{40}", uses), (path.name, job_name, uses)


def test_ci_keeps_the_six_host_python_cells() -> None:
    workflow = _load("ci.yml")
    job = workflow["jobs"]["test"]
    matrix = job["strategy"]["matrix"]
    assert matrix["os"] == ["ubuntu-latest", "windows-latest", "macos-latest"]
    assert matrix["python-version"] == ["3.10", "3.14"]
    run_text = "\n".join(str(step.get("run", "")) for step in job["steps"])
    assert "python -m pytest -q" in run_text
    assert 'python -m pip install -e ".[dev]"' in run_text
    assert workflow["permissions"] == {"contents": "read"}


def test_release_build_is_tag_driven_and_smokes_clean_installs() -> None:
    workflow = _load("release.yml")
    triggers = _on(workflow)
    assert isinstance(triggers, dict)
    assert triggers["push"]["tags"] == ["v*"]
    assert "workflow_dispatch" in triggers
    assert workflow["permissions"] == {"contents": "read"}

    build = workflow["jobs"]["build"]
    assert build["runs-on"] == "${{ matrix.os }}"
    assert "id-token" not in build.get("permissions", {})
    matrix = build["strategy"]["matrix"]["include"]
    assert [cell["os"] for cell in matrix] == [
        "ubuntu-latest",
        "windows-latest",
        "macos-latest",
    ]
    assert [cell["artifact_name"] for cell in matrix] == [
        "task-tree-linux",
        "task-tree-windows",
        "task-tree-macos",
    ]
    assert [cell["venv_python"] for cell in matrix] == [
        "bin/python",
        "Scripts/python.exe",
        "bin/python",
    ]
    assert [cell["venv_task_tree"] for cell in matrix] == [
        "bin/task-tree",
        "Scripts/task-tree.exe",
        "bin/task-tree",
    ]
    steps = build["steps"]
    run_text = "\n".join(str(step.get("run", "")) for step in steps)
    assert all(step["shell"] == "bash" for step in steps if "run" in step)
    assert "/tmp/task-tree" not in run_text
    assert "uv sync --frozen --extra dev --python 3.10" in run_text
    assert "uv run --no-sync pytest -q" in run_text
    assert "uv build --out-dir dist" in run_text
    assert "VENV=.release-venv" in run_text
    assert 'uv venv --python 3.10 "$VENV"' in run_text
    assert "$GITHUB_WORKSPACE" not in run_text
    assert "dist/*.whl" in run_text
    assert "scripts/smoke_installed.py" in run_text
    assert "--task-tree uvx" in run_text
    assert "--task-tree-arg=--from" in run_text
    assert '--task-tree-arg="dist/$WHEEL"' in run_text
    assert "uvx-cache" in run_text
    assert "rm -rf .release-venv" in run_text
    uploads = [step for _job, uses, step in _action_uses(workflow) if "upload-artifact@" in uses]
    assert len(uploads) == 1
    assert uploads[0]["with"]["name"] == "${{ matrix.artifact_name }}"
    assert uploads[0]["with"]["if-no-files-found"] == "error"
    assert uploads[0]["with"]["path"] == "dist/"


def test_pypi_publish_requires_tag_flag_environment_and_trusted_publishing() -> None:
    workflow = _load("release.yml")
    publish = workflow["jobs"]["publish"]
    assert publish["needs"] == "build"
    condition = publish["if"]
    assert "startsWith(github.ref, 'refs/tags/v')" in condition
    assert "vars.PYPI_PUBLISH_ENABLED == 'true'" in condition
    assert publish["environment"]["name"] == "pypi"
    assert publish["environment"]["url"] == "https://pypi.org/p/task-tree"
    assert publish["permissions"] == {"contents": "read", "id-token": "write"}

    actions = {uses.split("@", 1)[0]: step for _job, uses, step in _action_uses(workflow)}
    publish_step = actions["pypa/gh-action-pypi-publish"]
    assert publish_step["with"] == {
        "packages-dir": "dist/",
        "attestations": True,
        "print-hash": True,
    }
    assert "actions/download-artifact" in actions
    assert actions["actions/download-artifact"]["with"] == {
        "name": "task-tree-linux",
        "path": "dist/",
    }

    raw = (WORKFLOWS / "release.yml").read_text(encoding="utf-8").lower()
    for forbidden in ("password", "secrets.", "api-token", "api_token", "pypi_token"):
        assert forbidden not in raw
