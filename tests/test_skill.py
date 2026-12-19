from __future__ import annotations

import json
import re
from pathlib import Path

from task_tree import __version__
from task_tree.mcp_server import build_server

ROOT = Path(__file__).resolve().parents[1]
SKILL_DIR = ROOT / "skills" / "task-tree"
SKILL = SKILL_DIR / "SKILL.md"


def test_skill_frontmatter_and_size() -> None:
    text = SKILL.read_text(encoding="utf-8")
    lines = text.splitlines()
    assert lines[0] == "---"
    end = lines.index("---", 1)
    frontmatter = lines[1:end]
    keys = [line.split(":", 1)[0] for line in frontmatter]
    assert keys == ["name", "description"]
    assert next(line for line in frontmatter if line.startswith("name:")) == "name: task-tree"
    description = next(
        line.removeprefix("description:").strip()
        for line in frontmatter
        if line.startswith("description:")
    )
    assert 0 < len(description) <= 1024
    assert "task-tree" in description
    assert "任务树" in description
    # Keep the always-loaded instructions compact; details belong in references.
    assert len(lines) < 250
    assert len(text.encode("utf-8")) < 12_000


def test_skill_references_exist_and_are_one_level_deep() -> None:
    text = SKILL.read_text(encoding="utf-8")
    targets = re.findall(r"\]\(([^)]+)\)", text)
    markdown_targets = [target for target in targets if target.endswith(".md")]
    assert markdown_targets == ["references/tools.md", "references/recovery.md"]
    for target in markdown_targets:
        assert not Path(target).is_absolute()
        assert len(Path(target).parts) == 2
        assert (SKILL_DIR / target).is_file()
        assert (SKILL_DIR / target).stat().st_size > 500


def test_tool_reference_covers_every_exposed_tool(tmp_path: Path) -> None:
    server = build_server(workspace=tmp_path, actor="skill-contract-test")
    exposed = sorted(tool.name for tool in server._tool_manager.list_tools())
    reference = (SKILL_DIR / "references" / "tools.md").read_text(encoding="utf-8")
    documented = sorted(re.findall(r"^\| `([a-z_]+)` \|", reference, flags=re.MULTILINE))
    assert len(exposed) == 21
    assert documented == exposed


def test_skill_teaches_stop_writing_and_recovery_for_stale_credentials() -> None:
    text = SKILL.read_text(encoding="utf-8")
    recovery = (SKILL_DIR / "references" / "recovery.md").read_text(encoding="utf-8")
    for token in ("CLAIM_EXPIRED", "FENCE_STALE", "REVISION_CONFLICT", "NODE_REVISION_CONFLICT"):
        assert token in text
        assert token in recovery
    # Credential values must stay private; the workflow must warn before claiming.
    assert "claim_id" in text
    assert "不写进文档" in text


def test_skill_documents_terminal_leaves_queue() -> None:
    skill = SKILL.read_text(encoding="utf-8")
    tools = (SKILL_DIR / "references" / "tools.md").read_text(encoding="utf-8")
    assert "task-tree leaves" in skill
    assert "task-tree leaves" in tools
    for flag in (
        "--status",
        "--claimed-by",
        "--branch",
        "--include-archived",
        "--limit",
        "--cursor",
        "--json",
    ):
        assert flag in tools
    assert "不认领" in tools


def test_skill_documents_terminal_overview_view() -> None:
    skill = SKILL.read_text(encoding="utf-8")
    tools = (SKILL_DIR / "references" / "tools.md").read_text(encoding="utf-8")
    assert "task-tree overview" in skill
    assert "task-tree overview" in tools
    for flag in (
        "--max-depth",
        "--include-archived",
        "--dormant-after-days",
        "--limit",
        "--cursor",
        "--json",
    ):
        assert flag in tools
    assert "不认领" in tools
    assert "不初始化" in tools


def test_skill_documents_terminal_search() -> None:
    skill = SKILL.read_text(encoding="utf-8")
    tools = (SKILL_DIR / "references" / "tools.md").read_text(encoding="utf-8")
    assert "task-tree search" in skill
    assert "task-tree search" in tools
    for flag in (
        "--limit",
        "--cursor",
        "--type",
        "--branch",
        "--include-archived",
        "--json",
    ):
        assert flag in tools
    assert "types" in skill
    assert "branch_id" in skill
    assert "branch_id" in tools
    assert "subtree" in skill
    assert "先过滤再分页" in tools
    assert "先过滤" in tools
    assert "不认领" in tools
    assert "不初始化" in tools
    assert "不是 MCP 工具" in tools


def test_skill_documents_terminal_show() -> None:
    skill = SKILL.read_text(encoding="utf-8")
    tools = (SKILL_DIR / "references" / "tools.md").read_text(encoding="utf-8")
    assert "task-tree show" in skill
    assert "task-tree show" in tools
    for flag in (
        "--children-limit",
        "--docs-limit",
        "--outputs-limit",
        "--sediments-limit",
        "--include-archived",
        "--json",
    ):
        assert flag in tools
    assert "不是 MCP 工具" in tools
    assert "不认领" in tools
    assert "不初始化" in tools


def test_skill_documents_terminal_doc_reader() -> None:
    skill = SKILL.read_text(encoding="utf-8")
    tools = (SKILL_DIR / "references" / "tools.md").read_text(encoding="utf-8")
    assert "task-tree doc" in skill
    assert "task-tree doc" in tools
    for flag in (
        "--revision",
        "--include-archived",
        "--json",
    ):
        assert flag in tools
    assert "不是 MCP 工具" in tools
    assert "不认领" in tools
    assert "不初始化" in tools


def test_skill_documents_terminal_revision_listing() -> None:
    skill = SKILL.read_text(encoding="utf-8")
    tools = (SKILL_DIR / "references" / "tools.md").read_text(encoding="utf-8")
    assert "task-tree revisions" in skill
    assert "task-tree revisions" in tools
    for flag in (
        "--limit",
        "--before",
        "--include-archived",
        "--json",
    ):
        assert flag in tools
    assert "不是 MCP 工具" in tools
    assert "不返回正文" in tools
    assert "不认领" in tools
    assert "不初始化" in tools


def test_skill_documents_multi_status_leaf_filters() -> None:
    skill = SKILL.read_text(encoding="utf-8")
    tools = (SKILL_DIR / "references" / "tools.md").read_text(encoding="utf-8")
    assert "按状态（可多选）" in skill
    assert "`statuses`" in tools
    assert "可重复" in tools
    assert "固定顺序" in tools


def test_skill_documents_terminal_audit_history() -> None:
    skill = SKILL.read_text(encoding="utf-8")
    tools = (SKILL_DIR / "references" / "tools.md").read_text(encoding="utf-8")
    assert "`task-tree history`" in skill
    assert "task-tree history" in tools
    for flag in (
        "--limit",
        "--before",
        "--type",
        "--actor",
        "--json",
    ):
        assert flag in tools
    assert "不是 MCP 工具" in tools
    assert "不返回事件载荷" in tools
    assert "`claim_id`" in tools
    assert "不初始化" in tools
    assert "不认领" in tools


def test_success_response_examples_match_runtime_version() -> None:
    versions: set[str] = set()
    for reference in (SKILL_DIR / "references").glob("*.md"):
        text = reference.read_text(encoding="utf-8")
        for block in re.findall(r"```json\n(.*?)\n```", text, flags=re.DOTALL):
            payload = json.loads(block)
            if not isinstance(payload, dict):
                continue
            meta = payload.get("meta")
            if (
                payload.get("ok") is True
                and isinstance(meta, dict)
                and meta.get("server") == "task-tree"
                and isinstance(meta.get("version"), str)
            ):
                versions.add(meta["version"])
    assert versions
    assert versions == {__version__}
    versions: set[str] = set()
    for reference in (SKILL_DIR / "references").glob("*.md"):
        text = reference.read_text(encoding="utf-8")
        for block in re.findall(r"```json\n(.*?)\n```", text, flags=re.DOTALL):
            payload = json.loads(block)
            if not isinstance(payload, dict):
                continue
            meta = payload.get("meta")
            if (
                payload.get("ok") is True
                and isinstance(meta, dict)
                and meta.get("server") == "task-tree"
                and isinstance(meta.get("version"), str)
            ):
                versions.add(meta["version"])
    assert versions
    assert versions == {__version__}
