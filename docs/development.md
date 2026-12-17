# 开发与测试说明

本文件记录 task-tree 当前**已实装**的开发、测试与最小 CLI 用法。产品边界以 [需求文档](requirements.md) 为准，接口与数据模型以 [架构文档](architecture.md) 为准。

> 当前实现进度：M1 领域内核与持久化闭环已落地（版本 `0.1.0.dev0`）。MCP Server 与独立 SKILL 属于 M2，尚未提供 `task-tree mcp` 命令。

## 1. 环境要求

- Python **≥ 3.10**（已在 Windows + CPython 3.15.0 实测；CI 覆盖 Windows/Linux 与最低版本）
- 运行内核只依赖 Python 标准库与内置 `sqlite3`
- 开发/测试依赖：`pytest`、`ruff`
- 可选：`uv`（本仓库用它创建环境、安装与构建；也支持标准 `venv` + `pip`）

## 2. 获取代码与安装开发环境

### 方式 A：使用 uv（推荐）

Windows PowerShell：

```powershell
git clone git@github.com:ayukyo/task-tree.git
Set-Location task-tree
uv venv --python 3.12
uv pip install --python .venv\Scripts\python.exe -e ".[dev]"
```

Linux / macOS：

```bash
git clone git@github.com:ayukyo/task-tree.git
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

Windows PowerShell：

```powershell
.\.venv\Scripts\python.exe -m pytest -q
uv tool run ruff check .
uv tool run ruff format --check .
```

Linux / macOS：

```bash
.venv/bin/python -m pytest -q
uv tool run ruff check .
uv tool run ruff format --check .
```

> 如果已经把 `dev` 依赖装进当前环境，也可以直接运行 `.venv\Scripts\python.exe -m ruff check .`（或 `ruff format --check .`）。

测试默认在系统临时目录创建隔离工作区（每个用例独立），不会写入仓库工作区，也不会访问网络或设备。

### 测试覆盖概览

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

## 4. 最小 CLI 冒烟

```powershell
.\.venv\Scripts\task-tree.exe --version
.\.venv\Scripts\task-tree.exe init D:\work\my-project --actor alice --project-name "My Project" --json
.\.venv\Scripts\task-tree.exe init D:\work\my-project --actor alice --json
```

Linux / macOS：

```bash
.venv/bin/task-tree --version
.venv/bin/task-tree init ~/work/my-project --actor alice --project-name "My Project" --json
.venv/bin/task-tree init ~/work/my-project --actor alice --json
```

- `init` 在目标工作区创建 `.task-tree/tree.db` 与唯一主干根节点；重复初始化同一工作区幂等返回 `already_initialized: true`，不覆盖数据。
- 省略 `--actor` 时依次读取环境变量 `TASK_TREE_ACTOR`、当前登录用户名，最后回退为 `owner`。
- `--json` 需放在 `init` 子命令之后；失败时输出 `{"ok": false, "error": {...}}` 并返回非零退出码。
- `version` 输出包版本；`--version` 输出 `task-tree <version>`。

> CLI 目前只提供 `init` 与版本查询。其他能力通过 Python 门面 `TaskTree` 使用，MCP 工具面在 M2 接入。

## 5. 在 Python 中直接使用领域内核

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

- 入口位于 [`src/task_tree/core/service.py`](../src/task_tree/core/service.py) 的 `TaskTree`；导出错误码与异常见 [`src/task_tree/errors.py`](../src/task_tree/errors.py)。
- 所有修改类调用记录事件与 actor；时间由可注入 `Clock` 产生。失败抛出 `TaskTreeError`，`code` 为稳定字符串，`details` 含字段/实体信息。
- 文档修订、产出、沉淀与事件不可改删；分支归档/恢复、全文搜索、导出与 MCP 工具面将在后续里程碑提供。

## 6. 构建与安装冒烟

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

`dist/`、`.venv/`、`.task-tree/` 与测试缓存已在 [`.gitignore`](../.gitignore) 中忽略，不应提交。

## 7. 持续集成

[`.github/workflows/ci.yml`](../.github/workflows/ci.yml) 在 `ubuntu-latest` 与 `windows-latest` 上使用 Python 3.10 与 3.14 运行：

- `python -m pytest -q`
- `python -m ruff check .`
- `python -m ruff format --check .`

本地未运行过的平台/版本不要宣称已通过；以 CI 与发布记录为准。

## 8. 文档与实现状态

- 需求与架构文档保留“草案”措辞的是产品/协议层面的设计；M1 已实装字段与错误码以本文件与源码为准，并在[架构文档第 5、6 节](architecture.md)同步更新。
- M2（`task-tree mcp`、`skills/task-tree/SKILL.md`、多宿主接入）是下一阶段，不属于当前可用能力。
