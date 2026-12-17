# 开发与测试说明

本文件记录 task-tree 当前**已实装**的开发、测试、CLI 与 MCP 用法。产品边界以 [需求文档](requirements.md) 为准，接口与数据模型以 [架构文档](architecture.md) 为准，宿主实测状态见 [兼容性记录](compat.md)。

> 当前实现进度：`v0.1.0` 已交付 M1 领域内核、M2 的 MCP stdio 适配、17 个 P0 工具与独立 SKILL。当前主分支为 M3 第一切片开发版 **`0.2.0.dev0`**（未发布、未打 `v0.2.0` 标签）：新增搜索、分支归档/恢复、休眠/来源提示与追加写入幂等，MCP 共 20 个工具、schema v3。`v0.1.0` 的真实宿主验收历史见[兼容性记录](compat.md)与[验收证据](evidence/v0.1.0-host-acceptance.md)；新工具尚未在真实宿主重测。

## 1. 环境要求

- Python **≥ 3.10**
- 领域内核只依赖 Python 标准库与内置 `sqlite3`
- MCP 适配层依赖官方 Python MCP SDK：`mcp>=2.3.0` 与 `pydantic>=2.10,<3`（当前锁文件为 `mcp 2.3.0`、`pydantic 2.14.4`）；导入 `task_tree` 内核本身不导入 MCP SDK
- 开发/测试依赖：`pytest`、`ruff`
- 可选：`uv`（本仓库用它创建环境、安装与构建；也支持标准 `venv` + `pip`）

本地直接验证过的组合包括：Windows + CPython 3.15.0 的 106 个非 MCP 用例（内核、CLI、并发、SKILL 契约与 M3 内核测试）；WSL2 Linux + CPython 3.10.12 的完整 115 个用例（含 MCP stdio 协议测试）。Windows 本机受限沙箱不能跑异步 MCP 用例，原因见下文。跨平台 CI 矩阵为 Windows/Linux × Python 3.10/3.14，提交 `a3c39f7` 的四组 job [全部通过](https://github.com/ayukyo/task-tree/actions/runs/50025100781)，记录见[兼容性记录](compat.md)。真实 Cursor CLI / Codex CLI 的 `v0.1.0` 验收走的是 Windows 宿主经 `wsl.exe` 启动 WSL2 MCP Server，不是 Windows 原生 Python 进程。

## 2. 获取代码与安装开发环境

### 方式 A：使用 uv（推荐）

Windows PowerShell：

```powershell
git clone https://github.com/ayukyo/task-tree.git
Set-Location task-tree
uv venv --python 3.12
uv pip install --python .venv\Scripts\python.exe -e ".[dev]"
```

Linux / macOS：

```bash
git clone https://github.com/ayukyo/task-tree.git
cd task-tree
uv venv --python 3.12
uv pip install --python .venv/bin/python -e ".[dev]"
```

### 方式 B：标准 venv + pip

Windows PowerShell：

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -U pip
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
```

Linux / macOS：

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -U pip
.venv/bin/python -m pip install -e ".[dev]"
```

## 3. 运行测试与静态检查

正常 Windows、WSL/Linux 与 macOS：

```powershell
.\.venv\Scripts\python.exe -m pytest -q
uv tool run ruff check .
uv tool run ruff format --check .
```

```bash
.venv/bin/python -m pytest -q
uv tool run ruff check .
uv tool run ruff format --check .
```

> 如果已经把 `dev` 依赖装进当前环境，也可以直接运行 `.venv\Scripts\python.exe -m ruff check .`（或 Linux 下 `.venv/bin/python -m ruff`）。

测试默认在系统临时目录创建隔离工作区（每个用例独立），不写入仓库工作区。MCP 协议测试会启动本地 asyncio 事件循环与 stdio 子进程，不访问外部网络。

### 受限 Windows 沙箱的已知限制

某些受限 Windows 沙箱禁止 loopback 连接。此时 CPython 的 `asyncio.run(asyncio.sleep(0))` 会卡在 Windows `_fallback_socketpair`，与 task-tree 代码无关；受影响的是 `tests/test_mcp.py` 中的异步/stdio 用例。遇到这种情况请在 WSL/Linux 或正常 Windows 环境运行完整测试，不要将环境卡死误判为内核失败。普通内核/CLI 测试不依赖 asyncio，可直接在 Windows 运行。

`0.2.0.dev0` 当前开发切片的完整套件在同一 WSL2 环境运行，结果为 **115 passed**（CPython 3.10.12，包含真实 stdio MCP 协议与 M3 新工具）；同一工作区在 Windows CPython 3.15.0 上排除 `tests/test_mcp.py` 后为 **106 passed**。`v0.1.0` 发布前的 87 项历史结果与 CI 运行见[兼容性记录](compat.md#3-自动化协议客户端与平台记录)。

### 测试覆盖概览

当前测试共 115 个用例（`pytest` 收集口径）：

| 文件 | 关注点 |
| --- | --- |
| `tests/test_workspace.py` | 初始化幂等、主干、事件、重开持久化、v1→v2 迁移、参数校验、过高 schema 拒绝打开 |
| `tests/test_tree.py` | 分支/叶子创建与编辑 CAS、阻塞/解除/重开、列表分页/裁剪、升格、输入边界 |
| `tests/test_documents.py` | 文档创建、修订 CAS、历史读取、摘要唯一约束、角色与来源校验 |
| `tests/test_claims.py` | 认领、租约边界、续租/释放/完成/放弃、过期接手、fence 失效矩阵 |
| `tests/test_outputs_sediments.py` | 交付产出、沉淀来源校验、权限/状态门禁、升格后的来源保持 |
| `tests/test_invariants.py` | 追加写事件、不可变表触发器、失败 CAS 不破坏状态 |
| `tests/test_concurrency.py` | 真实多进程抢同一叶子恰好一个成功、不同叶子并行、持锁进程被杀后的接手与 WAL 单写入者 |
| `tests/test_cli.py` | `task-tree init/version` 人类与 JSON 输出、退出码、actor 注入 |
| `tests/test_mcp.py` | 20 个工具的注册与 schema（含搜索、归档/恢复）、只读/写工具注解、工作区与 actor 解析、临时身份、结构化成功/失败信封、未知工具与非法参数、敏感凭证不泄漏、真实 stdio 子进程握手/调用/关闭、跨工具闭环，以及新工具经 MCP 的成功/失败路径 |
| `tests/test_m3_features.py` | 搜索的中文/Unicode 命中、类型、有界片段、归档过滤与分页；归档隐藏/恢复边界、有效认领拒绝与事务回滚；休眠阈值与全子树活动汇总；来源更新提示；幂等重放/冲突/并发重试/失败不占键/凭据失效后的重放/记录不可改删；v2→v3 向前迁移与 v3 新高版本拒绝 |
| `tests/test_skill.py` | `SKILL.md` frontmatter、体量预算、相对参考链接、工具参考覆盖全部暴露工具、恢复参考覆盖关键错误码与凭证保密提示 |

## 4. CLI 用法

Windows PowerShell：

```powershell
.\.venv\Scripts\task-tree.exe --version
.\.venv\Scripts\task-tree.exe init D:\work\my-project --actor alice --project-name "My Project" --json
.\.venv\Scripts\task-tree.exe mcp --workspace D:\work\my-project --actor alice
```

Linux / macOS：

```bash
.venv/bin/task-tree --version
.venv/bin/task-tree init ~/work/my-project --actor alice --project-name "My Project" --json
.venv/bin/task-tree mcp --workspace ~/work/my-project --actor alice
```

- `init` 在目标工作区创建 `.task-tree/tree.db` 与唯一主干根节点；重复初始化同一工作区幂等返回 `already_initialized: true`，不覆盖数据。省略 `--actor` 时依次读取 `TASK_TREE_ACTOR`、当前登录用户名，最后回退为 `owner`。`--json` 需放在 `init` 子命令之后；失败时输出 `{"ok": false, "error": {...}}` 并返回非零退出码。
- `mcp` 在 **stdio** 上运行 MCP Server，正常时不向终端输出交互提示，由宿主进程通过 JSON-RPC 驱动；请勿在普通终端交互运行。`--workspace` 省略时依次读取 `TASK_TREE_WORKSPACE`、当前目录；`--actor` 省略时读取 `TASK_TREE_ACTOR`，仍没有则生成进程内稳定的临时标签 `agent-<6 位十六进制>`。临时身份会写入每条结果的 `meta`，并标记 `temporary_actor: true`；连接临时身份认领的任务前应告知用户该标签，需要跨会话可识别时请配置稳定 actor。
- `mcp` 不自动初始化工作区；数据库不存在时工具调用返回结构化 `NOT_FOUND` 并提示先运行 `task-tree init`。无效的 actor/空白 workspace 在启动阶段以退出码 2 报 `INVALID_ARGUMENT`；正常媒体输入、工具参数错误、领域错误通过工具结果返回，由宿主显示。
- `version` 输出包版本；`--version` 输出 `task-tree <version>`。

## 5. 在 Agent 宿主中接入 MCP 与 SKILL

最小 stdio 配置（JSON 形状为常见宿主约定，字段位置请按所用宿主版本文档放置）：

```json
{
  "mcpServers": {
    "task-tree": {
      "command": "D:\\work\\task-tree\\.venv\\Scripts\\task-tree.exe",
      "args": ["mcp", "--workspace", "D:\\work\\my-project", "--actor", "alice"]
    }
  }
}
```

Linux / macOS 将 `command` 改为 `/path/to/task-tree/.venv/bin/task-tree`。也可以在宿主配置的 `env` 中设置 `TASK_TREE_WORKSPACE`、`TASK_TREE_ACTOR` 并省略对应参数；显式参数优先于环境变量。

每个需要参与协作的会话使用同一工作区路径、各自独立的 actor，并由宿主启动独立 MCP 进程。它们共享同一 SQLite 数据库，不共享 `claim_id`/`fence`；接手者必须自行读树并重新认领。

已实测的 Windows 宿主 + WSL2 接入形态（Cursor CLI `2026.11.22-e9042b2` 与 Codex CLI `0.167.0-alpha.3.2`）：宿主在 Windows 上启动 `wsl.exe`，由 WSL2 中的 Python 解释器执行 `-m task_tree mcp --workspace /mnt/d/... --actor ...`。Cursor 的项目级配置模板与完整注意事项见[兼容性记录](compat.md#已验证的启动结构)；Codex 本轮以命令行 `-c mcp_servers.task-tree.command/args` 传入等价结构，没有单独验证写入用户配置文件后的加载。不要把配置示例当作其它宿主或 Windows 原生进程已经验证的证据。

SKILL 位于 [`skills/task-tree/`](../skills/task-tree/SKILL.md)，包含 `SKILL.md` 与 `references/tools.md`、`references/recovery.md`。将整个目录复制或链接到宿主的技能发现位置，或让 Agent 直接读取它；不同宿主的目录、字段与启用步骤不同。真实验收中完整目录分别放到工作区的 `.cursor/skills/task-tree/`（Cursor）与 `.agents/skills/task-tree/`（Codex）后被会话使用；实际验证状态与边界统一记录在 [兼容性记录](compat.md)。

## 6. 在 Python 中直接使用领域内核

```python
from pathlib import Path

from task_tree import TaskTree

workspace = Path("D:/work/demo")
init = TaskTree.initialize(workspace, actor="alice", project_name="Demo")
root_id = init["project"]["root_node_id"]

with TaskTree.open(workspace / ".task-tree" / "tree.db", actor="alice") as tree:
    branch = tree.branch_add(root_id, title="登录体验")
    leaf = tree.leaf_add(branch["id"], title="梳理现有错误提示")
    claim = tree.leaf_claim(leaf["id"], lease_seconds=1800)
    tree.output_add(
        leaf["id"],
        claim_id=claim["claim_id"],
        fence=claim["fence"],
        kind="note",
        title="访谈记录",
        summary="...",
    )
    tree.leaf_release(leaf["id"], claim_id=claim["claim_id"], fence=claim["fence"])
```

- 入口位于 [`src/task_tree/core/service.py`](../src/task_tree/core/service.py) 的 `TaskTree`；导出错误码与异常见 [`src/task_tree/errors.py`](../src/task_tree/errors.py)；MCP 薄适配位于 [`src/task_tree/mcp_server.py`](../src/task_tree/mcp_server.py)。
- 所有修改类调用记录事件与 actor；时间由可注入 `Clock` 产生。失败抛出 `TaskTreeError`，`code` 为稳定字符串，`details` 含字段/实体信息。
- 文档修订、产出、沉淀、事件与幂等记录不可改删。当前 `0.2.0.dev0` 可通过 `search`、`branch_archive`、`branch_restore` 与 `tree_overview(include_archived=..., dormant_after_days=...)` 使用搜索/归档/休眠能力；`output_add`/`sediment_add` 可传 `idempotency_key`。导出/导入与宿主插件仍未实装，属于后续范围。

## 7. 构建与安装冒烟

```powershell
uv build
uv venv C:\Temp\task-tree-clean
uv pip install --python C:\Temp\task-tree-clean\Scripts\python.exe (Get-ChildItem dist\*.whl | Select-Object -First 1).FullName
C:\Temp\task-tree-clean\Scripts\task-tree.exe --version
```

Linux / macOS：

```bash
uv build
uv venv /tmp/task-tree-clean
uv pip install --python /tmp/task-tree-clean/bin/python dist/task_tree-*.whl
/tmp/task-tree-clean/bin/task-tree --version
```

安装 wheel 会从包索引拉取 MCP 依赖（`mcp`、`pydantic` 及其传递依赖）。`dist/`、`.venv/`、`.task-tree/` 与测试缓存已在 [`.gitignore`](../.gitignore) 中忽略，不应提交。2026-12-17 由 `uv build` 生成的 `0.2.0.dev0` wheel 已在临时全新 venv 安装，`task-tree --version` 返回 `0.2.0.dev0` 且 `init --json` 成功；这仅是干净安装 smoke，不替代 MCP 宿主验收。

## 8. 持续集成

[`.github/workflows/ci.yml`](../.github/workflows/ci.yml) 在 `ubuntu-latest` 与 `windows-latest` 上使用 Python 3.10 与 3.14 运行：

- `python -m pip install -e ".[dev]"`
- `python -m pytest -q`
- `python -m ruff check .`
- `python -m ruff format --check .`

本地未运行过的平台/版本不要宣称已通过；以 GitHub Actions 结果与 [兼容性记录](compat.md) 为准。

`0.1.0` 的候选提交曾在四组远端 CI 上通过；`0.2.0.dev0` 开发切片提交 `a3c39f7` 的四组远端 CI 也[全部通过](https://github.com/ayukyo/task-tree/actions/runs/50025100781)，记录见[兼容性记录](compat.md)。不要将前一版本的运行结果当作当前提交的证明。

## 9. 文档与实现状态

- 需求与架构文档保留“草案”措辞的是产品/协议层面的设计；当前开发版已将 schema v3 幂等表、搜索/归档/恢复、休眠/来源提示、20 个 MCP 工具与信封格式同步到架构文档第 5–9 节，精确 schema 以运行中的 MCP `tools/list` 与 [工具参考](../skills/task-tree/references/tools.md) 为准。
- 当前包版本 `0.2.0.dev0`（未发布）：M3 第一切片已实装并通过 WSL 完整自动化与四组远端 CI，但导出/导入、真实自举与真实宿主新工具重测尚未完成。Cursor CLI 与 Codex CLI 的双会话验收属于 `v0.1.0`，见[兼容性记录](compat.md)；Claude Code 与 DSH 未验证。后续范围以[开发计划](development-plan.md)为准，不把规划中的导出/导入等能力当作已可用功能。
