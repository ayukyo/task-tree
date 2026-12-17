# 兼容性与实测记录

本文件只记录实际执行过的验证；“未验证”不等于“不支持”。日期、宿主/客户端精确版本、操作系统、配置结构、场景与原始记录摘要见 [v0.1.0 真实宿主验收证据](evidence/v0.1.0-host-acceptance.md)、[v0.2.0 自举与真实宿主复测证据](evidence/v0.2.0-selfhost-and-host-retest.md)与 [v0.3.0 分发与安装验证记录](evidence/v0.3.0-distribution-verification.md)。

## 1. 结论摘要

2026-12-17，在同一个隔离工作区中，用 **Cursor CLI** 与 **Codex CLI** 两个真实宿主完成了 MCP + SKILL 多会话协作验收。两者都从 Windows 启动 `wsl.exe`，由 WSL2 中的独立 Python 进程运行 `task-tree mcp`，共享同一个 SQLite 工作区。

- **Codex CLI `0.167.0-alpha.3.2`：** 已验证独立交付、跨宿主并发争抢、租约到期接手、旧凭证拒绝，以及**真正恢复原会话**后写入被 `FENCE_STALE` 拒绝并停止重试。
- **Cursor CLI `2026.11.22-e9042b2`：** 已验证独立交付、跨宿主并发争抢、60 秒短租约持有及到期被接手，以及旧 Cursor 凭证被拒绝。**原会话恢复尝试因 Cursor 周配额限制未成功执行，因此不把 Cursor 记为已覆盖该子场景。**
- **Claude Code、DeepSeek Harness（DSH）：未验证。** 只提供接入线索，不宣称已支持。

随后发布 `v0.2.0` 时，新增的 MCP 工具/幂等与快照由**两个独立 Codex CLI 会话**（同一宿主上的两个独立进程/线程）从 SKILL 出发做真实自举复测：A 实测 `search`、归档/恢复、休眠可见性、`output_add` 幂等重放并沉淀；B 实测 CLI JSON/Markdown 导出、全新目录恢复且 `data` 完全一致、重复导入被拒且恢复库不变并沉淀。Cursor CLI 的 M3 复测尝试被周配额阻断，**在产生任何工具调用前退出，所以 Cursor 的 M3 新能力仍未验证**；这不是新增两家宿主的验收。

这里的“支持”仅限于表中写明的宿主版本与验证范围，不代表所有操作系统、终端或分发方式均已验证。

验证结论按版本分界：`v0.1.0` 的 17 个 P0 工具与多会话并发/恢复结论来自 Cursor + Codex；`v0.2.0` 的 20 工具面与快照仅有 Codex 双会话自举复测，**Cursor 的 M3 新能力、Claude Code、DSH 与其他宿主均未验证**，不能把旧记录当作新工具已在所有已验证宿主上通过。

## 2. Agent 宿主验证矩阵

| 宿主 | 状态 | 实测版本与接入路径 | 已验证场景与边界 |
| --- | --- | --- | --- |
| Cursor CLI | **v0.1.0 已验证（有边界）；v0.2.0 新能力未验证** | `2026.11.22-e9042b2`；Windows 10.0.19045 宿主 → `wsl.exe` → WSL2 Python 3.10.12 MCP；工作区 `.cursor/mcp.json`；SKILL 在 `.cursor/skills/task-tree/` | `v0.1.0`：独立会话完成叶子并落盘、记录产出和沉淀；与 Codex 并发抢同一叶子仅 Cursor 成功；持有短租约后被 Codex 接手，旧 `claim_id`/fence 被拒。**原会话恢复被周配额阻断，该子场景未在 Cursor 上验证。** `v0.2.0` 复测尝试再次被周配额阻断、未发生工具调用；搜索/归档/幂等/快照在 Cursor 上未验证。 |
| Codex CLI | **已验证（按版本分界）** | `0.167.0-alpha.3.2`；Windows 10.0.19045 宿主 → `wsl.exe` → WSL2 Python 3.10.12 MCP；通过 `-c mcp_servers.task-tree.*` 配置；SKILL 在工作区 `.agents/skills/task-tree/` | `v0.1.0`：独立完成叶子并落盘、记录产出和沉淀；并发争抢得到 `CLAIM_HELD` 后停止；接手过期叶子并完成；旧凭证被拒；恢复原会话后写入被 `FENCE_STALE` 拒绝并只读核对。`v0.2.0`：两个独立会话从 SKILL 出发，实测 `search`、归档/恢复、休眠可见性、`output_add` 幂等、CLI JSON/Markdown 导出、全新目录恢复与重复导入拒绝，并各自沉淀。 |
| Claude Code | 未验证 | 通用 MCP stdio 与 SKILL 目录说明见[开发与测试说明](development.md#5-在-agent-宿主中接入-mcp-与-skill)。 | 未执行真实会话验收；不得写成已支持。 |
| DeepSeek Harness（DSH） | 未验证 | 未在本轮配置并运行 DSH 的 MCP bundle；SKILL 放置位置只是通用线索。 | 未验证 MCP 握手、SKILL 触发或宿主会话流程。 |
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

### 本轮覆盖的边界

- **平台：** 已验证的是“Windows 宿主 + WSL2 Linux MCP Server + `/mnt/d` 工作区”的真实接入。Windows 原生 Python 进程的 MCP/stdio 自动化测试在 GitHub Actions 中通过，但本轮没有把它作为 Cursor/Codex 宿主的实际启动路径验收。
- **未验证宿主：** Claude Code、DSH 及其它宿主没有真实调用记录；包安装、`tools/list` 成功或协议测试通过都不替代宿主验收。
- **配额限制：** Cursor 原会话恢复尝试被周配额阻断，没有产生工具调用。旧 Cursor 凭证拒绝由新开的 Codex 会话补证；真正恢复原会话后的拒绝写入在 Codex 上单独完成。两者不能混写成“Cursor 原会话恢复已验证”。
- **并发语义：** 跨宿主真实争抢由 Cursor 与 Codex 同时完成；高并发多轮竞争（8–16 个真实进程）和租约过期矩阵由自动化测试在 Linux 与 Windows 覆盖，不把两家宿主的单次竞态表述为压力测试。
- **v0.2.0 自举边界：** 两次自举会话都是 Codex CLI，不是两家不同宿主；没有在真实宿主中重新执行跨宿主并发争抢或租约接手。v0.2.0 的租约、fencing 与并发保证仍由自动化测试证明，v0.1.0 的真实宿主并发记录不冒充 M3 复测。
- **宿主配额：** Cursor 的 M3 复测在工具调用前因周配额退出，输出日志 0 工具调用；仅记录为未验证，不作为 task-tree 失败或成功证据。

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

`v0.3.0` 不新增或修改 MCP 工具、schema 或宿主交互语义，因此**不新增真实宿主验收**；上表的宿主验证状态与未验证边界保持不变。本版在 Linux/WSL 与 GitHub Actions 上增加可复现的分发验证：

| 环境 | 结果 | 范围与说明 |
| --- | --- | --- |
| WSL2 Ubuntu + CPython 3.10.12 + uv 0.13.0 | 完整套件 **132 passed**；Ruff 通过；`actionlint` 通过 | `fc07846` 上运行，新增发布契约静态测试；`uv build --out-dir dist` 生成 `task_tree-0.3.0-py3-none-any.whl` 与 sdist。 |
| 全新 venv 安装 `task_tree-0.3.0-py3-none-any.whl` | **通过** | 隔离环境安装后 `task-tree --version` 返回 `0.3.0`；`scripts/smoke_installed.py --expected-version 0.3.0` 通过真实 MCP stdio 握手、20 工具校验、分支写入回读；另以独立缓存 `uvx --from <wheel>` 包装入口运行同一冒烟通过。是安装/协议冒烟，不是宿主验收。 |
| Windows CPython 3.15.0（本机受限沙箱） | **123 项非 MCP 测试通过**；Ruff 通过 | 排除 `tests/test_mcp.py` 后运行；loopback 受限不是产品失败，不宣称 Windows 本机执行了 MCP 测试。 |
| GitHub Actions：`ubuntu-latest` / `windows-latest` × Python 3.10 / 3.14 | 四组 job **全部通过** | 实现提交 `fc07846` 的 [CI run](https://github.com/ayukyo/task-tree/actions/runs/50076483322)，包含发布契约、MCP/stdio 与既有全部自动化。 |
| Git 标签安装（`uv tool install` / `uvx`） | **通过（`task-tree 0.3.0`）** | Windows 本机隔离缓存下，`uvx --from "git+https://github.com/ayukyo/task-tree.git@v0.3.0" task-tree --version` 与 `uv tool install --force --from "git+...@v0.3.0" task-tree` 后执行安装入口均返回 `task-tree 0.3.0`；[标签 Release run 50078223314](https://github.com/ayukyo/task-tree/actions/runs/50078223314) 的构建/分发物冒烟 job 成功，PyPI job skipped。 |
| PyPI 可信发布（OIDC） | **未执行 / 开关默认关闭** | 仓库变量 `PYPI_PUBLISH_ENABLED` 与 PyPI Trusted Publisher 未配置；没有凭证、密码或长期 token，不外推为已发布 PyPI。`uvx --from task-tree` 当前不可用。 |

当前可用安装渠道为源码、annotated Git 标签的 `uv tool install`/`uvx --from git+...` 与本地构建 wheel；MCPB、MCP Registry、宿主插件与 PyPI 实际上传未交付。

## 4. 维护规则

- 宣称某宿主“支持”前，至少完成一次两个独立 Agent 会话针对同一工作区的真实闭环：分别认领不同叶子并记录产出；并发抢同一叶子仅一方成功；租约到期后另一方接手；旧凭证被拒且会话停止盲写、重新读树。恢复场景没跑通的宿主必须保留边界说明，不能用自动化测试结果代填。
- 记录宿主精确版本、配置结构（脱敏）、日期与证据位置；升级宿主后重新验证受影响的接入路径。
- 未执行的项目保持“未验证”，不用安装成功、`tools/list` 成功或单个会话调用成功替代多会话验收。
- 原始宿主日志可能含本机路径与模型输出，不直接提交；提交公开证据清单（会话/叶子/产出 ID、数据库回查、版本与 SHA-256）。
