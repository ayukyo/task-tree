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
    # The v0.19.0 skill reached 11,990 bytes, so reserve room for normal workflow edits.
    assert len(lines) < 250
    assert len(text.encode("utf-8")) <= 10_000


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
    assert len(exposed) == 29
    assert documented == exposed


def test_skill_documents_bounded_document_line_find() -> None:
    skill = SKILL.read_text(encoding="utf-8")
    tools = (SKILL_DIR / "references" / "tools.md").read_text(encoding="utf-8")
    assert "doc_find" in skill
    assert "task-tree find" in skill
    assert "doc_find" in tools
    assert "task-tree find" in tools
    assert "context_lines" in skill
    assert "context_before" in tools
    assert "context_after" in tools
    for flag in (
        "--revision",
        "--start-line",
        "--limit",
        "--context",
        "--include-archived",
        "--json",
    ):
        assert flag in tools
    for phrase in (
        "不区分大小写",
        "next_start_line",
        "同一修订号",
        "不写",
        "0–5",
        "默认 0",
        "不改变匹配计数或分页",
    ):
        assert phrase in tools


def test_skill_documents_bounded_document_outline() -> None:
    skill = SKILL.read_text(encoding="utf-8")
    tools = (SKILL_DIR / "references" / "tools.md").read_text(encoding="utf-8")
    recovery = (SKILL_DIR / "references" / "recovery.md").read_text(encoding="utf-8")
    for text in (skill, tools, recovery):
        assert "doc_outline" in text
    assert "task-tree outline" in skill
    assert "task-tree outline" in tools
    for phrase in (
        "ATX",
        "Setext",
        "section_end_line",
        "闭区间",
        "start_line",
        "next_start_line",
        "同一修订号",
        "1–100",
        "默认 20",
        "只读",
        "min_level",
        "max_level",
        "标题级别",
        "parent_line_no",
        "父标题",
    ):
        assert phrase in tools
    assert "(lines 起始-结束)" not in tools
    assert "Setext" in skill or "ATX" in skill


def test_skill_teaches_stop_writing_and_recovery_for_stale_credentials() -> None:
    text = SKILL.read_text(encoding="utf-8")
    recovery = (SKILL_DIR / "references" / "recovery.md").read_text(encoding="utf-8")
    for token in ("CLAIM_EXPIRED", "FENCE_STALE", "REVISION_CONFLICT", "NODE_REVISION_CONFLICT"):
        assert token in text
        assert token in recovery
    # Credential values must stay private; the workflow must warn before claiming.
    assert "claim_id" in text
    assert "不写进文档" in text


def test_skill_loads_error_triage_on_demand_and_keeps_common_path_small() -> None:
    text = SKILL.read_text(encoding="utf-8")
    recovery = (SKILL_DIR / "references" / "recovery.md").read_text(encoding="utf-8")

    # Normal work should not load the full error matrix. When section 7 is needed,
    # its opening must point to the existing recovery reference before the exceptions.
    section = text[text.index("## 7. 冲突与异常时先停写") :]
    opening = section.split("\n- ", 1)[0]
    assert "`references/recovery.md`" in opening
    assert "先停写" in opening and "error.code" in opening

    # The detailed per-code matrix stays in the on-demand reference. The always-loaded
    # skill keeps only the common response envelope and the two stop-writing reminders.
    for code in (
        "CLAIM_HELD",
        "NOT_CLAIMABLE",
        "INVALID_STATE",
        "CLAIM_EXPIRED",
        "FENCE_STALE",
        "INVALID_CLAIM",
        "REVISION_CONFLICT",
        "NODE_REVISION_CONFLICT",
        "STORE_BUSY",
        "IDEMPOTENCY_CONFLICT",
        "ARCHIVED",
        "SCHEMA_TOO_NEW",
        "INVALID_ARGUMENT",
        "INTERNAL_ERROR",
    ):
        assert f"`{code}`" in recovery
    for deferred_detail in (
        "- `CLAIM_HELD`：别人正在做。不要抢；",
        "- `NOT_CLAIMABLE` / `INVALID_STATE`：重新 `node_get` 看状态；需要重新打开时只按规定操作，不要绕过。",
        "- `STORE_BUSY`：数据库短暂忙碌，可有限退避重试同一操作；仍失败就报告，不循环轰炸。",
        "- `SCHEMA_TOO_NEW`：工作区数据库比当前服务新。不要降级或编辑数据库；请用户使用匹配的新版 task-tree。",
    ):
        assert deferred_detail not in text


def test_skill_loads_snapshot_guide_on_demand_but_keeps_its_boundaries_visible() -> None:
    skill = SKILL.read_text(encoding="utf-8")
    tools = (SKILL_DIR / "references" / "tools.md").read_text(encoding="utf-8")

    # Export/import are explicit-request operations. Keep their command syntax and
    # recovery details in the reference, while the always-loaded skill states the limits.
    assert "不是 MCP 工具" in skill and "不是 MCP 工具" in tools
    assert "明确请求" in skill and "敏感文件" in skill
    for detail in (
        "task-tree export <workspace> -o tree.json",
        "--format markdown",
        "task-tree import <snapshot.json> <new-workspace> --actor <标签>",
        "JSON 才是唯一可导入格式，Markdown 不能恢复",
        "完整历史与活动认领凭证",
        "不是实时热备份",
    ):
        assert detail in tools
    for deferred_detail in (
        "task-tree export <workspace> -o tree.json",
        "task-tree import <snapshot.json> <new-workspace> --actor <标签>",
        "原租约时间戳与证书仍按原值保留",
    ):
        assert deferred_detail not in skill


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


def test_skill_documents_immutable_revision_lookup() -> None:
    skill = SKILL.read_text(encoding="utf-8")
    tools = (SKILL_DIR / "references" / "tools.md").read_text(encoding="utf-8")
    assert "task-tree revision" in skill
    assert "task-tree revision" in tools
    assert "source_doc_revision_id" in skill
    assert "revision_id" in tools
    assert "互斥" in tools
    assert "不是 MCP 工具" in tools
    assert "不认领" in tools
    assert "不初始化" in tools
    assert 'command="revision"' in tools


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


def test_skill_documents_leaf_updated_window() -> None:
    skill = SKILL.read_text(encoding="utf-8")
    tools = (SKILL_DIR / "references" / "tools.md").read_text(encoding="utf-8")
    assert "updated_since/before" in skill
    for flag in ("--updated-since", "--updated-before"):
        assert flag in tools
    for phrase in (
        "显式 UTC 偏移",
        "截断到毫秒",
        "updated_since <= updated_at < updated_before",
        "相等为空",
        "details.field=updated_before",
        "不检查认领到期",
    ):
        assert phrase in tools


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
        "--entity-type",
        "--entity-id",
        "--since",
        "--until",
        "--json",
    ):
        assert flag in tools
    assert "不是 MCP 工具" in tools
    assert "不返回事件载荷" in tools
    assert "`claim_id`" in tools
    assert "不初始化" in tools
    assert "不认领" in tools
    for phrase in ("显式 UTC 偏移", "含起始时刻", "不含结束时刻", "since > until", "截断到毫秒"):
        assert phrase in tools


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
