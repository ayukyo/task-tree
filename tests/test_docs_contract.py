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


def test_current_stage_does_not_repeat_existing_sentences() -> None:
    current = _section(_read("AGENTS.md"), "当前阶段")
    sentences = {
        sentence.strip() for sentence in re.split(r"[。\n]", current) if len(sentence.strip()) >= 20
    }
    repeated = sorted(sentence for sentence in sentences if current.count(sentence) > 1)
    assert not repeated, f"AGENTS.md 的当前阶段存在重复句：{repeated}"


def test_current_install_guide_and_focus_use_package_version() -> None:
    development = _read("docs/development.md")
    install = _section(development, "2. 获取代码与安装开发环境")
    tagged = set(re.findall(r"@v(\d+\.\d+\.\d+)", install))
    assert tagged == {__version__}, (
        f"docs/development.md 当前安装指南的 Git 标签应只有 v{__version__}，实际为 {sorted(tagged)}"
    )

    plan = _section(_read("docs/development-plan.md"), "8. 当前推进重点")
    focus = re.search(r"与当前 `v(\d+\.\d+\.\d+)`", plan)
    assert focus is not None, "docs/development-plan.md 的当前推进重点没有标注当前版本"
    assert focus.group(1) == __version__, (
        f"docs/development-plan.md 的当前推进重点写的是 v{focus.group(1)}，包版本是 v{__version__}"
    )


def test_event_history_docs_match_actual_payload_read_boundary_and_signature() -> None:
    for path in ("docs/architecture.md", "docs/development.md"):
        text = _read(path)
        assert "不读取或投影 `payload_json`" not in text, (
            f"{path} 错把“结果不返回载荷”写成了 SQL 不读取 `payload_json`"
        )
        assert "`payload_json`" in text and "`leaf_id`" in text, (
            f"{path} 应说明认领事件为规范化 `leaf_id` 会读取 `payload_json`"
        )
        assert "不返回" in text or "永不进入结果" in text, (
            f"{path} 应明确原始事件载荷不会进入返回结果"
        )

        signature = re.search(r"TaskTree\.event_list\((.*?)\)", text, flags=re.DOTALL)
        assert signature is not None, f"{path} 缺少当前 `TaskTree.event_list` 签名"
        for field in ("event_type", "actor", "event_types", "actors"):
            assert field in signature.group(1), (
                f"{path} 的 `TaskTree.event_list` 签名缺少当前参数 `{field}`"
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

    development = governing_docs["docs/development.md"]
    environment = _section(development, "1. 环境要求")
    testing = _section(development, "3. 运行测试与静态检查")
    verified = re.search(
        r"Windows \+ CPython 3\.15\.0 的 \*\*(\d+)\*\* 个非 MCP 用例.*?"
        r"WSL2 Linux \+ CPython 3\.10\.12 的完整 \*\*(\d+)\*\* 个用例",
        environment,
        flags=re.DOTALL,
    )
    current = re.search(
        r"当前测试共 \*\*(\d+) 个用例\*\*（`pytest` 收集口径；"
        r"WSL2 完整套件 (\d+) passed，Windows 排除 `tests/test_mcp\.py` 后 (\d+) passed）",
        testing,
    )
    assert verified is not None, "docs/development.md 缺少当前实际验证的 WSL/Windows 用例数"
    assert current is not None, "docs/development.md 缺少与当前验证一致的测试总数说明"
    assert int(current.group(1)) == int(verified.group(2)) == int(current.group(2)), (
        "docs/development.md 的 pytest 收集总数、WSL 通过与 WSL 实际验证数应一致"
    )
    assert int(verified.group(1)) == int(current.group(3)), (
        "docs/development.md 的 Windows 非 MCP 实际验证数应一致"
    )

    for path in ("AGENTS.md", "CONTRIBUTING.md", "docs/development.md"):
        text = governing_docs[path]
        assert "仓库外" in text and "`.venv`" in text, (
            f"{path} 应说明跨 Windows/WSL 共用工作树时在仓库外隔离 Linux 环境"
        )
    for path, text in (
        ("CONTRIBUTING.md", governing_docs["CONTRIBUTING.md"]),
        ("docs/development.md", testing),
    ):
        assert "不要" in text and "`uv sync`" in text and "`uv run`" in text, (
            f"{path} 应明确不要在 WSL 共享工作树运行会改写 `.venv` 的 uv 命令"
        )
