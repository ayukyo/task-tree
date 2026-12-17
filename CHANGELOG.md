# 变更记录

本项目遵循 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/) 的组织方式；版本号遵循语义化版本。当前项目以 Git 标签发布，尚未发布到 PyPI 等包索引；`0.1.0rc1` 是未单独发布的候选版本。

## [未发布] - 2026-12-17

### 新增

- **搜索与发现**：新增只读 MCP 工具 `search`，不区分大小写地检索节点标题/说明、当前文档修订、产出与沉淀摘要；返回有界片段、命中类型、所在节点与不透明分页游标，默认隐藏已归档子树。
- **长期使用与归档**：`tree_overview` 新增 `include_archived` 与 `dormant_after_days`；节点条目带 `archived`、`dormant` 与 `last_activity_at`。新增 `branch_archive` / `branch_restore`，归档前检查子树内是否有未过期认领；恢复只清除分支自身的归档标记。`node_get` 对固定文档来源的叶子返回 `source_update` 提示来源是否已更新，但不改写叶子。
- **幂等重试**：`output_add` 与 `sediment_add` 支持可选 `idempotency_key`；同 actor、同操作、同键且请求相同则重放首次结果，请求不同返回 `IDEMPOTENCY_CONFLICT`。幂等记录在数据库 schema v3 中只追加、不可修改或删除，随事务提交。
- **可携带快照与非覆盖式导入**：新增 `task-tree export [--format json|markdown] [-o FILE]` 与 `task-tree import SNAPSHOT [PATH] [--actor] [--json]`，以及 Python 门面 `TaskTree.export_snapshot()`、`export_markdown()`、`TaskTree.import_snapshot(...)`。JSON 快照是唯一可恢复格式，包含全部表、历史与小写十六进制 SHA-256 完整性摘要；导入先校验格式版本、摘要、字段/引用/生命周期不变量，再在临时数据库中恢复全部记录并原子发布到全新工作区，已有数据库即使不是合法 SQLite 也拒绝覆盖。Markdown 只包含树结构、当前文档修订、有效任务状态与摘要，明确不可导入。导出/导入不属于 MCP 工具面。
- **测试与文档**：新增 `tests/test_m3_features.py` 与 `tests/test_snapshot.py`（导出确定性、完整回滚恢复、篡改拒绝、非覆盖与 CLI 原子写出），并扩展 MCP、CLI、SKILL 契约测试；MCP 工具面为 20 个，当前测试套件 128 个用例。架构、需求追踪、开发说明与 SKILL 同步更新。

### 变更

- 数据库 schema 由 2 升为 3（自动向前迁移，新增 `idempotency_keys` 表与守卫）；开发版本号 `0.2.0.dev0`。
- `tree_overview` 默认仍返回有界骨架；归档只改变可见性，不改变叶子状态，休眠是由子树最近活动派生的展示提示。

### 已知限制

- 本版本仍在 M3 开发中：导出/导入已实装并有自动化覆盖，但真实自举试运行、新工具在真实宿主中的会话验收与 `v0.2.0` 正式发布尚未完成；叶子依赖、写范围提示与宿主分发封装仍属后续里程碑。
- 自动化验证覆盖内核与 MCP 协议层；v0.2 新工具尚未在 Cursor/Codex 等真实宿主中重新执行多会话验收，不把 v0.1.0 的宿主记录外推到新工具。
- 导出/导入仅通过 CLI / Python 使用，不是 MCP 工具。JSON 是含完整历史与活动认领凭证的时点快照，不是加密容器、数字签名或实时热备份；导入只面向全新工作区，不覆盖、不合并、不解决跨机并发同步。Markdown 是有损只读审阅视图，不能作为恢复来源。

## [0.1.0] - 2026-12-17

### 新增

- **MCP stdio Server**：新增 `task-tree mcp` 与 `task_tree.mcp_server`，基于官方 Python MCP SDK `mcp 2.3.0`，暴露 17 个 P0 工具：`tree_overview`、`node_get`、`doc_get`、`branch_add`、`leaf_add`、`leaf_edit`、`leaf_promote`、`leaf_block`、`leaf_reopen`、`doc_create`、`doc_revise`、`leaf_claim`、`leaf_renew`、`leaf_release`、`leaf_finish`、`output_add`、`sediment_add`。
- **稳定的工具信封**：成功为 `{"ok": true, "data": ..., "meta": ...}`；失败为 `{"ok": false, "error": {"code", "message", "hint?", "details?"}, "meta": ...}` 且 `isError` 为真。鉴权/参数错误、未知工具、领域错误与内部错误均映射为结构化 `error.code`，内部异常不向模型泄露堆栈或路径。
- **服务端身份与工作区解析**：`--workspace` > `TASK_TREE_WORKSPACE` > 当前目录；`--actor` > `TASK_TREE_ACTOR` > 进程内临时标签 `agent-*`。工具参数不接受 actor/workspace 覆盖；临时标签在 `meta` 与初始化说明中明确标记。
- **独立 SKILL 包**：新增 `skills/task-tree/SKILL.md`、`references/tools.md` 与 `references/recovery.md`，覆盖读树、建节点、认领与续租、交付记录、沉淀、完成/升格、冲突恢复与凭证保密。SKILL 不依赖任何宿主私有工具名，也不替代内核强制。
- **测试**：新增 `tests/test_mcp.py` 与 `tests/test_skill.py`，纳入真实 stdio 子进程协议、成功/错误信封、非法输入、敏感凭证保护、SKILL 参考链接与工具覆盖检查。测试套件共 87 个用例。
- **真实宿主验收**：在同一个隔离工作区用 Cursor CLI `2026.11.22-e9042b2` 与 Codex CLI `0.167.0-alpha.3.2` 完成 MCP + SKILL 多会话验收。两家均完成独立叶子交付与并发冲突验证；Codex 完整覆盖租约接手、旧凭证拒绝以及恢复原会话后停止盲写，Cursor 的原会话恢复尝试受周配额限制并明确标为未验证。Windows 宿主通过 `wsl.exe` 启动 WSL2 MCP Server 的配置已实测。
- **文档**：新增 `docs/compat.md`、`docs/evidence/v0.1.0-host-acceptance.md` 与本变更记录；更新 README、开发与测试说明、架构、开发计划与文档索引。

### 变更

- 包版本由 `0.1.0.dev0` 升至 `0.1.0rc1`，发布前定为 `0.1.0`。
- 运行依赖新增 `mcp>=2.3.0`、`pydantic>=2.10,<3`；领域内核仍只依赖标准库，核心模块不导入 MCP SDK。
- 主入口新增 `task-tree mcp`，原有 `init`、`version` 行为保持兼容。

### 已知限制

- 本地单机 SQLite 协作；无 HTTP 服务、账号认证或跨机同步。
- 已验证的宿主是 Cursor CLI 与 Codex CLI（精确版本见[兼容性记录](docs/compat.md)）；Claude Code 与 DeepSeek Harness 未实测，不宣称支持。Cursor 上的原会话恢复场景受周配额限制未完成，不能把协议自动化通过当成该宿主已验证。
- 真实宿主验收走的是 Windows 宿主 + WSL2 MCP Server；Windows 原生 Python 进程的 MCP 自动化测试在 CI 中通过，但本轮未作为交互宿主路径实测。
- 搜索、分支归档/恢复、导出/导入、幂等键、叶子依赖与分发封装尚未实装。
- 受限 Windows 沙箱若禁止 loopback，异步 MCP/stdio 测试无法运行；请在 WSL/Linux 或正常 Windows 环境验证。

## 未发布开发记录

- 2026-12-17：建立需求、架构、开发计划、治理文件与仓库基线。
- 2026-12-17：实现 M1 领域内核（SQLite 持久化与迁移、文档修订 CAS、认领/租约/fencing、产出、沉淀、升格、多进程并发测试），版本 `0.1.0.dev0`。
