# 开发与测试说明

本文件记录 task-tree 当前**已实装**的开发、测试、CLI 与 MCP 用法。产品边界以 [需求文档](requirements.md) 为准，接口与数据模型以 [架构文档](architecture.md) 为准，宿主实测状态见 [兼容性记录](compat.md)。

> 当前实现进度：`v0.1.0` 交付了 M1 领域内核、M2 的 MCP stdio 适配、17 个 P0 工具与独立 SKILL；**`v0.2.0`** 已交付 M3 的搜索、分支归档/恢复、休眠/来源提示、追加写入幂等，以及通过 CLI / Python 提供的 JSON/Markdown 快照导出与非覆盖式导入；MCP 共 20 个工具、schema v3。`v0.1.0` 的 Cursor + Codex 真实宿主验收历史见[兼容性记录](compat.md)与[验收证据](evidence/v0.1.0-host-acceptance.md)；`v0.2.0` 新工具与快照由两个独立 Codex 会话完成自举复测，Cursor 的 M3 复测被周配额阻断，见[v0.2.0 复测证据](evidence/v0.2.0-selfhost-and-host-retest.md)。

## 1. 环境要求

- Python **≥ 3.10**
- 领域内核只依赖 Python 标准库与内置 `sqlite3`
- MCP 适配层依赖官方 Python MCP SDK：`mcp>=2.3.0` 与 `pydantic>=2.10,<3`（当前锁文件为 `mcp 2.3.0`、`pydantic 2.14.4`）；导入 `task_tree` 内核本身不导入 MCP SDK
- 开发/测试依赖：`pytest`、`ruff`
- 可选：`uv`（本仓库用它创建环境、安装与构建；也支持标准 `venv` + `pip`）

本地直接验证过的组合包括：Windows + CPython 3.15.0 的 119 个非 MCP 用例（内核、CLI、并发、快照、SKILL 契约与 M3 测试）；WSL2 Linux + CPython 3.10.12 的完整 128 个用例（含 MCP stdio 协议测试）。Windows 本机受限沙箱不能跑异步 MCP 用例，原因见下文。已推送的 M3 第一切片提交 `a3c39f7` 的四组远端 CI [全部通过](https://github.com/ayukyo/task-tree/actions/runs/50025100781)，记录见[兼容性记录](compat.md)；该运行不包含后续导出/导入改动，后者的远端 CI 以 GitHub Actions 实际记录为准。真实 Cursor CLI / Codex CLI 的 `v0.1.0` 验收走的是 Windows 宿主经 `wsl.exe` 启动 WSL2 MCP Server，不是 Windows 原生 Python 进程。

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

发布候选实现（M3 第二切片提交 `26b3635`，开发版本号 `0.2.0.dev0`；`v0.2.0` 在此基础上同步版本号、文档并修正一处测试夹具，不改变生产代码）的完整套件在 WSL2 环境运行，结果为 **128 passed**（CPython 3.10.12，包含真实 stdio MCP 协议、M3 新工具与快照测试）；同一代码在 Windows CPython 3.15.0 上排除 `tests/test_mcp.py` 后为 **119 passed**。`v0.1.0` 发布前的 87 项历史结果与 CI 运行见[兼容性记录](compat.md#3-自动化协议客户端与平台记录)。

### 测试覆盖概览

当前测试共 128 个用例（`pytest` 收集口径）：

| 文件 | 关注点 |
| --- | --- |
| `tests/test_workspace.py` | 初始化幂等、主干、事件、重开持久化、v1→v2 迁移、参数校验、过高 schema 拒绝打开 |
| `tests/test_tree.py` | 分支/叶子创建与编辑 CAS、阻塞/解除/重开、列表分页/裁剪、升格、输入边界 |
| `tests/test_documents.py` | 文档创建、修订 CAS、历史读取、摘要唯一约束、角色与来源校验 |
| `tests/test_claims.py` | 认领、租约边界、续租/释放/完成/放弃、过期接手、fence 失效矩阵 |
| `tests/test_outputs_sediments.py` | 交付产出、沉淀来源校验、权限/状态门禁、升格后的来源保持 |
| `tests/test_invariants.py` | 追加写事件、不可变表触发器、失败 CAS 不破坏状态 |
| `tests/test_concurrency.py` | 真实多进程抢同一叶子恰好一个成功、不同叶子并行、持锁进程被杀后的接手与 WAL 单写入者 |
| `tests/test_cli.py` | `task-tree init/version/export/import` 人类与 JSON 输出、退出码、actor 注入、标准输入/标准输出与原子文件写出 |
| `tests/test_mcp.py` | 20 个工具的注册与 schema（含搜索、归档/恢复）、只读/写工具注解、工作区与 actor 解析、临时身份、结构化成功/失败信封、未知工具与非法参数、敏感凭证不泄漏、真实 stdio 子进程握手/调用/关闭、跨工具闭环，以及新工具经 MCP 的成功/失败路径 |
| `tests/test_m3_features.py` | 搜索的中文/Unicode 命中、类型、有界片段、归档过滤与分页；归档隐藏/恢复边界、有效认领拒绝与事务回滚；休眠阈值与全子树活动汇总；来源更新提示；幂等重放/冲突/并发重试/失败不占键/凭据失效后的重放/记录不可改删；v2→v3 向前迁移与 v3 新高版本拒绝 |
| `tests/test_snapshot.py` | JSON 导出摘要与重复导出一致性、全套数据与历史恢复（含活动认领凭证、fence 延续、升格来源、归档状态、旧修订/事件/幂等记录）、恢复后归档边界（归档叶子认领返回 `NOT_CLAIMABLE`、归档父分支下新增叶子返回 `ARCHIVED`）、篡改与非法快照拒绝且不污染目标、非覆盖已有工作区与 CLI 文件写出原子性 |
| `tests/test_skill.py` | `SKILL.md` frontmatter、体量预算、相对参考链接、工具参考覆盖全部暴露工具、恢复参考覆盖关键错误码与凭证保密提示 |

## 4. CLI 用法

Windows PowerShell：

```powershell
.\.venv\Scripts\task-tree.exe --version
.\.venv\Scripts\task-tree.exe init D:\work\my-project --actor alice --project-name "My Project" --json
.\.venv\Scripts\task-tree.exe mcp --workspace D:\work\my-project --actor alice
.\.venv\Scripts\task-tree.exe export D:\work\my-project -o D:\work\tree.json
.\.venv\Scripts\task-tree.exe export D:\work\my-project --format markdown -o D:\work\review.md
.\.venv\Scripts\task-tree.exe import D:\work\tree.json D:\work\restored --actor alice --json
```

Linux / macOS：

```bash
.venv/bin/task-tree --version
.venv/bin/task-tree init ~/work/my-project --actor alice --project-name "My Project" --json
.venv/bin/task-tree mcp --workspace ~/work/my-project --actor alice
.venv/bin/task-tree export ~/work/my-project -o ~/work/tree.json
.venv/bin/task-tree export ~/work/my-project --format markdown -o ~/work/review.md
.venv/bin/task-tree import ~/work/tree.json ~/work/restored --actor alice --json
```

- `init` 在目标工作区创建 `.task-tree/tree.db` 与唯一主干根节点；重复初始化同一工作区幂等返回 `already_initialized: true`，不覆盖数据。省略 `--actor` 时依次读取 `TASK_TREE_ACTOR`、当前登录用户名，最后回退为 `owner`。`--json` 需放在 `init` 子命令之后；失败时输出 `{"ok": false, "error": {...}}` 并返回非零退出码。
- `mcp` 在 **stdio** 上运行 MCP Server，正常时不向终端输出交互提示，由宿主进程通过 JSON-RPC 驱动；请勿在普通终端交互运行。`--workspace` 省略时依次读取 `TASK_TREE_WORKSPACE`、当前目录；`--actor` 省略时读取 `TASK_TREE_ACTOR`，仍没有则生成进程内稳定的临时标签 `agent-<6 位十六进制>`。临时身份会写入每条结果的 `meta`，并标记 `temporary_actor: true`；连接临时身份认领的任务前应告知用户该标签，需要跨会话可识别时请配置稳定 actor。
- `mcp` 不自动初始化工作区；数据库不存在时工具调用返回结构化 `NOT_FOUND` 并提示先运行 `task-tree init`。无效的 actor/空白 workspace 在启动阶段以退出码 2 报 `INVALID_ARGUMENT`；正常媒体输入、工具参数错误、领域错误通过工具结果返回，由宿主显示。
- `version` 输出包版本；`--version` 输出 `task-tree <version>`。
- `export [path] [--format json|markdown] [-o FILE]` 从同一读事务导出一个工作区；默认 `--format json`、`-o -` 写标准输出。`--format markdown` 只输出供人审阅的有损视图，**不可导入**。写文件时先在目标目录创建临时文件再原子替换，失败不留下半成品；工作区不存在时返回 `NOT_FOUND`。JSON 含完整历史与活动认领的 `claim_id`/`fence` 等敏感信息，按敏感文件保管，不要贴入聊天、日志或公开仓库。
- `import SNAPSHOT [path] [--actor 标签] [--json]` 只恢复到全新/空工作区；`SNAPSHOT` 可为文件或 `-`（标准输入）。校验通过后先在目标目录构建临时数据库并恢复全部表，再原子发布为 `.task-tree/tree.db`；已有工作区（哪怕数据库不是合法 SQLite）返回 `PROJECT_EXISTS`，不覆盖、不合并，失败不留下临时文件或半初始化的 `.task-tree/`。`--actor` 省略时与 `init` 相同（环境变量、登录用户、`owner`），仅记为导入操作者，不替换快照中的历史归属。JSON 输出含 `project`、`schema_version`、`format_version`、`digest` 与 `counts`。
- 快照信封为 `task-tree-snapshot` v1，摘要为去掉 `integrity` 字段后规范化 JSON 的 SHA-256，用于发现损坏/非预期改动而非身份认证或加密。当前没有远端合并、在线同步或实时热备份；备份语义与格式细节见[架构设计](architecture.md#68-快照导出导入与恢复m3-开发版已实装仅-cli--python)。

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
- 文档修订、产出、沉淀、事件与幂等记录不可改删。`0.2.0` 可通过 `search`、`branch_archive`、`branch_restore` 与 `tree_overview(include_archived=..., dormant_after_days=...)` 使用搜索/归档/休眠能力；`output_add`/`sediment_add` 可传 `idempotency_key`。宿主插件、叶子依赖与写范围提示仍未实装，属于后续范围。
- 快照 API：已打开的 `TaskTree` 实例提供 `export_snapshot()`（返回带摘要的信封字典）与 `export_markdown()`（只读审阅文本）；无需先打开源工作区可用静态方法 `TaskTree.import_snapshot(target_workspace, actor=..., snapshot=<字典>)` 恢复到全新工作区。读 API 在同一事务里取数；导入会校验信封与全部语义不变量，不接受部分快照或合并模式。宿主插件、叶子依赖与写范围提示仍未实装，属于后续范围。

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

安装 wheel 会从包索引拉取 MCP 依赖（`mcp`、`pydantic` 及其传递依赖）。`dist/`、`.venv/`、`.task-tree/` 与测试缓存已在 [`.gitignore`](../.gitignore) 中忽略，不应提交。2026-12-17 由 `uv build` 生成的 `0.2.0` wheel 在临时全新 venv 安装通过：`task-tree --version` 返回 `0.2.0`，`init --json`、JSON/Markdown 导出、从 JSON 导入全新工作区及再次导出均成功，源与恢复后的 `data` 完全相等；这仅是干净安装 smoke，不替代 MCP 宿主验收。

## 8. 持续集成

[`.github/workflows/ci.yml`](../.github/workflows/ci.yml) 在 `ubuntu-latest` 与 `windows-latest` 上使用 Python 3.10 与 3.14 运行：

- `python -m pip install -e ".[dev]"`
- `python -m pytest -q`
- `python -m ruff check .`
- `python -m ruff format --check .`

本地未运行过的平台/版本不要宣称已通过；以 GitHub Actions 结果与 [兼容性记录](compat.md) 为准。

`0.1.0` 的候选提交曾在四组远端 CI 上通过；M3 第一切片提交 `a3c39f7` 的四组远端 CI[全部通过](https://github.com/ayukyo/task-tree/actions/runs/50025100781)；包含快照导出/导入的提交 `26b3635` 的四组远端 CI 也[全部通过](https://github.com/ayukyo/task-tree/actions/runs/50038368867)，记录见[兼容性记录](compat.md)。`v0.2.0` 发布提交 `8cb4448` 在该实现上仅同步版本号、发布文档并修正一处测试夹具，不改变生产代码，其[四组远端 CI 全部通过](https://github.com/ayukyo/task-tree/actions/runs/50046228763)；不要把前一版本的运行结果当作当前提交的证明。

## 9. 文档与实现状态

- 架构文档已将 schema v3 幂等表、搜索/归档/恢复、休眠/来源提示、20 个 MCP 工具与信封格式同步到第 5–9 节，精确 schema 以运行中的 MCP `tools/list` 与[工具参考](../skills/task-tree/references/tools.md)为准。
- 当前发布版本 `0.2.0`：M3 的搜索/归档/幂等与 JSON/Markdown 快照导出/导入均已通过本地 WSL 完整自动化、Windows 非 MCP 回归与四组远端 CI，并完成两个独立 Codex CLI 会话的真实自举复测；Cursor 的 M3 复测被周配额阻断，Claude Code 与 DSH 未验证。`v0.1.0` 的 Cursor + Codex 双会话验收见[兼容性记录](compat.md)。后续范围以[开发计划](development-plan.md)为准，不把规划中的叶子依赖、宿主插件等能力当作已可用功能。
