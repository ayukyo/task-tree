# 兼容性与实测记录

本文件只记录实际执行过的验证；“未验证”不等于“不支持”。日期、宿主/客户端精确版本、操作系统、配置结构、场景与原始记录摘要见 [v0.1.0 真实宿主验收证据](evidence/v0.1.0-host-acceptance.md)、[v0.2.0 自举与真实宿主复测证据](evidence/v0.2.0-selfhost-and-host-retest.md)、[v0.3.0 分发与安装验证记录](evidence/v0.3.0-distribution-verification.md)、[v0.3.0 M3 真实宿主补测证据](evidence/v0.3.0-m3-host-retest.md)、[v0.4.0 全局宿主安装验证](evidence/v0.4.0-global-host-install.md)、[v0.4.1 发布验证记录](evidence/v0.4.1-release-verification.md)、[v0.4.1 全局宿主安装验证](evidence/v0.4.1-global-host-install.md)、[v0.5.0 发布验证记录](evidence/v0.5.0-release-verification.md)、[v0.6.0 发布验证记录](evidence/v0.6.0-release-verification.md)、[v0.7.0 发布验证记录](evidence/v0.7.0-release-verification.md)、[v0.7.1 发布验证记录](evidence/v0.7.1-release-verification.md)、[v0.8.0 发布验证记录](evidence/v0.8.0-release-verification.md)、[v0.9.0 发布验证记录](evidence/v0.9.0-release-verification.md)、[v0.9.1 发布验证记录](evidence/v0.9.1-release-verification.md)、[v0.10.0 发布验证记录](evidence/v0.10.0-release-verification.md)、[v0.11.0 发布验证记录](evidence/v0.11.0-release-verification.md)、[v0.12.0 发布验证记录](evidence/v0.12.0-release-verification.md)及 [v0.13.0 发布验证记录](evidence/v0.13.0-release-verification.md)。

## 1. 结论摘要

2026-12-17，在同一个隔离工作区中，用 **Cursor CLI** 与 **Codex CLI** 两个真实宿主完成了 MCP + SKILL 多会话协作验收。两者都从 Windows 启动 `wsl.exe`，由 WSL2 中的独立 Python 进程运行 `task-tree mcp`，共享同一个 SQLite 工作区。

- **Codex CLI `0.167.0-alpha.3.2`：** 已验证独立交付、跨宿主并发争抢、租约到期接手、旧凭证拒绝，以及**真正恢复原会话**后写入被 `FENCE_STALE` 拒绝并停止重试。
- **Cursor CLI `2026.11.22-e9042b2`：** 已验证独立交付、跨宿主并发争抢、60 秒短租约持有及到期被接手，以及旧 Cursor 凭证被拒绝。**原会话恢复尝试因 Cursor 周配额限制未成功执行，因此不把 Cursor 记为已覆盖该子场景。**
- **Claude Code、DeepSeek Harness（DSH）：`v0.1.0` 阶段未验证。** 两者的 M3 单会话实测见下文 `v0.3.0` 发布后补录，不追溯改写 `v0.1.0` 的结论。

随后发布 `v0.2.0` 时，新增的 MCP 工具/幂等与快照由**两个独立 Codex CLI 会话**（同一宿主上的两个独立进程/线程）从 SKILL 出发做真实自举复测：A 实测 `search`、归档/恢复、休眠可见性、`output_add` 幂等重放并沉淀；B 实测 CLI JSON/Markdown 导出、全新目录恢复且 `data` 完全一致、重复导入被拒且恢复库不变并沉淀。Cursor CLI 的 M3 复测尝试被周配额阻断，**在产生任何工具调用前退出，所以 Cursor 的 M3 新能力仍未验证**；这不是新增两家宿主的验收。

`v0.3.0` 发布后，2026-12-17 另行在 `task-tree 0.3.0` 上补录了 **Claude Code `2.1.351`** 与 **DSH `0.3.0-rc.1`** 各一次真实 M3 单会话验收：两者均从项目级 SKILL 出发，在独立工作区经 MCP 完成认领、产出、沉淀、检索与叶子完成；DSH 实测归档/恢复与可见性过滤，Claude Code 实测 JSON/Markdown 导出、全新目录恢复、`data` 等价、重复导入与 Markdown 导入拒绝。记录见 [v0.3.0 M3 真实宿主补测证据](evidence/v0.3.0-m3-host-retest.md)。这**不改变包代码或版本号**，也不是多会话并发/恢复验收。

这里的“支持”仅限于表中写明的宿主版本与验证范围，不代表所有操作系统、终端或分发方式均已验证。

验证结论按版本与场景分界：`v0.1.0` 的 17 个 P0 工具与多会话并发/恢复结论来自 Cursor + Codex；`v0.2.0` 的 20 工具面与快照以 Codex 双会话自举为主；`v0.3.0` 发布后，Claude Code 与 DSH 各补上 **M3 单会话**实测，但两者都未完成租约/并发/恢复等多会话支持性验收。**Cursor 的 M3 新能力仍未验证，CodeBuddy、WorkBuddy 等其他宿主也未实测**；不能把旧记录或单会话补测当作新工具已在所有宿主、所有场景通过。

2026-12-18 发布稳定 `v0.4.0` 后，维护者本机把 WSL2 CLI 与 Claude Code、Codex 的用户级全局技能/MCP 同步到 `0.4.0`；两套宿主各一次真实只读 `tree_overview` 均返回 `meta.version=0.4.0` 与同一项目的 5 个可见节点（实测版本 Claude Code `2.1.346`、Codex CLI `0.177.4`）。这是安装与只读读取验证，不增加宿主支持结论，也不代表全局技能自动触发、写路径或多会话验收；见 [v0.4.0 全局宿主安装验证](evidence/v0.4.0-global-host-install.md)。

## 2. Agent 宿主验证矩阵

| 宿主 | 状态 | 实测版本与接入路径 | 已验证场景与边界 |
| --- | --- | --- | --- |
| Cursor CLI | **v0.1.0 已验证（有边界）；v0.2.0 新能力未验证** | `2026.11.22-e9042b2`；Windows 10.0.19045 宿主 → `wsl.exe` → WSL2 Python 3.10.12 MCP；工作区 `.cursor/mcp.json`；SKILL 在 `.cursor/skills/task-tree/` | `v0.1.0`：独立会话完成叶子并落盘、记录产出和沉淀；与 Codex 并发抢同一叶子仅 Cursor 成功；持有短租约后被 Codex 接手，旧 `claim_id`/fence 被拒。**原会话恢复被周配额阻断，该子场景未在 Cursor 上验证。** `v0.2.0` 复测尝试再次被周配额阻断、未发生工具调用；搜索/归档/幂等/快照在 Cursor 上未验证。 |
| Codex CLI | **已验证（按版本分界）** | `0.167.0-alpha.3.2`；Windows 10.0.19045 宿主 → `wsl.exe` → WSL2 Python 3.10.12 MCP；通过 `-c mcp_servers.task-tree.*` 配置；SKILL 在工作区 `.agents/skills/task-tree/` | `v0.1.0`：独立完成叶子并落盘、记录产出和沉淀；并发争抢得到 `CLAIM_HELD` 后停止；接手过期叶子并完成；旧凭证被拒；恢复原会话后写入被 `FENCE_STALE` 拒绝并只读核对。`v0.2.0`：两个独立会话从 SKILL 出发，实测 `search`、归档/恢复、休眠可见性、`output_add` 幂等、CLI JSON/Markdown 导出、全新目录恢复与重复导入拒绝，并各自沉淀。 |
| Claude Code | **v0.3.0 M3 单会话实测通过（有边界）；多会话支持性验收未完成** | `2.1.351 (Claude Code)`；Windows 10.0.19045 宿主 → `wsl.exe` → WSL2 Python 3.10.12 MCP；`--mcp-config` 加载 stdio `task_tree`（`--strict-mcp-config`）；SKILL 在测试工作区 `.claude/skills/task-tree/`。配置形状见[补测证据 §1.2](evidence/v0.3.0-m3-host-retest.md#12-已验证的-claude-code-mcp-配置形状不含凭据)。 | M3：真实 SKILL 加载，认领/产出/完成/沉淀闭环，检索 5 项，`sediment_add` 幂等重放；CLI JSON/Markdown 导出、全新目录恢复且 `data` 完全相等、重复导入 `PROJECT_EXISTS` 且库不变、Markdown `SNAPSHOT_INVALID`。**未验证：多会话并发/租约接手/原会话恢复，归档恢复；模型别名 `unrecognized_model` 提示非阻断，不属于 TaskTree 缺陷。** |
| DeepSeek Harness（DSH） | **v0.3.0 M3 单会话实测通过（有边界）；多会话支持性验收未完成** | `0.3.0-rc.1`；Windows 10.0.19045 宿主 → `wsl.exe` → WSL2 Python 3.10.12 MCP；隔离 `--patch` 注入 `@deepseek-ai/dsh-mcp-client`，stdio `task_tree`，`failOnStartupError: true`；SKILL 在测试工作区 `.dsh/skills/task-tree/`。配置形状见[补测证据 §1.1](evidence/v0.3.0-m3-host-retest.md#11-已验证的-dsh-mcp-注入形状配置值不含凭据)。 | M3：真实 `skill` 加载与 15 次 MCP 调用全部完成；认领/产出/完成/沉淀闭环，检索 5 项，沉淀幂等重放；`branch_archive` 后默认检索只剩主干命中，`include_archived=true` 可见 5 项，`branch_restore` 后恢复。**未验证：多会话并发/租约接手/原会话恢复；快照 CLI。** |
| 其他 MCP 宿主 | 未验证 | 协议层自动化测试覆盖官方 MCP Python SDK 客户端；具体宿主需单独实测。 | 协议兼容不等于某一具体宿主已完成端到端验收。 |

### 已验证的启动结构

Cursor 的项目级 `.cursor/mcp.json`（模板；把路径换成本机实际路径）：

```json
{
  "mcpServers": {
    "task-tree": {
      "command": "wsl.exe",
      "args": [
        "--cd", "/mnt/d/work/task-tree",
        "-e", "/opt/task-tree-venv/bin/python",
        "-m", "task_tree", "mcp",
        "--workspace", "/mnt/d/work/my-project",
        "--actor", "cursor-a"
      ]
    }
  }
}
```

Codex 验收会话通过命令行 `-c` 传入相同的 `mcp_servers.task-tree.command` 与 `.args` 配置；写入用户配置时的等价键如下（本轮没有单独验证落盘后的用户配置文件加载，只验证了这些键的实际启动效果）：

```toml
[mcp_servers.task-tree]
command = "wsl.exe"
args = ["--cd", "/mnt/d/work/task-tree", "-e", "/opt/task-tree-venv/bin/python", "-m", "task_tree", "mcp", "--workspace", "/mnt/d/work/my-project", "--actor", "codex-local"]
```

两个宿主都使用同一工作区路径和各自独立的 stdio MCP 进程。每个会话应使用可区分的稳定 actor；验收中 Cursor 采用固定 actor，Codex 则每次调用单独指定 actor。完整 SKILL 目录需要连同 `references/` 一起复制；只放入口文件会丢失工具参考与恢复说明。

`v0.3.0` 发布后补测的两条接入路径同样先由已验证的 `wsl.exe` 启动 WSL2 里的 `python -m task_tree mcp`：Claude Code 通过 `--strict-mcp-config --mcp-config <文件>` 加载 `mcpServers.task_tree`（`type: "stdio"` 与相同命令/参数，独立 workspace/actor），完整脱敏配置见[补测证据 §1.2](evidence/v0.3.0-m3-host-retest.md#12-已验证的-claude-code-mcp-配置形状不含凭据)；DSH 通过隔离插件 overlay 插入 `@deepseek-ai/dsh-mcp-client`，设置 `serverName: task_tree`、`transport: stdio`、相同命令/参数、`failOnStartupError: true` 及 30 s/60 s 超时，配置见[补测证据 §1.1](evidence/v0.3.0-m3-host-retest.md#11-已验证的-dsh-mcp-注入形状配置值不含凭据)。两份配置都使用项目级 SKILL 目录，不是已发布的分发包或插件。

### 本轮覆盖的边界

- **平台：** 已验证的是“Windows 宿主 + WSL2 Linux MCP Server + `/mnt/d` 工作区”的真实接入。Windows 原生 Python 进程的 MCP/stdio 自动化测试在 GitHub Actions 中通过，但本轮没有把它作为 Cursor/Codex 宿主的实际启动路径验收。
- **宿主覆盖按版本分界：** `v0.1.0` / `v0.2.0` 阶段 Claude Code、DSH 与其它宿主的未验证记录保留在历史证据中；`v0.3.0` 发布后仅有 Claude Code 与 DSH 各一次 M3 单会话补测，仍不覆盖 CodeBuddy、WorkBuddy 等宿主。包安装、`tools/list` 成功或协议测试通过都不替代宿主验收。
- **配额限制：** Cursor 原会话恢复尝试被周配额阻断，没有产生工具调用。旧 Cursor 凭证拒绝由新开的 Codex 会话补证；真正恢复原会话后的拒绝写入在 Codex 上单独完成。两者不能混写成“Cursor 原会话恢复已验证”。
- **并发语义：** 跨宿主真实争抢由 Cursor 与 Codex 同时完成；高并发多轮竞争（8–16 个真实进程）和租约过期矩阵由自动化测试在 Linux 与 Windows 覆盖，不把两家宿主的单次竞态表述为压力测试。
- **v0.2.0 自举边界：** 两次自举会话都是 Codex CLI，不是两家不同宿主；没有在真实宿主中重新执行跨宿主并发争抢或租约接手。v0.2.0 的租约、fencing 与并发保证仍由自动化测试证明，v0.1.0 的真实宿主并发记录不冒充 M3 复测。
- **宿主配额：** Cursor 的 M3 复测在工具调用前因周配额退出，输出日志 0 工具调用；仅记录为未验证，不作为 task-tree 失败或成功证据。
- **v0.3.0 补测的单会话边界：** Claude Code 与 DSH 各只有一个 `v0.3.0` M3 会话、各自独立工作区；没有两宿主共享同一工作区，没有并发争抢、租约到期接管、旧凭证拒绝或原会话恢复。它们不满足下节“支持”的门槛；归档恢复只在 DSH 实测，快照只在 Claude Code 实测，不写成两宿主都逐项通过。
- **模型路由提示：** Claude Code 补测使用测试环境既有本地模型路由，出现一条非阻断 `unrecognized_model` 提示；会话最终成功、MCP 结果无错误。该提示属于测试环境模型别名，不属于 task-tree 的 MCP 或 SKILL 行为。

## 3. 自动化协议客户端与平台记录

2026-12-17，使用 MCP Python SDK 2.3.0 的 stdio 客户端驱动真实子进程，覆盖握手、`tools/list`、`tools/call` 成功与结构化错误、未知工具、非法参数、临时 actor、凭证不泄漏，以及通过工具完成分支/叶子/文档/认领/产出/沉淀/完成/升格的闭环。同一套件还包含内核并发、迁移与 SKILL 静态契约测试。

| 环境 | 结果 | 范围与说明 |
| --- | --- | --- |
| WSL2 Ubuntu + CPython 3.10.12 | 完整套件 **87 个用例通过** | 含真实 stdio 子进程与 SKILL 契约；发布前在 `0.1.0` 版本号上重跑。 |
| Windows + CPython 3.15.0（本机受限沙箱） | **79 项非 MCP 测试通过** | 沙箱阻止 loopback，`asyncio.run` 在事件循环初始化处阻塞，未在该沙箱运行异步 MCP 测试；不是产品失败。 |
| GitHub Actions：`ubuntu-latest` × Python 3.10 / 3.14 | 完整套件通过 | 候选提交 `40cc74a` 的 [CI run](https://github.com/ayukyo/task-tree/actions/runs/49988195084) 中两个 Linux job 成功；包含 MCP/stdio 测试。 |
| GitHub Actions：`windows-latest` × Python 3.10 / 3.14 | 完整套件通过 | 同一 [CI run](https://github.com/ayukyo/task-tree/actions/runs/49988195084) 中两个 Windows job 成功，包含 MCP/stdio 自动化测试。 |

发布提交的四组远端 CI 以 GitHub Actions 结果为准，也会在发布说明中记录。

### 0.2.0.dev0（M3 第一切片历史记录）

| 环境 | 结果 | 范围与说明 |
| --- | --- | --- |
| WSL2 Ubuntu + CPython 3.10.12 | 完整套件 **115 个用例通过** | 在开发切片版本号 `0.2.0.dev0` 上运行；包含真实 stdio MCP 协议层对 20 个工具（含 `search`、`branch_archive`、`branch_restore`、休眠参数及幂等键）的成功/失败路径、后端全部既有与新增测试。 |
| Windows + CPython 3.15.0（本机受限沙箱） | **106 项非 MCP 测试通过** | 同一版本号上排除 `tests/test_mcp.py` 后运行；本机沙箱阻止 loopback，未运行异步 MCP 用例，不是产品失败。 |
| GitHub Actions：`ubuntu-latest` / `windows-latest` × Python 3.10 / 3.14 | 四组 job **全部通过** | 提交 `a3c39f7` 的 [CI run](https://github.com/ayukyo/task-tree/actions/runs/50025100781) 对 `0.2.0.dev0` 的 M3 第一切片运行完整测试与 Ruff 检查，包含 Windows/Linux 的 MCP/stdio 自动化；旧 `40cc74a` 的结果不替代本结果。 |
| Windows + CPython 3.15.0 干净 wheel smoke | **通过** | 由 `uv build` 生成的 `task_tree-0.2.0.dev0-py3-none-any.whl` 安装到临时全新 venv；`task-tree --version` 返回 `0.2.0.dev0`，`init --json` 成功创建工作区。仅验证构建物可安装与最小 CLI，不是 MCP 宿主验收。 |

该切片当时没有新增真实宿主验收，也没有发布 `v0.2.0`；以下记录仅保留开发过程中的自动化结果。

### 0.2.0.dev0（M3 第二切片历史记录：快照导出/导入）

| 环境 | 结果 | 范围与说明 |
| --- | --- | --- |
| WSL2 Ubuntu + CPython 3.10.12 | 完整套件 **128 个用例通过** | 在 `0.2.0.dev0` 上运行；包含真实 stdio MCP 协议层对 20 个工具的成功/失败路径，以及快照专项：摘要、确定性、全部表与历史往返、活动凭证/归档/幂等语义、篡改与非法输入拒绝、非覆盖已有工作区、CLI 原子写出。 |
| Windows + CPython 3.15.0（本机受限沙箱） | **119 项非 MCP 测试通过** | 同一工作区排除 `tests/test_mcp.py` 后运行；沙箱阻止 loopback，未运行异步 MCP 用例，不是产品失败。快照测试包含在通过项中。 |
| GitHub Actions：`ubuntu-latest` / `windows-latest` × Python 3.10 / 3.14 | 四组 job **全部通过** | 提交 `26b3635` 的 [CI run](https://github.com/ayukyo/task-tree/actions/runs/50038368867) 对 M3 第二切片运行完整测试与 Ruff 检查。 |

该开发切片阶段只有自动化覆盖；后续真实自举复测与发布结果见下节，不能用当时的未重测状态代替最终结论。

### 0.2.0（正式发布：自举、真实宿主复测与平台记录）

| 环境 | 结果 | 范围与说明 |
| --- | --- | --- |
| Codex CLI `0.167.0-alpha.3.2`，独立会话 A（Windows 宿主 → WSL2 MCP） | **通过** | 从 SKILL 出发认领独立叶子；真实调用 `search`、`branch_archive`/`branch_restore`、休眠与来源更新检查、`leaf_claim`/`output_add`/`leaf_finish`；相同幂等键两次 `output_add` 仅产生 1 条产出；恢复会话后 `sediment_add` 成功。 |
| Codex CLI `0.167.0-alpha.3.2`，独立会话 B（Windows CLI + WSL2 MCP） | **通过** | 从 SKILL 出发认领另一叶子；Windows 入口 `task-tree.exe` 导出 JSON/Markdown、恢复到全新目录并再次导出，`data` 完全一致；Markdown 不含认领 ID；对已有目录再次导入返回 `PROJECT_EXISTS` 且恢复库不变；随后 `sediment_add`、`leaf_finish` 成功。 |
| Cursor CLI `2026.11.22-e9042b2`（M3 复测） | **未验证（宿主配额阻断）** | 新会话在工具调用前因 `Weekly usage limit reached` 退出；无 MCP 握手、无 SKILL 执行、无快照操作。 |
| WSL2 Ubuntu + CPython 3.10.12 | 完整套件 **128 个用例通过** | `0.2.0.dev0` 代码提交 `26b3635` 上运行，包含真实 stdio MCP 协议层与快照专项。 |
| Windows + CPython 3.15.0（本机受限沙箱） | **119 项非 MCP 测试通过** | 排除 `tests/test_mcp.py` 后运行；本机沙箱阻止 loopback，未运行异步 MCP 用例，不是产品失败。 |
| GitHub Actions：`ubuntu-latest` / `windows-latest` × Python 3.10 / 3.14 | 四组 job **全部通过** | 提交 `26b3635` 的 [CI run](https://github.com/ayukyo/task-tree/actions/runs/50038368867)，包含 Linux/Windows 的 MCP/stdio 自动化。发布版生产代码与该提交相同，另同步版本号、文档并修正一处测试夹具。 |
| GitHub Actions（发布提交）：`ubuntu-latest` / `windows-latest` × Python 3.10 / 3.14 | 四组 job **全部通过** | 提交 `8cb4448` 的 [CI run](https://github.com/ayukyo/task-tree/actions/runs/50046228763) 对版本 `0.2.0`、发布文档与测试夹具修正运行完整测试与 Ruff 检查。 |
| Windows + CPython 3.15.0 干净 wheel smoke | **通过** | 从 `0.2.0` 源码构建 `task_tree-0.2.0-py3-none-any.whl` 安装到临时全新 venv；`task-tree --version` 返回 `0.2.0`；`init`、JSON/Markdown 导出、导入新目录、再次导出 `data` 一致。仅验证构建物可安装与最小 CLI/快照链路，不是 MCP 宿主验收。 |

自举的会话、叶子、产出、沉淀 ID、数据库回查与原始日志哈希见 [v0.2.0 自举与真实宿主复测证据](evidence/v0.2.0-selfhost-and-host-retest.md)。`v0.2.0` 发布版尚未发布到 PyPI。

### 0.3.0（正式发布：M4 分发基线与安装验证）

`v0.3.0` 发布实现不新增或修改 MCP 工具、schema 或宿主交互语义，因此发布当时没有新增真实宿主验收；发布后另以文档补录了 Claude Code 与 DSH 的 M3 单会话实测（见 §1）。本版实现自身的自动化与 Linux/WSL、GitHub Actions 分发验证如下：

| 环境 | 结果 | 范围与说明 |
| --- | --- | --- |
| WSL2 Ubuntu + CPython 3.10.12 + uv 0.13.0 | 完整套件 **132 passed**；Ruff 通过；`actionlint` 通过 | `fc07846` 上运行，新增发布契约静态测试；`uv build --out-dir dist` 生成 `task_tree-0.3.0-py3-none-any.whl` 与 sdist。 |
| 全新 venv 安装 `task_tree-0.3.0-py3-none-any.whl` | **通过** | 隔离环境安装后 `task-tree --version` 返回 `0.3.0`；`scripts/smoke_installed.py --expected-version 0.3.0` 通过真实 MCP stdio 握手、20 工具校验、分支写入回读；另以独立缓存 `uvx --from <wheel>` 包装入口运行同一冒烟通过。是安装/协议冒烟，不是宿主验收。 |
| Windows CPython 3.15.0（本机受限沙箱） | **123 项非 MCP 测试通过**；Ruff 通过 | 排除 `tests/test_mcp.py` 后运行；loopback 受限不是产品失败，不宣称 Windows 本机执行了 MCP 测试。 |
| GitHub Actions：`ubuntu-latest` / `windows-latest` × Python 3.10 / 3.14 | 四组 job **全部通过** | 实现提交 `fc07846` 的 [CI run](https://github.com/ayukyo/task-tree/actions/runs/50076483322)，包含发布契约、MCP/stdio 与既有全部自动化。 |
| Git 标签安装（`uv tool install` / `uvx`） | **通过（`task-tree 0.3.0`）** | Windows 本机隔离缓存下，`uvx --from "git+https://github.com/ayukyo/task-tree.git@v0.3.0" task-tree --version` 与 `uv tool install --force --from "git+...@v0.3.0" task-tree` 后执行安装入口均返回 `task-tree 0.3.0`；[标签 Release run 50078223314](https://github.com/ayukyo/task-tree/actions/runs/50078223314) 的构建/分发物冒烟 job 成功，PyPI job skipped。 |
| Claude Code `2.1.351`（Windows CLI + WSL2 MCP，发布后补测） | **M3 单会话通过（有边界）** | 加载项目 SKILL；9 次 MCP 调用全部成功，完成认领/产出/沉淀/检索；CLI JSON/Markdown 导出、恢复后 `data` 完全相等，重复导入与 Markdown 导入拒绝。未验证并发、租约、恢复原会话。 |
| DSH `0.3.0-rc.1`（Windows CLI + WSL2 MCP，发布后补测） | **M3 单会话通过（有边界）** | 加载项目 SKILL；15 次 MCP 调用全部完成；检索、归档/恢复、可见性过滤、沉淀幂等与完成闭环通过。未验证并发、租约、恢复原会话或快照 CLI。 |
| PyPI 可信发布（OIDC） | **未执行 / 开关默认关闭** | 仓库变量 `PYPI_PUBLISH_ENABLED` 与 PyPI Trusted Publisher 未配置；没有凭证、密码或长期 token，不外推为已发布 PyPI。`uvx --from task-tree` 当前不可用。 |

两项真实补测的会话/叶子/产物 ID、数据库回查、摘录哈希与未覆盖边界见 [v0.3.0 M3 真实宿主补测证据](evidence/v0.3.0-m3-host-retest.md)。当前可用安装渠道为源码、annotated Git 标签的 `uv tool install`/`uvx --from git+...` 与本地构建 wheel；MCPB、MCP Registry、宿主插件与 PyPI 实际上传未交付。

### 0.4.0（正式发布：树总览活动认领人）

`v0.4.0` 只给 `tree_overview` 的节点条目新增只读 `active_claim`，不增加 MCP 工具数量或改变 schema/领域状态机。其自动化、远端发布与全局安装读取记录如下；细节见[v0.4.0 发布验证记录](evidence/v0.4.0-release-verification.md)与[v0.4.0 全局宿主安装验证](evidence/v0.4.0-global-host-install.md)。

| 环境 | 结果 | 范围与说明 |
| --- | --- | --- |
| WSL2 Ubuntu + CPython 3.10.12；Windows CPython 3.15.0（本机受限沙箱） | **133 passed** / **124 passed（非 MCP）**；Ruff、`uv lock --check` 通过 | `0.4.0` 版本回归；Windows 排除 `tests/test_mcp.py`，不宣称该环境执行了 MCP 测试。 |
| GitHub Actions 发布提交 `c0e5b3e` | 四组 job **全部通过** | Ubuntu/Windows × Python 3.10/3.14；[CI run 50096143806](https://github.com/ayukyo/task-tree/actions/runs/50096143806)。 |
| 标签 `v0.4.0` 发布流水线 | 构建/安装冒烟 **成功**；PyPI job **skipped** | [Release run 50096167455](https://github.com/ayukyo/task-tree/actions/runs/50096167455)；clean venv 与 `uvx --from <wheel>` 冒烟通过，PyPI 仍未上传。 |
| 维护者本机全局宿主（Windows CLI → WSL2 MCP） | **安装与只读读取通过（有边界）** | WSL2 `uv tool` 安装标签构建的 wheel，版本 `0.4.0`；Claude Code `2.1.346` 与 Codex CLI `0.177.4` 各一次只读 `tree_overview` 均返回同一项目和 `meta.version=0.4.0`。未验证自动触发、写路径、并发或恢复。 |

### 0.4.1（正式发布：MCP 工具安全注解校准）

`v0.4.1` 只校准 MCP 工具安全注解与说明，不增加或删除工具（仍为 20 个）、不改变 schema（v3）、领域行为、宿主交互或支持结论。自动化、远端流水线与标签构建结果见[v0.4.1 发布验证记录](evidence/v0.4.1-release-verification.md)；本机全局安装与只读调用见[v0.4.1 全局宿主安装验证](evidence/v0.4.1-global-host-install.md)。

| 环境 | 结果 | 范围与说明 |
| --- | --- | --- |
| WSL2 Ubuntu + CPython 3.10.12；Windows CPython 3.15.0（本机受限沙箱） | **133 passed** / **124 passed（非 MCP）**；Ruff、格式、`uv lock --check` 通过 | `0.4.1` 版本回归；扩展工具注解精确映射、`leaf_promote` 字段变化与重复归档/恢复契约。Windows 排除 `tests/test_mcp.py`，不宣称该环境执行了 MCP 测试。 |
| 全新 venv 安装 `task_tree-0.4.1-py3-none-any.whl` | **通过（安装与协议冒烟）** | `task-tree --version` 返回 `0.4.1`；`scripts/smoke_installed.py --expected-version 0.4.1` 通过真实 MCP stdio 握手、20 工具校验、分支写入回读；不是宿主验收。 |
| GitHub Actions 提交 `046974a`（含实现提交 `0df4f5d` 的代码）与发布提交 `1a48369` | 两组各四 job **全部通过** | [CI run 50100471547](https://github.com/ayukyo/task-tree/actions/runs/50100471547)、[CI run 50101778061](https://github.com/ayukyo/task-tree/actions/runs/50101778061)；Ubuntu/Windows × Python 3.10/3.14。`0df4f5d` 没有独立 run，不单独宣称其 CI。 |
| 标签 `v0.4.1` 发布流水线 | 构建/安装冒烟 **成功**；PyPI job **skipped** | [Release run 50101817454](https://github.com/ayukyo/task-tree/actions/runs/50101817454)；clean venv 与 `uvx --from <wheel>` 冒烟 job 成功，PyPI 仍未上传。 |
| 维护者本机全局宿主（Windows CLI → WSL2 MCP） | **安装与只读读取通过（有边界）** | 从 tag 干净导出构建后经 WSL2 `uv tool` 安装 `0.4.1`；完整 SKILL 同步到 Claude/Codex 用户级目录。Claude Code `2.1.330` 与 Codex CLI `0.178.0-alpha.5` 最终各一次只读 `tree_overview` 返回同一项目和 `meta.version=0.4.1`。Codex 首次调用因模型传入不支持的 `project_root` 失败，未计通过；新会话以 `{}` 重试成功。未验证自动触发、写路径、并发或恢复。 |

### 0.5.0（叶子工作队列）

`v0.5.0` 新增只读 MCP 工具 `leaf_list`，工具面为 21 个，schema 仍为 v3。它是读取侧的工作队列，不改变写路径、租约语义或宿主支持结论。自动化、发布与宿主同步结果记录在[v0.5.0 发布验证记录](evidence/v0.5.0-release-verification.md)。

| 环境 | 结果 | 范围与说明 |
| --- | --- | --- |
| WSL2 Ubuntu + CPython 3.10.12；Windows CPython 3.15.0（本机受限沙箱） | **137 passed** / **127 passed（非 MCP）**；Ruff、格式、`uv lock --check` 通过 | `0.5.0` 功能提交 `1b5cd79` 的本地回归；新增 `leaf_list` 内核筛选、读取时有效状态/认领派生、归档与凭据边界、稳定分页，并扩展 MCP 与技能契约。Windows 排除 `tests/test_mcp.py`，不宣称该环境执行了 MCP 测试。 |
| GitHub Actions 发布提交 `a16b333` | 四组 **全部通过** | [CI run 50109589786](https://github.com/ayukyo/task-tree/actions/runs/50109589786)；Ubuntu/Windows × Python 3.10/3.14。功能提交 `1b5cd79` 没有独立 run，不单独宣称其 CI。 |
| annotated tag `v0.5.0` 发布流水线 | 构建/安装冒烟 **成功**；PyPI job **skipped** | [Release run 50110105836](https://github.com/ayukyo/task-tree/actions/runs/50110105836)；clean venv 与 `uvx --from <wheel>` 冒烟成功，PyPI 仍未上传。 |
| 维护者本机全局宿主（Windows CLI → WSL2 MCP） | **安装与只读读取通过（有边界）** | 从 tag 干净导出构建 wheel，WSL2 `uv tool install --force` 安装 `0.5.0`；完整 SKILL 同步到 Claude/Codex 用户级目录。Claude Code `2.1.330` 与 Codex CLI `0.178.0-alpha.5` 均实际调用只读 `tree_overview {}` 与 `leaf_list {"status":"in_progress","limit":5}`，两次结果均 `ok=true`、`meta.version=0.5.0`，返回同一真实项目、9 个可见节点与 1 个进行中的叶子。未验证自动触发、写路径、并发、租约接手或恢复。 |

### 0.6.0（只读工作区诊断）

`v0.6.0` 新增 CLI-only 只读诊断 `task-tree doctor [path] [--json]`，不增加 MCP 工具（仍为 21 个）、不改变 schema（v3）、领域写入、租约语义或宿主支持结论。自动化、发布与本机宿主同步结果记录在[v0.6.0 发布验证记录](evidence/v0.6.0-release-verification.md)。

| 环境 | 结果 | 范围与说明 |
| --- | --- | --- |
| WSL2 Ubuntu + CPython 3.10.12；Windows CPython 3.15.0（本机受限沙箱） | **150 passed** / **140 passed（非 MCP）**；Ruff、格式、`uv lock --check` 通过 | `0.6.0` 本地回归；新增 `doctor` 的只读打开、健康/旧 schema/损坏/未初始化/不迁移不改数据/CLI 退出码覆盖。Windows 排除 `tests/test_mcp.py`，不宣称该环境执行了 MCP 测试。 |
| 全新 venv 安装本地候选 wheel | **通过（安装与协议冒烟）** | `task-tree --version` 返回 `0.6.0`；`scripts/smoke_installed.py --expected-version 0.6.0` 验证 21 工具与真实 MCP stdio；安装版 `doctor --json` 对真实项目报告 healthy，前后数据库 SHA-256 相同。 |
| 远端 CI、标签发布与本机全局宿主同步 | **通过（有边界）** | 发布提交 `f439c2a` 的四组 [CI run 50120600773](https://github.com/ayukyo/task-tree/actions/runs/50120600773) 全部成功；annotated tag `v0.6.0` 的 [Release run 50121063866](https://github.com/ayukyo/task-tree/actions/runs/50121063866) 测试/构建/安装冒烟成功、PyPI job skipped。从标签干净构建的 wheel 在 WSL2 安装为 `task-tree 0.6.0`（`INSTALLER=uv`，receipt 指向标签 wheel）；安装版 `doctor --json` 对真实项目返回 healthy、6 项检查通过，检查前后任务库 SHA-256 相同。完整 SKILL 逐字节同步到 Claude Code 与 Codex 用户级目录，两宿主各自真实加载技能并用既有用户级 MCP 完成一次只读 `tree_overview {}`，均返回 `meta.version=0.6.0`、同一真实项目与 7 个可见叶子。仅证明安装、发现、连接与只读读取，未验证自动触发、写路径、租约、并发或恢复。 |

### 0.7.0（终端工作队列）

`v0.7.0` 新增 CLI-only 终端工作队列 `task-tree leaves [path]`，不增加 MCP 工具（仍为 21 个）、不改变 schema（v3）、领域写入、租约语义或宿主支持结论。本地 158 passed/148 passed、Ruff、格式、锁文件、候选 wheel 安装与安装版 `leaves` 读取真实项目通过；发布提交 `79d417f` 的四组 [CI run 50127342131](https://github.com/ayukyo/task-tree/actions/runs/50127342131) 全部成功，annotated tag `v0.7.0` 的 [Release run 50127918865](https://github.com/ayukyo/task-tree/actions/runs/50127918865) 构建/安装冒烟成功、PyPI job skipped。维护者从标签安装 `0.7.0` 并把完整 SKILL 同步到 Claude Code `2.1.351` 与 Codex CLI `0.178.0-alpha.5` 用户级目录；两宿主都真实加载技能、读取参考并调用用户级 MCP 的 `tree_overview` 与 `leaf_list`，但技能没有说明 `leaves`，最终都报告 `cli_leaves_documented=no`，因此**本版宿主文档同步不完整**。该复测只读，不扩大宿主支持结论；缺口与修复见[v0.7.0 发布验证记录](evidence/v0.7.0-release-verification.md)和 `v0.7.1` 补丁记录。

### 0.7.1（宿主可见技能文档补齐）

`v0.7.1` 只补齐 `SKILL.md` / `references/tools.md` 对只读 CLI `leaves` 的说明并增加技能文档契约测试；不改变运行时、MCP 工具（仍为 21 个）或 schema v3。本地 WSL2 完整套件 **159 passed**、Windows 非 MCP **149 passed**、Ruff/格式与锁文件检查通过；提交 `ba18901` 的四组 [CI run 50131827911](https://github.com/ayukyo/task-tree/actions/runs/50131827911) 与 annotated tag `v0.7.1` 的 [Release run 50132361105](https://github.com/ayukyo/task-tree/actions/runs/50132361105) 均成功、PyPI job skipped。维护者从标签构建并全局安装 `0.7.1`，同步完整技能到 Claude Code `2.1.351` 与 Codex CLI `0.178.0-alpha.5` 用户级目录后，两个宿主都真实加载技能、读取参考并调用用户级 MCP，均报告 `cli_leaves_documented=yes`。该复测仍只读，不扩大宿主支持结论，详见[v0.7.1 发布验证记录](evidence/v0.7.1-release-verification.md)。

### 0.8.0（终端只读树总览）

`v0.8.0` 新增 CLI-only 终端只读树总览 `task-tree overview [path]`，复用 `tree_overview` 的可见节点、归档/休眠、活动认领摘要、稳定分页与截断原因；不新增 MCP 工具（仍为 21 个）、不改变 schema v3、既有字段、状态机或写路径。它只查询，不认领、不续租、不写任务或事件；缺库不初始化，已有库仍执行正常迁移检查。`0.8.0` 本地回归为 WSL2 完整套件 **170 passed**、Windows 非 MCP **160 passed**，Ruff、格式、`uv lock --check` 与候选 wheel 真实 MCP 冒烟通过；远端 CI、标签安装与 Claude Code/Codex 用户级同步结果以[v0.8.0 发布验证记录](evidence/v0.8.0-release-verification.md)为准。

### 0.9.0（终端只读知识检索）

`v0.9.0` 新增 CLI-only 终端只读知识检索 `task-tree search "<query>" [path]`，复用领域 `TaskTree.search` 的 Unicode 大小写不敏感匹配、四类命中、有限摘要、归档过滤与稳定游标分页；不新增 MCP 工具（仍为 21 个）、不改变 schema v3、既有字段、状态机或写路径。它只查询，不认领、不续租、不写任务或事件；缺库不初始化，已有库仍执行正常迁移检查。`0.9.0` 本地回归为 WSL2 完整套件 **182 passed**、Windows 非 MCP **172 passed**，Ruff、格式、`uv lock --check` 与候选 wheel 真实 MCP 冒烟通过；远端 CI、标签安装与 Claude Code/Codex 用户级同步结果以[v0.9.0 发布验证记录](evidence/v0.9.0-release-verification.md)为准。

### 0.9.1（技能参考成功示例版本契约）

`v0.9.1` 是发布后文档契约补丁：修正 `v0.9.0` 证据披露的技能参考成功响应示例版本漂移——`skills/task-tree/references/tools.md` 通用示例仍写 `meta.version: 0.8.0`，而运行时为 `0.9.0`。现在示例使用 `0.9.1`，包版本同步升至 `0.9.1`；`tests/test_skill.py` 扫描 `references/*.md` 中所有 `ok: true` 且 `meta.server="task-tree"` 的 JSON 示例并要求版本与运行时一致，测试先行复现失败后修复通过。它不新增 MCP 工具（仍为 21 个）、schema v3、CLI、领域字段、状态机或写路径，也不扩大宿主支持结论。`0.9.1` 本地回归为 WSL2 完整套件 **183 passed**、Windows 非 MCP **173 passed**，Ruff、格式与 `uv lock --check` 通过；标签构建、远端 CI/Release、全局安装及 Claude Code/Codex 用户级同步和示例读取验证见[v0.9.1 发布验证记录](evidence/v0.9.1-release-verification.md)。

### 0.10.0（终端只读节点上下文）

`v0.10.0` 新增 CLI-only 终端只读节点上下文 `task-tree show <node_id> [path]`，复用领域 `node_get` 查看单个可见分支或叶子的字段、有效状态、活动认领摘要、来源更新、子节点、文档元数据、产出与沉淀；四节各有独立上限/游标，支持 `--include-archived` 与 `--json`。它只查询，不认领、不续租、不写任务或事件，不返回文档正文或认领凭据，不替代 `doc_get`；缺库不初始化，已有库仍执行正常迁移检查。不新增 MCP 工具（仍为 21 个）、不改变 schema v3、服务层、MCP 注册表、既有字段、状态机或写路径，也不扩大宿主支持结论。`0.10.0` 本地回归为 WSL2 完整套件 **189 passed**、Windows 非 MCP **179 passed**，Ruff、格式、`uv lock --check` 与候选 wheel 真实 MCP 冒烟通过；远端 CI、标签安装及 Claude Code/Codex 用户级只读同步见[v0.10.0 发布验证记录](evidence/v0.10.0-release-verification.md)。

### 0.12.0（终端只读修订目录）

`v0.13.0` 为领域 `TaskTree.search`、MCP 同一 `search` 工具与 CLI `task-tree search` 增加可选类型分面，只接受 `node`、`document`、`output`、`sediment`；省略/`null` 为四类全选，重复值去重后按固定顺序规范化，空集合、未知值或错误类型返回 `INVALID_ARGUMENT`。过滤先于分页切片，`total_matches`、`truncated`、`next_cursor` 只针对所选类型；归档过滤、只读与默认人读格式保持兼容，`--json` 新增 `types`。不新增 MCP 工具（仍 21 个）、不改变 schema v3、服务层写路径、状态机或宿主支持范围。`0.13.0` 本地回归为 WSL2 完整套件 **210 passed**、Windows 非 MCP **200 passed**，Ruff、格式与 `uv lock --check` 通过；标签构建、发布产物与双宿主同步见 [v0.13.0 发布验证记录](evidence/v0.13.0-release-verification.md)。

`v0.12.0` 新增 CLI-only `task-tree revisions <document_id> [path]` 复用只读领域查询 `TaskTree.doc_revisions`，按修订号倒序返回元数据与下一页游标，不返回正文，归档/缺库/参数错误边界与 `doc` 一致；不新增 MCP 工具（仍 21 个）、不改变 schema v3、MCP 注册表、状态机或写路径，不扩大宿主支持结论。`0.12.0` 本地回归为 WSL2 完整套件 **198 passed**、Windows 非 MCP **188 passed**，Ruff、格式与 `uv lock --check` 通过；发布产物与双宿主同步见 [v0.12.0 发布验证记录](evidence/v0.12.0-release-verification.md)。

### 0.11.0（终端只读文档正文）

`v0.11.0` 新增 CLI-only 终端只读文档正文 `task-tree doc <document_id> [path]`，复用领域 `doc_get` 读取最新修订或用 `--revision N` 读取指定历史修订；人读与 `--json` 输出文档/节点/角色、修订号与是否最新、标题、创建者/时间、正文 SHA-256、可选备注与完整正文。归档分支中的文档默认拒绝，显式 `--include-archived` 才可读取；缺库不初始化，不认领、不创建或改写文档、不写任务或事件。不新增 MCP 工具（仍为 21 个）、不改变 schema v3、服务层、MCP 注册表、既有字段、状态机或写路径，也不扩大宿主支持结论。`0.11.0` 本地回归为 WSL2 完整套件 **193 passed**、Windows 非 MCP **183 passed**，Ruff、格式、`uv lock --check` 与候选 wheel 真实 MCP 冒烟通过；远端 CI、标签安装及 Claude Code/Codex 用户级只读同步见[v0.11.0 发布验证记录](evidence/v0.11.0-release-verification.md)。

## 4. 维护规则

- 宣称某宿主“支持”前，至少完成一次两个独立 Agent 会话针对同一工作区的真实闭环：分别认领不同叶子并记录产出；并发抢同一叶子仅一方成功；租约到期后另一方接手；旧凭证被拒且会话停止盲写、重新读树。恢复场景没跑通的宿主必须保留边界说明，不能用自动化测试结果代填。
- 记录宿主精确版本、配置结构（脱敏）、日期与证据位置；升级宿主后重新验证受影响的接入路径。
- 未执行的项目保持“未验证”，不用安装成功、`tools/list` 成功或单个会话调用成功替代多会话验收。
- 原始宿主日志可能含本机路径与模型输出，不直接提交；提交公开证据清单（会话/叶子/产出 ID、数据库回查、版本与 SHA-256）。


### v0.14.0 终端工作队列多状态筛选（2026-12-18）

`v0.14.0` 为终端 `leaves`/`leaf_list` 增加多状态筛选，不新增 MCP 工具（仍 21 个）、不改 schema v3、写路径或宿主支持边界。自动化覆盖多状态去重、固定顺序、AND 组合、跨页、非法参数与旧单状态兼容。本地 WSL2 Ubuntu 完整套件 **211 passed**、Windows CPython 排除 MCP 后 **201 passed**，Ruff、格式与 `uv lock --check` 通过； 发布、标签产物、远端 CI/Release 及本机 Claude Code/Codex 同步与真实只读验证见[v0.14.0 发布验证记录](evidence/v0.14.0-release-verification.md)。


### v0.15.0 终端只读审计时间线（2026-12-18）

`v0.15.0` 新增 CLI-only `task-tree history [path]`（复用只读领域 `event_list`），不新增 MCP 工具（仍 21 个）、不改 schema v3、写路径或宿主支持边界。自动化覆盖倒序/游标、类型与 actor 精确过滤、凭据字段与载荷脱敏、认领事件叶子引用、归档节点历史仍可见、缺库不初始化、错误信封与真实事件写入后回查；本地 WSL2 完整套件 **233 passed**、Windows CPython 排除 MCP 后 **223 passed**，Ruff、格式与 `uv lock --check` 通过。标签产物、远端 CI/Release 及本机 Claude Code/Codex 同步与真实只读验证见[v0.15.0 发布验证记录](evidence/v0.15.0-release-verification.md)；不据此扩大跨会话或写路径支持声明。

### v0.16.0 历史审计多值筛选（2026-12-18）

`v0.16.0` 修复 `v0.15.0` 已对外文档承诺但未实现的 `history --type/--actor` 重复筛选：同维多值 OR、类型/actor 两维 AND、先去重再过滤分页；旧单值参数及 `filters.type`/`filters.actor` 保持兼容，返回新增规范化 `filters.types`/`filters.actors`。不新增 MCP 工具（仍 21 个）、不改 schema v3、写路径或宿主支持边界。自动化覆盖见 [v0.16.0 发布验证记录](evidence/v0.16.0-release-verification.md)；标签产物、远端 CI/Release 及本机 Claude Code/Codex 同步与真实只读验证也记录在该证据中，不据此扩大跨会话或写路径支持声明。

### v0.16.1 文档真实性校准（2026-12-18）

`v0.16.1` 只校准当前文档、版本元数据与契约测试，无运行时行为变化。当前状态对齐到 `v0.16.0` 实现；事件历史说明明确 SQL 读取 `payload_json` 仅为提取认领事件的非秘密叶子 ID，响应白名单不返回该列、载荷或凭据。文档契约测试先真实失败；修复后的回归、标签构建安装、备份后同步本机 Claude Code/Codex 用户级完整技能及两个宿主只读回查结果，以[v0.16.1 文档校准记录](evidence/v0.16.1-doc-truth-verification.md)为准。不新增 MCP 工具（仍 21 个）、不改 schema v3、写路径或宿主支持边界，也不据此扩大跨会话或写路径声明。

### v0.16.2 标准包许可证元数据（2026-12-19）

`v0.16.2` 只升级打包元数据，不改运行时行为、MCP 工具（仍 21 个）、schema v3、写路径或宿主支持边界。`pyproject.toml` 采用 PEP 639：`license = "Apache-2.0"`、显式 `license-files = ["LICENSE"]`、Hatchling 下限 `>=1.26`，移除旧式许可证表和重复 classifier；新契约测试先红后绿，并检查 wheel 的 SPDX 元数据与 sdist 的许可证文件。自动化覆盖 WSL2 完整套件与 Windows 非 MCP 套件；标签构建、隔离安装、本机 Claude Code/Codex 用户级同步与真实只读回查以[v0.16.2 发布验证记录](evidence/v0.16.2-release-verification.md)为准。不据此扩大跨会话、宿主触发或写路径声明。

### v0.19.0 审计历史实体过滤（2026-12-19）

`v0.19.0` 为只读 `event_list` 与 CLI `history` 增加按脱敏实体类型/UUID 的精确过滤，不新增 MCP 工具（仍 21 个）、表、schema v3、写路径或宿主支持声明。领域、CLI、归档和参数校验先红后绿；标签、远端 CI/Release、本机宿主安装与真实只读验证见[v0.19.0 发布验证记录](evidence/v0.19.0-release-verification.md)。

### v0.19.1 技能按需加载（2026-12-19）

`v0.19.1` 只调整常驻技能与按需参考的分工：`SKILL.md` 从 11,990 降至 9,876 个 UTF-8 字节，错误恢复矩阵与快照导出/导入细节保留在参考，安全边界、核心读写协议与停写红线仍在主文。技能体积、错误按需入口与快照迁移契约先红后绿；不新增 MCP 工具（仍 21 个）、表、schema v3、写路径或宿主支持声明。本地回归、标签、远端 CI/Release、本机宿主安装与真实只读验证见[v0.19.1 发布验证记录](evidence/v0.19.1-release-verification.md)。

### v0.20.0 只读审计时间窗（2026-12-19）

`v0.20.0` 为 `event_list` 与 CLI `history` 增加带显式时区偏移的 `since`/`until` 左闭右开时间窗，不新增 MCP 工具（仍 21 个）、表、schema v3、写路径或宿主支持声明。WSL2 完整回归 284 passed、Windows 非 MCP 274 passed，Ruff、格式与锁检查通过；三平台 CI 与 Release 构建冒烟成功，PyPI 作业跳过。本机 Claude Code 真实只读回查技能、MCP 与 CLI 均为 0.20.0；Codex 仅完成离线提示发现，未在线运行。详见[v0.20.0 发布验证记录](evidence/v0.20.0-release-verification.md)。

### v0.21.0 增量审计续读（2026-12-19）

`v0.21.0` 为 `event_list` 与 CLI `history` 增加严格下界 `after_seq`/`--after`，可与既有序号、类型、actor、脱敏实体和时间条件组合，续页保持同一下界；不新增 MCP 工具（仍 21 个）、表、schema v3、写路径或宿主支持声明。WSL2 完整回归 291 passed、Windows 非 MCP 281 passed，Ruff、格式与锁检查通过；三平台 CI 与 Release 构建冒烟成功，PyPI 作业跳过。WSL 安装版冒烟与 doctor 通过；Claude Code 实际完成用户级技能加载、MCP 版本读取与已安装 CLI 的 `--after` 只读查询。Codex 仅保留配置并同步标签技能，未运行在线会话。详见[v0.21.0 发布验证记录](evidence/v0.21.0-release-verification.md)。

### v0.22.0 审计正序回放（2026-12-19）

`v0.22.0` 为 `event_list` 与 CLI `history` 增加可选方向 `order`/`--order`（字符串 `desc` 默认或 `asc`），并与既有序号边界、类型、actor、脱敏实体和时间条件组合；响应增加顶层 `order` 与仅正序且有更多匹配时的 `next_after`，不新增 MCP 工具（仍 21 个）、表、schema v3、写路径或宿主支持声明。WSL2 完整回归与 Windows 非 MCP 回归、Ruff、格式与锁检查结果以本轮验证记录为准。

### v0.23.0 审计过滤回执（2026-12-20）

`v0.23.0` 让 `event_list` 的 `filters` 始终回显整数或 `null` 的 `before_seq`，与既有 `after_seq` 对称；CLI `history` 的人读 `Filters` 在设置上界时也显示 `before_seq`。倒序续页可核对收紧后的上界，正序续读可核对保留的固定上界；过滤、方向、游标、脱敏、只读事务和错误语义不变，不新增 MCP 工具（仍 21 个）、表、schema v3、写路径或宿主支持声明。本地回归、发布与本机验证结果以[v0.23.0 发布验证记录](evidence/v0.23.0-release-verification.md)为准。

### v0.24.0 终端分页续读指引（2026-12-20）

`v0.24.0` 只在终端人读分页确有下一页时追加续读指引：`leaves`、`overview`、`search` 提示复用原筛选/查询与其他选项并以 `--cursor` 继续，`show` 四节分别给出各专用游标参数，`revisions` 的 `--before` 行提醒复用其他选项。旧人读行与 JSON 保持；领域/MCP 接口、参数校验、错误语义、脱敏、只读事务、写路径、schema v3、21 个 MCP 工具及宿主支持范围均未变。本地回归、发布与本机验证结果以[v0.24.0 发布验证记录](evidence/v0.24.0-release-verification.md)为准。

### v0.25.0 终端领域错误可操作提示（2026-12-20）

`v0.25.0` 为 `leaves --status` 与 `search --type` 的非法枚举值提供逐值重复选项的 `hint:`，人读与 `--json` 一致；保留原错误码、消息与 `details`，其他错误沿用领域 hint（若有）。`history` 的类型与 actor 是自由文本标签，不纳入枚举提示，逗号也不会被静默拆分。它不改领域/MCP 校验、退出码、输出与分页语义、21 个 MCP 工具、schema v3 或写路径。本地回归与实际发布、安装、宿主验证边界以[v0.25.0 发布验证记录](evidence/v0.25.0-release-verification.md)为准。

### v0.26.0 文档修订正序回放与定向续读（2026-12-20）

`v0.26.0` 在既有只读 `doc_revisions` 与 `task-tree revisions` 上增加 `order`/`--order`（仅字符串 `desc` 默认或 `asc`）及严格修订号下界 `after`/`--after`，与 `before` 形成合法空窗或双向切片。响应回显 `order` 并新增 `next_after`；倒序 `next_before` 保持，末页游标 `null` 不表示清除调用方检查点。归档可见性、正文读取边界、作者/时间/摘要输出、错误码结构、21 个 MCP 工具、schema v3、只读语义和写路径不变。本地回归与实际发布、安装、宿主验证边界以[v0.26.0 发布验证记录](evidence/v0.26.0-release-verification.md)为准。

### v0.30.0 续页游标范围绑定（2026-12-20）

`v0.30.0` 为 `leaf_list`、`search` 和 `node_get` 各分节的不透明续页游标绑定规范化查询范围，保留 `limit` 可调、等价参数规范化与同视图稳定续页；改筛选、查询、节点或分节须从头读取。领域、CLI 与真实 MCP 协议回归通过；不增工具、写入口、表或迁移，仍 23 工具、schema v3。完整命令、失败尝试、分发、安装、宿主兼容性与真实树回填边界见[v0.30.0 发布验证记录](evidence/v0.30.0-release-verification.md)。

### v0.33.0 节点祖先路径（2026-12-20）

`v0.33.0` 让 `TaskTree.node_get`、MCP `node_get` 与终端 `show` 同时返回顶层 `ancestors`，按根到直接父节点排序；每项仅含 `id`、`kind`、`title` 与自身 `archived_at`。根为空数组，目标自身不在路径中，摘要不展开文档或认领；归档门禁、四节分页与旧字段保持，仍 23 个 MCP 工具、schema v3，不增表、迁移或写入口。领域与 CLI 回归在实现后通过，随后补齐 MCP 与技能契约，没有把语法错误或预期错误包装成有效红测。完整验证、发布安装、真实宿主读取和真实树回填见[v0.33.0 发布验证记录](evidence/v0.33.0-release-verification.md)。

### v0.34.0 祖先摘要文档导航（2026-12-20）

`v0.34.0` 在每个祖先上增加 `summary_document`：当前 `role="summary"` 文档最新修订的元数据或 `null`，不计 `material`，不含正文；CLI JSON 同增且人读逐行展示仅元数据的 `Ancestor summary:`。归档祖先只报告自身标记与摘要元数据，读取摘要正文仍受归档门禁保护。领域和 CLI 先红后绿（旧实现缺少字段），随后实现并补齐 MCP 正例；仍 23 个 MCP 工具、schema v3，四节分页、游标和写路径不变。完整验证、安装与真实树回填见[v0.34.0 发布验证记录](evidence/v0.34.0-release-verification.md)。

### v0.35.0 文档修订只读文本差异（2026-12-20）

`v0.35.0` 让 `TaskTree.doc_diff`、第 24 个只读 MCP 工具 `doc_diff` 与 CLI `diff` 比较同一文档的两个指定修订，返回有界统一格式逐行文本差异、增删计数、上下文和截断信息。`context_lines` 默认 3（0–20）、`max_lines` 默认 80（1–500），方向可指定且不要求旧到新，同文异号可为空差异但不代表元数据相同。未知修订、非法参数、归档默认拒绝及显式包含沿用既有边界；仅文本比较，不评审、合并、回滚或写状态。领域与 CLI 先红后绿，MCP 与技能说明在实现后补齐；仍 schema v3、无新表、迁移或写入口。本地 Windows 非 MCP **331 passed**、WSL2 完整含 MCP/真实 stdio **347 passed**，Ruff 与格式检查通过。分发、安装、宿主和真实树回填边界见[v0.35.0 发布验证记录](evidence/v0.35.0-release-verification.md)。

### v0.36.0 完整产出与沉淀直读（2026-12-20）

`v0.36.0` 让 `TaskTree.output_get`/`sediment_get`、第 25/26 个只读 MCP 工具与 CLI `output`/`sediment` 按不可变 ID 完整读取摘要与引用，不加载父节点或来源正文、不泄漏认领凭据。产出取所属叶子归档门禁；沉淀仅看目标分支，来源归档或升格不隐藏结论；显式包含才读归档目标。非法/未知 ID 沿用结构化错误，只读无事件，仍 schema v3。领域和 CLI 首红后绿，MCP/技能在实现后补齐；最终本地验证、安装、宿主边界与真实树回填见[v0.36.0 发布验证记录](evidence/v0.36.0-release-verification.md)。

### v0.37.0 文档正文有界行窗口（2026-12-20）

`v0.37.0` 让领域 `TaskTree.doc_excerpt`、第 27 个只读 MCP 工具 `doc_excerpt` 与 CLI `excerpt` 按逻辑行返回有界正文窗口、总行数与 `next_start_line`；LF 归一且省去末尾换行，不替代 `doc_get` 的精确原文。领域与 CLI 先红后绿，MCP 与技能在实现后补齐；仍 27 个工具、schema v3，无新表、迁移或写入口。本地 Windows 非 MCP **339 passed**、WSL2 完整 **357 passed**，发布、安装、宿主边界与真实树回填见[v0.37.0 发布验证记录](evidence/v0.37.0-release-verification.md)。

### v0.45.0 只读文档大纲父标题行号（2026-12-20）

`v0.45.0` 在既有 `TaskTree.doc_outline`、MCP `doc_outline` 与 CLI `outline` 的每个 ATX/单行 Setext 标题项增加可空的只读整数 `parent_line_no`，是向后兼容的响应字段增量。该值指向全篇结构上最近的先前更低级标题源行（无更低级祖先为 `null`），由完整标题栈在计数分页前计算，不受起点、级别筛选和预算影响；父项被隐藏时子项仍指向真实源行。它与向后的 `section_end_line` 独立；CLI JSON 透传，人读显示 `(parent none; lines a-b)` 或 `(parent N; lines a-b)`。仍为 29 工具、schema v3，无新参数、表、迁移、事件或写入路径；保守 ATX/单行 Setext 识别边界和旧响应字段保持。领域、CLI、真实 MCP/stdio、技能与文档契约见[v0.45.0 发布验证记录](evidence/v0.45.0-release-verification.md)。

### v0.75.0 叶子队列最新创建优先排序（2027-01-02）

只读 `TaskTree.leaf_list`、CLI `leaves --sort` 与 MCP `leaf_list` 的 `sort` 新增 `created_desc`：先按既有条件 AND 筛选，再把匹配叶按其自身存储的 `created_at` 降序排列，最新创建的叶先；相等创建时间保持稳定创建正序而非反转并列，不按 `updated_at`、完成时间或子树活动代替。默认 `created` 仍按创建顺序从旧到新，其他排序、筛选、字段、匹配集计数、分页与投影不变。排序值绑定续页游标；它不改写任何时间、认领租约或写路径，仍只读、**29 个 MCP 工具**、schema v3，无新表、迁移、事件或写入。 已验证范围与分发记录详见 [v0.75.0 发布验证记录](evidence/v0.75.0-release-verification.md)。

### v0.74.0 叶子队列创建时间半开窗筛选（2027-01-02）

只读 `TaskTree.leaf_list`、CLI `leaves` 与 MCP `leaf_list` 新增可选 `created_since` / `created_before`（CLI `--created-since` / `--created-before`），按叶节点存储的 `created_at` 以半开窗 `created_since <= created_at < created_before` 筛选；任一侧可省略，相等为空，下界晚于上界拒绝。边界须为带显式 UTC 偏移或 `Z` 的 ISO 8601 并截断至毫秒、规范化为 UTC，`filters` 回显 UTC 或 `null`，规范化边界绑定游标；与其他筛选为 AND，先筛选后计数分页，可与既有排序、投影组合。它不改写创建、更新或完成时间，不汇总父分支活动，也不读取或改变认领租约。仍只读、**29 个 MCP 工具**、schema v3，无新表、迁移、事件或写入。 作者与独立复核的已验证范围、三平台分发安装及真实树回填记录详见 [v0.74.0 发布验证记录](evidence/v0.74.0-release-verification.md)。

### v0.73.1 CLI 祖先路径帮助文本一致性（2027-01-01）

仅同步 CLI `leaves --include-ancestor-path` 帮助，明确启用投影时每个返回叶的人读 `path:` 行为根到直接父分支当前标题的 UTF-8 JSON 字符串数组，并指向 `--json`；新增真实帮助输出回归。运行时输出、领域、JSON、MCP、参数、筛选、排序、计数、分页、游标及写入不变，仍只读、29 工具、schema v3。作者和独立复核结果、发布安装与真实树边界详见 [v0.73.1 发布验证记录](evidence/v0.73.1-release-verification.md)。

### v0.73.0 CLI 祖先分支路径人读边界（2026-12-31）

`v0.73.0` 只将启用 `include_ancestor_path` 时的 CLI 人读 `path:` 行从字面 ` / ` 拼接改为 UTF-8 JSON 字符串数组，保留原文并转义引号、反斜杠和控制字符。含分隔符的标题不再使标题段数歧义；这是人读展示变化，不改变领域、`--json`、MCP、参数、筛选、排序、计数、分页、游标或写入。依赖旧人读格式的脚本应改用 `--json` 或解码 `path:` 后数组。仍只读、29 个 MCP 工具、schema v3。作者与独立验证、发布、同步和真实树事实见 [v0.73.0 发布验证记录](evidence/v0.73.0-release-verification.md)。

### v0.72.0 叶子工作队列当前页投影祖先分支路径（2026-12-31）

`v0.72.0` 为只读 `TaskTree.leaf_list`、MCP `leaf_list` 与 CLI `leaves --include-ancestor-path` 增加默认 `false` 的可选布尔值 `include_ancestor_path`。启用后仅为当前页叶项增加从根主干到直接父分支的有序 `{"id", "title"}` 数组 `ancestor_path`，取自同一只读快照的当前标题、不含叶自身；它不内联文档或存储详情。是新响应投影而非筛选、排序或游标选项，不改变匹配、顺序、计数、预算、归档可见性或写入。CLI 人读在启用时于 `branch:` 后、`created:` 前显示 `path:`，JSON/MCP 透传；仍只读、29 个 MCP 工具、schema v3。作者验证、独立复核、宿主同步和真实发布结果见 [v0.72.0 发布验证记录](evidence/v0.72.0-release-verification.md)。

### v0.71.0 叶子工作队列返回节点存储创建时间（2026-12-30）

`v0.71.0` 为只读 `TaskTree.leaf_list`、MCP `leaf_list` 与 CLI `leaves` 的叶条目增加 `created_at`，直接从同一快照的节点表投影存储 UTC 创建时间，默认与 `include_details` 均返回。该值是节点创建时间，与可变的 `updated_at` 和终态派生的 `closed_at` 独立；编辑、认领、续租、完成、阻塞、重开均不改写。CLI 人读在 `branch:` 后增加 `created:`，JSON/MCP 保留原值。请求参数、其他字段、筛选、排序、计数、分页和写入保持向后兼容；仍只读、29 个 MCP 工具、schema v3。作者验证、宿主同步和真实发布结果见 [v0.71.0 发布验证记录](evidence/v0.71.0-release-verification.md)。

### v0.70.0 按直接父分支当前标题连续片段筛选叶子（2026-12-29）

`v0.70.0` 为只读 `TaskTree.leaf_list`、MCP 同名工具与 CLI `leaves --parent-title-contains TEXT` 增加可选 `parent_title_contains`。去除首尾空白后可打印的单行非空字符串至多 500 字符；省略或 `null` 不限制。它仅匹配本次只读快照中每个叶直接父分支的当前标题：片段与标题分别经 NFKC→casefold→NFKC 折叠后作连续子串判断，不读叶自身标题、祖父或更高祖先、`brief` 或子树活动，不裁剪/改写标题，不做拼音、分词、正则或 locale 排序。条件与既有筛选 AND，先过滤再排序、计数和分页；`branch_id` 的子树范围原义不变。响应 `filters.parent_title_contains` 回显去空白后的原输入，规范化折叠值绑定游标；切换当前页详情投影或改等价 `limit` 可续页，其余旧排序、字段、计数定义、预算和写路径不变。仍 29 个工具、schema v3、无新表/迁移/事件或写入。本版不新增宿主支持声明；本地、独立复核、分发、宿主机文件同步及真实树回填以 [v0.70.0 发布验证记录](evidence/v0.70.0-release-verification.md)为准。

### v0.69.0 按直接父分支当前标题分组排序叶子（2026-12-29）

`v0.69.0` 为只读 `leaf_list`、MCP 同名工具与 CLI `leaves` 的 `sort` / `--sort` 增加 `parent_title`。先应用全部既有 AND 筛选，再按叶的直接父分支当前标题经 NFKC→casefold→NFKC 折叠后的 Unicode 码点升序稳定分组；不按叶标题排序，不用祖父或更高祖先、`brief` 或子树活动，不裁剪标题，不使用 locale、拼音或数字自然排序。同父分支折叠值组内保留创建顺序，不同父分支折叠值并列也稳定保序；无单独尾组、不反转。`parent_title` 仍返回原文，不写回父分支。其他排序、筛选、字段、状态计数、分页预算、投影及写入不变；游标绑定排序，仍 29 个工具、schema v3、无新表/迁移/事件。本版没有新增宿主版本声明；本地与分发验证、宿主文件同步、真实树回填和证据边界见 [v0.69.0 发布验证记录](evidence/v0.69.0-release-verification.md)。

### v0.68.0 按当前有效认领筛选叶子（2026-12-28）

`v0.68.0` 为只读 `leaf_list`、MCP 同名工具与 CLI `leaves` 增加可选布尔参数 `claimed` / `--claimed`，默认关闭。`true` 仅保留快照当前时刻仍由未释放且未到期租约占用的叶；`false` 或省略只关闭筛选，不等价于无有效认领。与 `unclaimed=true` 并用返回 `INVALID_ARGUMENT` 且 `details.field=claimed`。它与其他筛选按 AND 组合，在排序计数分页前生效并绑定游标；只读已有认领，不认领、续租、释放或修改租约，不调时或写回时钟，不返回凭据。不新增表、迁移、事件或工具，仍 29 个工具、schema v3。本版没有新增宿主版本声明；本地与分发验证、宿主文件同步、真实树回填和证据边界见 [v0.68.0 发布验证记录](evidence/v0.68.0-release-verification.md)。

### v0.67.0 按当前有效认领最早到期优先排序（2026-12-28）

`v0.67.0` 为只读 `leaf_list`、MCP 同名工具与 CLI `leaves --sort` 的 `sort` 增加 `lease_expires_asc`。先应用全部既有筛选，再把当前有有效认领的叶按该认领的 `expires_at` 升序置前，最早到期先；从未认领、活动凭证已释放或租约已到期的叶没有当前有效认领，统一作为尾组保留创建顺序。到期并列与尾组均保留创建顺序，尾组不反转。当前有效性沿用只读快照的当前时钟判断；它只读已有租约，不认领、不续租、不延长或释放租约、不修改租约或事件、不调时或写回时钟，也不保证对端会在到期前完成。响应 `sort` 回显该值，排序选项继续绑定续页游标。不改既有字段、其他排序、计数、分页预算、投影或其他写路径，不新增表、迁移、事件、工具，仍为 29 个工具、schema v3。本版没有新增宿主版本声明；本地与分发验证、宿主文件同步、真实树回填和证据边界见 [v0.67.0 发布验证记录](evidence/v0.67.0-release-verification.md)。

### v0.66.0 按当前有效认领租约到期上界筛选（2026-12-27）

`v0.66.0` 为只读 `leaf_list`、MCP 同名工具与 CLI `leaves` 增加可选 `lease_expires_before`（CLI `--lease-expires-before`）。值为带显式 UTC 偏移或 `Z` 的 ISO 8601 时间，先截断到毫秒再规范化为 UTC；仅当前有效认领 `expires_at < boundary` 的叶命中，等于边界、从未认领、凭证已释放或租约已到期不命中；省略或 `null` 不限制。响应 `filters.lease_expires_before` 为规范化 UTC 毫秒字符串或 `null`，边界绑定续页游标。它只读已有租约，不认领、不续租、不释放、不修改租约；当前有效性沿用只读快照的当前时钟判断，不调时、不写时钟或租约。不改既有字段、排序或其他写路径，不新增表、迁移、事件、工具，仍为 29 个工具、schema v3。本版没有新增宿主版本声明；本地与分发验证、宿主文件同步、真实树回填和证据边界见 [v0.66.0 发布验证记录](evidence/v0.66.0-release-verification.md)。

### v0.65.0 叶子工作队列最早完成优先排序（2026-12-26）

`v0.65.0` 为只读 `leaf_list`、MCP 同名工具与 CLI `leaves` 的 `sort` 新增 `closed_asc`。全部既有筛选按 AND 应用后，当前有效状态为 `done`/`dropped` 且叶自身派生 `closed_at` 非空的记录按完成时间升序置前，其余记录按原创建顺序列后；同值与尾组保留稳定创建顺序，是独立的升序排序而非反转 `closed`。不改 `created`/`updated`/`updated_asc`/`title` 行为，不新增参数、字段、表、迁移、事件、工具或写入，仍为 29 个工具、schema v3。本版没有新增宿主版本声明；本地与分发验证、宿主文件同步、真实树回填和证据边界见 [v0.65.0 发布验证记录](evidence/v0.65.0-release-verification.md)。

### v0.64.0 叶子工作队列当前终态完成时间窗（2026-12-26）

`v0.64.0` 为只读 `leaf_list`、MCP 同名工具与 CLI `leaves` 增加可选 `closed_since` / `closed_before`（CLI `--closed-since` / `--closed-before`）。边界须为带显式 UTC 偏移或 `Z` 的 ISO 8601，截断到毫秒后规范化为 UTC；仅当前有效状态为 `done`/`dropped` 且自身派生 `closed_at` 非空的叶参与半开窗 `closed_since <= closed_at < closed_before`，任一侧可省略、相等为空、下界晚于上界拒绝。窗口与其他筛选 AND，在排序分页前生效，规范化边界绑定游标；不改写时间或认领、不检查租约到期，重开、升格和仅历史完成不命中。仍只读、29 个工具、schema v3，无新表、迁移、事件或写入。本版没有新增宿主版本声明；本地与分发验证、宿主文件同步、真实树回填和证据边界见 [v0.64.0 发布验证记录](evidence/v0.64.0-release-verification.md)。

### v0.63.0 叶子工作队列匹配集五态状态分面计数（2026-12-25）

`v0.63.0` 为只读 `leaf_list`、MCP 同名工具与 CLI `leaves` 的响应顶层增加始终返回的 `status_counts`。固定按 `open`、`in_progress`、`blocked`、`done`、`dropped` 五态统计同一次读取快照中全部 AND 筛选后、分页前的完整匹配集，零值保留，五值之和等于 `total_matches`，不受 `limit`、页码、排序或 `include_details` 影响。CLI 默认人读在列表前增加固定顺序的 `Matched leaf status:` 行，JSON/MCP 透传同一对象；它是匹配集分面，不是整树/子树汇总或可认领保证，不改变筛选、叶项、顺序、预算、游标或写入。仍只读、29 个工具、schema v3，无新表、迁移或写入。实现、回归、分发、宿主边界与真实树回填见 [v0.63.0 发布验证记录](evidence/v0.63.0-release-verification.md)。

### v0.62.0 叶子工作队列当前可认领筛选（2026-12-25）

`v0.62.0` 为只读 `leaf_list`、MCP 同名工具与 CLI `leaves` 增加可选 `claimable`/`--claimable`：为 `true` 时只保留未归档且当前有效状态为 `open` 的叶，不认领、不预占、不改租约，归档叶即使显式纳入也不出现；`false` 或省略只是不启用。它不等同于 `unclaimed`，与既有条件 AND 组合，响应 `filters.claimable` 始终回显并绑定游标。仍只读、29 个工具、schema v3，无新表、迁移或写入。实现、回归、分发、宿主边界与真实树回填见 [v0.62.0 发布验证记录](evidence/v0.62.0-release-verification.md)。

### v0.61.0 叶子工作队列按需返回存储详情（2026-12-24）

`v0.61.0` 为只读 `leaf_list`、MCP 同名工具与 CLI `leaves` 增加可选 `include_details`/`--include-details`：默认叶项仍无 `brief` 与 `done_criteria`，启用后仅为当前页各叶项加入原样存储的 brief 与完成标准（空 brief 保留空字符串，缺省标准为 `null`），不裁剪、截断或加载文档/沉淀。投影不筛选、搜索、排序、计数、改预算或绑定游标，切换布尔值可在同一续读中生效；CLI 人读仅打印非空文本块。仍只读、29 个工具、schema v3，无新表、迁移或写入。领域、CLI、真实 MCP/stdio、全量回归、分发、安装、宿主边界与真实树回填见 [v0.61.0 发布验证记录](evidence/v0.61.0-release-verification.md)。

### v0.60.0 终端节点上下文可选显示节点自身更新时间（2026-12-24）

`v0.60.0` 为只读 CLI `task-tree show` 增加 opt-in `--show-updated`：默认人读不变，启用时在同一次 `node_get` 结果对应的 `Revision:` 行后打印 `Updated at: <updated_at>`。值直接来自该节点的既有 `updated_at`，不是子树活动汇总或派生 `closed_at`；不续租、不检查认领有效性、不重算或写回时间。`--json`、MCP、领域字段、各节分页与游标、归档与只读语义保持；仍 29 个工具、schema v3，无新表、迁移或写入。实现、回归、分发、宿主边界与真实树回填见 [v0.60.0 发布验证记录](evidence/v0.60.0-release-verification.md)。

### v0.59.0 终端树总览可选显示最近活动时间（2026-12-23）

`v0.59.0` 为只读 CLI `task-tree overview` 增加 opt-in `--show-activity`：默认人读输出不变，启用时每个返回节点标题下新增 `  last activity: <last_activity_at>`（无活动时间时 `none`）。值直接取自同一份 `tree_overview` 结果已有的最近活动字段，汇总节点所在完整子树（含未显示及已归档后代）的直接或间接活动，包含领域既有活动折叠口径；不是仅节点自身 `updated_at`，也不能据此判断有效认领、可接手性、阻塞或完成。`--json`、MCP、领域字段、筛选、`sort=recent`、分页、游标、计数、归档与只读语义保持；仍 29 个工具、schema v3，无新表、迁移或写入。实现、回归、分发、宿主边界与真实树回填见 [v0.59.0 发布验证记录](evidence/v0.59.0-release-verification.md)。

### v0.58.0 终端工作队列显示叶更新时间（2026-12-23）

`v0.58.0` 在只读 CLI `task-tree leaves` 的默认人读输出中，为每个返回叶在标题下新增 `  updated: <updated_at>`，位于直接父分支 `branch:` 行之后、可空 `closed:` 行之前。值直接取同一次领域结果已有的叶自身 UTC 时间；活动认领叶、未认领叶和终态叶都显示，不重算、不改写，也不据此判断租约到期、父分支活动或是否可接手。`--json`、MCP `leaf_list` 与领域字段、全部筛选/排序/分页/游标/计数/归档口径不变；仍只读、29 工具、schema v3，无新表、迁移或写入。实现、回归、分发、宿主边界与真实树回填见 [v0.58.0 发布验证记录](evidence/v0.58.0-release-verification.md)。

### v0.57.0 叶子工作队列更新时间窗筛选（2026-12-22）

`v0.57.0` 在既有只读 `TaskTree.leaf_list`、MCP `leaf_list` 与 CLI `leaves` 增加可选 `updated_since`（含）与 `updated_before`（不含）/ `--updated-since` / `--updated-before`。边界必须是带显式 UTC 偏移的 ISO 8601 时间，先截断到毫秒再规范化为 UTC；只比较每个叶自身的 `updated_at`，在既有全部 AND 过滤之后、排序计数分页之前应用。任一或两个边界省略表示该侧不限，相等边界得到空区间，下界晚于上界以 `INVALID_ARGUMENT`、`details.field="updated_before"` 拒绝。`filters` 新增始终回显的规范化 UTC 边界或 `null`，游标绑定规范化边界；同一时刻不同偏移写法等价，换边界须从头。它不检查认领到期、不汇总父分支活动、不改写时间，既有排序、返回字段、归档与只读语义不变。仍 29 个工具、schema v3、只读、无新表/迁移/事件/写入。实现、回归、分发、宿主边界与真实树回填见 [v0.57.0 发布验证记录](evidence/v0.57.0-release-verification.md)。

### v0.56.0 叶子工作队列最早更新优先排序（2026-12-21）

`v0.56.0` 在既有只读 `TaskTree.leaf_list`、MCP `leaf_list` 与 CLI `leaves` 的 `sort`/`--sort` 增加 `updated_asc`，是向后兼容的请求/响应增量。它在全部 AND 过滤之后、计数与分页之前，按每个叶自身的 `updated_at` 升序排列；时间相同的并列项保留创建顺序。它只提供久未更新优先的浏览顺序，不筛选状态或有效认领，不判断阻塞或是否可接手，不汇总父分支活动，也不改写时间或返回字段。默认 `created` 与 `updated`、`title`、`closed` 的既有语义不变；响应回显规范化排序名，CLI 仅在非默认时人读显示 `Filters: sort=updated_asc`，JSON/MCP 透传。游标绑定 `sort`，续页须保留，换排序须从头。领域、MCP schema 与 CLI choices 在计数分页前拒绝非法值。仍 29 工具、schema v3、只读、无新表/迁移/事件/写入；实现、回归、分发、宿主边界与真实树回填见[v0.56.0 发布验证记录](evidence/v0.56.0-release-verification.md)。

### v0.55.0 叶子工作队列规范化标题排序（2026-12-21）

`v0.55.0` 在既有只读 `TaskTree.leaf_list`、MCP `leaf_list` 与 CLI `leaves` 的 `sort`/`--sort` 增加 `title`，是向后兼容的请求/响应增量。它在全部 AND 过滤之后、计数与分页之前，按叶自身标题经 NFKC→casefold→NFKC 折叠后的码点升序排列；折叠等价的并列项保留创建顺序。不使用 locale、拼音或数字自然排序，不按分支层级分组，不搜索或改写父分支标题，返回的 `title` 保持原文。默认 `created` 与 `updated`、`closed` 的既有语义不变；响应回显规范化排序名，CLI 仅在非默认时人读显示 `Filters: sort=title`，JSON/MCP 透传。游标绑定 `sort`，续页须保留，换排序须从头。领域、MCP schema 与 CLI choices 在计数分页前拒绝非法值。仍 29 工具、schema v3、只读、无新表/迁移/事件/写入；实现、回归、分发、宿主边界与真实树回填见[v0.55.0 发布验证记录](evidence/v0.55.0-release-verification.md)。

### v0.54.0 叶子工作队列无有效认领筛选（2026-12-21）

`v0.54.0` 在既有 `TaskTree.leaf_list`、MCP `leaf_list` 与 CLI `leaves` 增加只读可选 `unclaimed`/`--unclaimed`。`true` 只保留当前没有有效认领的叶，包括未认领、租约过期或活动凭证已释放；仍被未过期租约占用的叶不出现。它筛当前有效租约而非历史；省略或 `false` 不要求有认领。布尔条件与状态、多状态、认领人、分支、标题、归档及排序 AND，先过滤再排序分页；`filters.unclaimed` 始终回显布尔值，省略为 `false`，游标绑定它。CLI 人读仅在启用时显示 `unclaimed=true`，JSON/MCP 透传；叶字段、统计快照及认领行为不变。仍 29 工具、schema v3、只读、无新表/迁移/写入；实现、回归、分发、宿主边界与真实树回填见[v0.54.0 发布验证记录](evidence/v0.54.0-release-verification.md)。

### v0.53.0 叶子工作队列标题片段筛选（2026-12-21）

`v0.53.0` 在既有 `TaskTree.leaf_list`、MCP `leaf_list` 与 CLI `leaves` 增加只读可选 `title_contains`/`--title-contains`。查询去首尾空白后须为 1–500 字符的单个非空行且不含控制或行/段分隔字符；查询和叶自身标题分别经 NFKC→casefold→NFKC 折叠后判断连续子串，仅折叠结果相同的查询写法才等价（并非任意大小写都等价），内部空白不折叠、不分词，不匹配父分支标题、`brief` 或其他字段。它与状态、认领人、分支范围、归档及排序 AND，在排序分页前应用，省略参数时原有字段语义、分页、排序与归档规则不变，但 `filters` 新增 `title_contains: null`。`filters.title_contains` 回显去除首尾空白后的原查询写法或 `null`；游标绑定最终折叠字符串，折叠结果相同的写法可改 `limit` 续页，其他上下文变化拒绝。仍 29 工具、schema v3、只读、无新表/迁移/写入，已有排序与归档契约不变。实现、回归、分发、宿主边界与真实树回填见[v0.53.0 发布验证记录](evidence/v0.53.0-release-verification.md)。

### v0.52.0 树总览顶层整棵范围叶状态汇总（2026-12-21）

`v0.52.0` 在既有 `TaskTree.tree_overview`、MCP `tree_overview` 与 CLI `overview` 顶层增加只读 `scope_leaf_status_counts`，固定五键汇总全项目或分支焦点所选范围的整棵当前可见子树叶状态，不受 `max_depth`、分页、排序或 `leaf_statuses` 影响，归档口径沿用 `include_archived`。旧顶层 `leaf_status_counts` 保持本次深度与状态筛选视图计数原义（不受分页大小影响），节点汇总、分支 `leaves:`、请求参数、分页和游标不变。CLI 人读顶部新增 `Scope leaf status:` 并保留 `Visible leaf status:`；JSON/MCP 透传新五键对象。仍 29 工具、schema v3、只读、无新表/迁移/写入。实现、回归、分发、宿主边界与真实树回填见[v0.52.0 发布验证记录](evidence/v0.52.0-release-verification.md)。

### v0.51.0 叶子工作队列直接父分支标题（2026-12-21）

`v0.51.0` 在既有 `TaskTree.leaf_list`、MCP `leaf_list` 与 CLI `leaves` 的每个叶项增加直接父分支当前标题 `parent_title`，与已有 `parent_id` 并存。字段来自同一读取快照，便于跨分支工作队列直接展示归属而不逐项 `node_get`；不内联完整祖先、不改变筛选、`sort=created|updated|closed`、分页、归档/认领、`closed_at` 或游标。CLI 人读在叶标题下增加 `branch: <title>` 行，JSON/MCP 透传；仍 29 工具、schema v3、只读、无新参数或写入路径。实现、回归、分发、宿主边界与真实树回填见[v0.51.0 发布验证记录](evidence/v0.51.0-release-verification.md)。

### v0.50.0 树总览按整棵可见子树叶状态筛选（2026-12-21）

`v0.50.0` 在既有领域 `TaskTree.tree_overview`、MCP `tree_overview` 与 CLI `overview` 增加可选 `leaf_statuses`（CLI 重复 `--leaf-status`），只保留整棵当前可见子树中至少有一个叶处于所选有效状态的节点。候选判定在深度截断与分页前，未匹配分支及后代不返回、不占深度或页预算；顶层 `total_visible_nodes`、`leaf_status_counts`、截断与页预算描述筛选后视图，节点 `subtree_leaf_status_counts` 仍提供完整可见子树五键计数，`child_count` 等元数据不被按叶状态重算。筛选值仅接受五态精确字符串，非空、去重、固定顺序回显；省略保持旧视图，空/未知/大小写/非字符串拒绝。游标绑定规范化白名单与会话上下文，等价重复和调整 `limit` 接受，省略、更换、旧或跨范围游标拒绝。只读、无新工具/表/迁移/事件，仍 29 工具、schema v3；既有排序、计数、权限与写路径不变。实现、回归、分发和宿主边界见[v0.50.0 发布验证记录](evidence/v0.50.0-release-verification.md)。

### v0.49.0 树总览节点级子树进度汇总（2026-12-20）

`v0.49.0` 在既有 `tree_overview` 每个返回节点新增只读 `subtree_leaf_status_counts`（含 `open`、`in_progress`、`blocked`、`done`、`dropped` 五键），汇总该节点整棵当前可见子树的叶有效状态。它是纯响应增量：旧请求参数、上层旧字段 `leaf_status_counts`、匹配与排序、分页和截断语义不变；默认排除归档整棵，显式 `include_archived=true` 才纳入，深度、当前页或排序不会截断汇总。CLI `overview` 在分支人读标签追加非零状态或 `leaves: none`，JSON/MCP 返回每个节点的完整对象；仅影响人读文本格式，不改变机器字段。不新增 MCP 工具（仍 29 个）、表、schema v3、迁移或写入路径，不扩大宿主支持结论。完整回归、分发、宿主边界与真实树回填见[v0.49.0 发布验证记录](evidence/v0.49.0-release-verification.md)。

### v0.48.0 叶子工作队列最近完成排序（2026-12-20）

`v0.48.0` 在既有 `TaskTree.leaf_list`、MCP `leaf_list` 与 CLI `leaves` 的 `sort` 增加 `closed`，是向后兼容的请求/响应增量：省略参数仍为 `created`，`updated` 仍按叶自身 `updated_at` 降序，`closed` 仅在 AND 过滤后、分页前把当前 `done`/`dropped` 且 `closed_at` 非空的叶按终态完成时间降序置前，其余项按原创建顺序列后；并列及后一组均保留创建顺序。它不从 `updated_at` 推断完成、不把重开或升格的历史完成当当前值、不聚合子树、不重算或写回时间，不改变匹配总数、分页预算、状态/认领/归档语义或旧字段。续页保留 `sort` 并由 `next_cursor` 绑定，换排序、省略已绑定值或旧游标返回 `INVALID_ARGUMENT`、`details.field=cursor`，同上下文可改 `limit`；领域严格枚举，MCP 输入枚举与 CLI choices 先拒绝非法值。仍 29 工具、schema v3，无新表、迁移、事件或写入路径。领域、CLI、真实 MCP/stdio、技能与文档契约见[v0.48.0 发布验证记录](evidence/v0.48.0-release-verification.md)。

### v0.47.0 叶子工作队列最近更新排序（2026-12-20）

`v0.47.0` 在既有 `TaskTree.leaf_list`、MCP `leaf_list` 与 CLI `leaves` 增加可选 `sort`（`created` 默认，稳定创建顺序；`updated` 按每个叶自身节点 `updated_at` 降序，时间相同保留创建顺序），是向后兼容的请求/响应增量：旧调用省略参数保持原顺序，响应新增 `sort=created` 回显。它只在 AND 过滤后、分页前重排叶自身队列，不汇总子树活动、不重算或写回时间，不改变匹配总数、分页预算、状态/认领/归档语义或旧字段。`sort` 必须在续页保留并绑定到 `next_cursor`，换排序、省略已绑定值、使用旧版游标均返回 `INVALID_ARGUMENT`、`details.field=cursor`，同上下文可改 `limit`。领域只接受精确字符串；MCP 输入枚举与 CLI choices 先拒绝非法值。仍 29 工具、schema v3，无新表、迁移、事件或写入路径。领域、CLI、真实 MCP/stdio、技能与文档契约见[v0.47.0 发布验证记录](evidence/v0.47.0-release-verification.md)。

### v0.46.0 树总览近期活动排序（2026-12-20）

`v0.46.0` 在既有 `TaskTree.tree_overview`、MCP `tree_overview` 与 CLI `overview` 增加可选 `sort`（`created` 默认，稳定创建顺序；`recent` 同级兄弟按整棵子树最新活动降序，时间相同保留创建顺序），是向后兼容的请求/响应增量：旧调用省略参数仍保持原顺序，响应新增 `sort=created` 回显。它只重排同一父节点的兄弟组，仍父先于子 BFS，不改变深度、计数、归档/休眠判断、分页预算或历史字段；总览与 `branch_id` 焦点均支持。`sort` 必须在每次续页重复并绑定到 `next_cursor`，换模式、省略已绑定值、使用旧版游标均返回 `INVALID_ARGUMENT`、`details.field=cursor`，同上下文可改 `limit`。领域只接受精确字符串；MCP 输入枚举先拒绝非法值。仍 29 工具、schema v3，无新表、迁移、事件或写入路径。领域、CLI、真实 MCP/stdio、技能与文档契约见[v0.46.0 发布验证记录](evidence/v0.46.0-release-verification.md)。

### v0.44.0 终态叶子完成时间读模型（2026-12-20）

`v0.44.0` 在既有 `TaskTree.leaf_list` 每项和 `node_get` 顶层增加可空 `closed_at`，MCP 同名只读工具与 CLI `leaves`/`show` 同步，是向后兼容的响应字段增量。当前为 `done`/`dropped` 时投影最新 `leaf.finished` 事件按最大序号的 UTC 时间，只读事件时间、不读载荷；非终态、旧记录无事件、重开或升格为 `null`，再次完成后取新值。它是可随状态改变而隐藏的派生读模型，不替代 `updated_at`，不补写旧库，仍 29 工具、schema v3，无新表、迁移或写入口，筛选、计数、分页、归档、认领摘要与旧客户端字段兼容。领域、CLI、真实 MCP/stdio 与技能回归边界见[v0.44.0 发布验证记录](evidence/v0.44.0-release-verification.md)。

### v0.43.0 只读文档大纲按标题级别闭区间筛选（2026-12-20）

`v0.43.0` 为 `TaskTree.doc_outline`、MCP `doc_outline` 与 CLI `outline` 增加可选 `min_level`/`max_level`（CLI `--min-level`/`--max-level`，严格 1–6、默认 1/6、min 不大于 max），是向后兼容的参数与响应字段增量。级别范围在计数与分页前筛选标题，响应回显规范化边界；`section_end_line` 仍按整篇完整未筛选标题计算，过滤不截断父节。空文档/无匹配范围返回空列表，默认调用保持旧结果与字段，续读保留同一修订、两边界与归档选项，CLI 人读仅非默认范围显示级别。错误边界、历史/归档、只读快照及真实 MCP/stdio 回归见[v0.43.0 发布验证记录](evidence/v0.43.0-release-verification.md)。

### v0.42.0 只读文档大纲返回章节闭区间末行（2026-12-20）

`v0.42.0` 保持 `TaskTree.doc_outline`、MCP `doc_outline` 与 CLI `outline` 的签名、29 个工具、schema v3 与全部只读边界，给每个 ATX/单行 Setext 标题增加向后兼容字段 `section_end_line`。它是后续第一个同级或更高级标题的前一行，无则文档最后逻辑行，因此父节范围包含更深子节；值由整篇所选修订的已识别标题计算，分页或起点不截断它。旧调用方可忽略该字段；标题对象原有四字段的含义不变，CLI JSON 透传、人读显示闭区间，不增加参数、表、迁移、事件或写入口。回归、分发与宿主边界见[v0.42.0 发布验证记录](evidence/v0.42.0-release-verification.md)。

### v0.41.0 只读文档大纲补齐单行 Setext（2026-12-20）

`v0.41.0` 保持 `TaskTree.doc_outline`、MCP `doc_outline` 与 CLI `outline` 的签名、29 工具、schema v3 和全部只读边界，仅扩展大纲识别：除 ATX 外还识别紧随普通文本行的全 `=`（1 级）/全 `-`（2 级）单行 Setext。标题取文本行、`line_no` 是该文本行的逻辑行号、`title` 仍规范化为至多 200 字符单行片段；下划线不单独计数。ATX 优先，合法下划线紧跟段落后按 Setext 解释而非分隔线；多行 Setext、列表/引用文本、缩进或围栏代码、HTML 结构未专门解析，不渲染行内 Markdown、不返回正文。分页、修订选择、归档门禁和只读快照契约不变。回归、分发与宿主边界见[v0.41.0 发布验证记录](evidence/v0.41.0-release-verification.md)。

### v0.40.0 有界只读 Markdown ATX 文档大纲（2026-12-20）

`v0.40.0` 新增领域 `TaskTree.doc_outline`、第 29 个只读 MCP 工具 `doc_outline` 与 CLI `outline`，只读返回指定文档修订从 `start_line` 起的有界 ATX 标题列表（一基逻辑行号、1–6 级、规范化至多 200 字符单行标题），默认 20、1–100，可固定历史修订或显式包含归档。识别行首至多三个空格的 ATX 标题，跳过反引号/波浪号围栏以及缩进代码、引用、HTML 与 Setext；空文档或末尾之后零命中返回空列表与 `has_more=false`，空文档只接受起点 1，非空越界起点和非法预算为 `INVALID_ARGUMENT`；未知文档/修订为 `NOT_FOUND`。不返回正文，不写修订、任务、事件或缓存，无新表、迁移或写入口；仍 schema v3、29 工具。`next_start_line` 为下一检索起点而非签名游标，跨页保留同一修订号。领域、CLI 与技能契约先红后绿，MCP 接入后补正例；布尔校验误判只修测试，不放宽接口。本地 Windows 非 MCP **352 passed**、WSL2 完整 **372 passed**。发布、安装、宿主边界与真实树回填见[v0.40.0 发布验证记录](evidence/v0.40.0-release-verification.md)。

### v0.39.0 文档定位的邻接上下文预览（2026-12-20）

`v0.39.0` 为 `TaskTree.doc_find`、MCP `doc_find` 与 CLI `find` 增加可选 `context_lines`（CLI `--context`，0–5，默认 0）。每个当页匹配的 `context_before`/`context_after` 各自只取命中前后的文档逻辑行，至多 N 项，使用与命中相同的有界规范化片段；窗口可跨匹配重复，不改变匹配计数、`omitted_matches`、`has_more` 或 `next_start_line`，不替代 `doc_excerpt`/`doc_get`。查询只读，仍 28 个工具、schema v3，无新表、迁移或写入口。先红覆盖领域、CLI 参数与技能文档，MCP 正例回归在实现后补齐；本地 Windows 非 MCP **347 passed**、WSL2 完整 **366 passed**。发布、安装、宿主边界与真实树回填见[v0.39.0 发布验证记录](evidence/v0.39.0-release-verification.md)。

### v0.38.0 文档修订有界行定位（2026-12-20）

`v0.38.0` 让领域 `TaskTree.doc_find`、第 28 个只读 MCP 工具 `doc_find` 与 CLI `find` 在单个文档修订的逻辑行中不区分大小写定位文本，仅返回匹配行号、有界单行片段与计数及 `next_start_line`，不返回整篇正文；可固定历史修订、从指定行开始或显式包含归档。查询不修改修订、任务或事件，不新增表、迁移或写入口，仍 28 个工具、schema v3。领域、CLI 与技能文档契约先红后绿，MCP 与其正例在实现后补齐；本地 Windows 非 MCP **344 passed**、WSL2 完整 **363 passed**。发布、安装、宿主边界与真实树回填见[v0.38.0 发布验证记录](evidence/v0.38.0-release-verification.md)。

### v0.32.0 按不可变修订 ID 读取历史正文（2026-12-20）

`v0.32.0` 让 `TaskTree.doc_get`、MCP `doc_get` 与终端 `revision` 接受不可变修订 UUID。`revision_id` 可单独定位所属文档并读取当时修订；与 `document_id` 同用时须匹配，`revision_no` 与 `revision_id` 互斥；归档门禁、响应形状、旧按文档读取与只读性质保持，仍 23 个 MCP 工具、schema v3，不增写入口。完整源码基线、失败尝试、验证范围、分发、安装、宿主与真实树回填见[v0.32.0 发布验证记录](evidence/v0.32.0-release-verification.md)。

### v0.31.0 树总览续页上下文绑定（2026-12-20）

`v0.31.0` 将 `tree_overview` 的续页游标绑定到规范化分支焦点或全项目模式以及 `max_depth`、`include_archived`、`dormant_after_days`。同一上下文可调整 `limit` 与等价 UUID 拼写；改深度、归档可见性、休眠阈值或跨入口/旧格式游标被拒绝。领域先红后绿，CLI 与 MCP 随后补齐回归；不增工具、写入口、表或迁移，仍 23 工具、schema v3。完整命令、分发、安装、宿主与真实树回填见[v0.31.0 发布验证记录](evidence/v0.31.0-release-verification.md)。

### v0.29.1 分支焦点总览契约补丁（2026-12-20）

`v0.29.0` 标签保留。安装版真实调用 `overview --branch ... --max-depth 0` 返回 `INVALID_ARGUMENT`，源码/帮助/通用游标也证明深度零和焦点绑定未实现；不能把计划语义写成原版已验收。`v0.29.1` 更新领域校验、概览专用游标和 CLI/MCP 说明，领域、CLI、真实 MCP 回归通过；本地完整、补丁分发、安装、宿主及真实树边界见[v0.29.1 发布验证记录](evidence/v0.29.1-release-verification.md)。

### v0.29.0 分支焦点与有界子树（初步交付，范围更正）（2026-12-20）

`v0.29.0` 为既有 `tree_overview` 的领域、MCP 与 CLI 增加可选分支焦点与有界子树：局部节点/计数/截断/分页、相对深度、显式拒绝非分支或隐式归档焦点可用；实测最低深度为 1，游标未绑定焦点，这两项不能按原发布说明验收。仍 23 个 MCP 工具、schema v3，无新表、迁移或写路径。原发布记录见[v0.29.0 发布验证记录](evidence/v0.29.0-release-verification.md)，修复和最终验收入口见上一节。

### v0.28.0 MCP 脱敏审计时间线（2026-12-20）

`v0.28.0` 新增第 23 个只读 MCP 工具 `event_list`，薄适配既有的 `TaskTree.event_list`，让 MCP 客户端无需另起终端即可核对任务与知识变更来源。可选 `limit`（默认 20，1–100）、严格排他 `before_seq`/`after_seq`、`order`（`desc` 默认或 `asc`）、`since`/`until`、`entity_type`/`entity_id`、单值或多值事件类型 `event_type`/`event_types` 以及历史标签 `event_actor`/`event_actors`。历史 actor 过滤映射领域参数，不改变通用调用身份；它是写入方自述标签，不是认证或独立评审。响应只含事件元数据，认领类事件规范化为叶子引用，不返回原始认领 ID、fence、载荷、任务说明或文档正文。方向化续页、末页游标、排他边界、非法组合、归档实体历史及只读快照沿用领域；不新增 SQL 过滤能力、MCP 调用身份语义、表、schema v3、迁移、CLI、领域或写路径。真实回归、分发与宿主边界以[v0.28.0 发布验证记录](evidence/v0.28.0-release-verification.md)为准。

### v0.27.1 MCP 修订目录发布一致性修复（2026-12-20）

`v0.27.1` 只修复 `scripts/smoke_installed.py` 的工具白名单遗漏 `doc_revisions`，并新增从真实 MCP 注册源码提取工具名与发布冒烟清单对账的契约测试。它不改变领域、CLI、MCP 运行时、工具注解或宿主支持范围；`v0.27.0` 标签保持不可变，其 Release 冒烟失败和补丁验证以[v0.27.1 发布验证记录](evidence/v0.27.1-release-verification.md)为准。

### v0.27.0 MCP 修订目录（2026-12-20）

`v0.27.0` 新增只读 MCP 工具 `doc_revisions`（工具面由 21 个变为 22 个），与 CLI `revisions` 共享领域查询，支持必填 `document_id`、可选 1–100 的 `limit`（默认 20）、严格排他 `before`/`after`、`order`（仅字符串 `desc` 默认或 `asc`）与 `include_archived`（默认 `false`）。返回修订元数据含标题和内容 SHA-256，不读取或返回正文/正文片段；方向化游标、归档边界、空窗、结构化错误与只读快照沿用领域。领域签名、CLI、表、schema v3、数据库迁移、写路径与已记录的宿主支持范围不变；不据此新增对其他宿主或跨供应商验证的声明。本地回归、安装与宿主验证边界以及后续冒烟清单修复，以[v0.27.1 发布验证记录](evidence/v0.27.1-release-verification.md)为准。
