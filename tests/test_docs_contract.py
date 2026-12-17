from __future__ import annotations

import ast
import re
from pathlib import Path

from task_tree import __version__

ROOT = Path(__file__).resolve().parents[1]


def _read(relative_path: str) -> str:
    return (ROOT / relative_path).read_text(encoding="utf-8")


def _section(text: str, heading: str) -> str:
    start = text.index(f"## {heading}")
    end = text.find("\n## ", start + len(heading) + 3)
    return text[start:] if end == -1 else text[start:end]


def _status_row(text: str) -> str:
    return next(line for line in text.splitlines() if line.startswith("| 文档状态 |"))


def _registered_mcp_tool_names() -> list[str]:
    module = ast.parse(_read("src/task_tree/mcp_server.py"))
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


def test_current_status_docs_name_same_package_version() -> None:
    agents = _read("AGENTS.md")
    readme = _read("README.md")

    named_versions = {
        "AGENTS.md": re.search(r"当前稳定版为 `v(\d+\.\d+\.\d+)`", _section(agents, "当前阶段")),
        "README.md": re.search(r"\*\*v(\d+\.\d+\.\d+)：", _section(readme, "当前状态")),
        "docs/README.md": re.search(r"\*\*`v(\d+\.\d+\.\d+)`", _read("docs/README.md")[:1000]),
        "docs/development.md": re.search(
            r"当前实现进度：\*\*`v(\d+\.\d+\.\d+)`", _read("docs/development.md")[:1200]
        ),
    }
    for path, match in named_versions.items():
        assert match is not None, f"{path} 的当前状态没有标注版本"
        assert match.group(1) == __version__, (
            f"{path} 当前状态写的是 v{match.group(1)}，包版本是 v{__version__}"
        )

    for path in ("docs/requirements.md", "docs/architecture.md", "docs/development-plan.md"):
        versions = re.findall(r"`v(\d+\.\d+\.\d+)`", _status_row(_read(path)))
        assert versions and versions[-1] == __version__, (
            f"{path} 的文档状态行最新标注版本应与包版本 v{__version__} 一致，实际为 {versions}"
        )


def test_agents_and_entry_docs_report_registered_mcp_tool_count() -> None:
    tool_names = _registered_mcp_tool_names()
    assert len(tool_names) == len(set(tool_names)), "工具注册名不应重复"
    assert {"tree_overview", "leaf_list"} <= set(tool_names)

    agents = _section(_read("AGENTS.md"), "当前阶段")
    readme = _section(_read("README.md"), "当前状态")
    doc_index = _read("docs/README.md")[:1000]
    architecture = _status_row(_read("docs/architecture.md"))

    documented_counts = {
        "AGENTS.md": re.search(r"MCP 工具面为 (\d+) 个", agents),
        "README.md": re.search(r"工具面增至 (\d+) 个", readme),
        "docs/README.md": re.search(r"MCP 工具面为 (\d+) 个", doc_index),
        "docs/architecture.md": re.search(r"共 (\d+) 个工具", architecture),
    }
    for path, match in documented_counts.items():
        assert match is not None, f"{path} 的当前状态没有注明 MCP 工具数"
        assert int(match.group(1)) == len(tool_names), (
            f"{path} 记录 {match.group(1)} 个 MCP 工具，实际注册 {len(tool_names)} 个"
        )


def test_release_close_checks_and_refreshes_shared_trunk_summary() -> None:
    governing_docs = {
        "AGENTS.md": _read("AGENTS.md"),
        "CONTRIBUTING.md": _read("CONTRIBUTING.md"),
        "docs/development.md": _read("docs/development.md"),
        "docs/development-plan.md": _read("docs/development-plan.md"),
    }
    for path, text in governing_docs.items():
        assert "共享主干摘要" in text, f"{path} 未记录稳定发布后的共享主干摘要维护"

    agents = governing_docs["AGENTS.md"]
    assert "doc_revise" in agents and "base_revision" in agents
    assert "保留旧修订" in agents and "不回改已发布标签" in agents
