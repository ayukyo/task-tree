# 开发与测试说明

本文件记录 task-tree 当前**已实装**的开发、测试、CLI 与 MCP 用法。产品边界以 [需求文档](requirements.md) 为准，接口与数据模型以 [架构文档](architecture.md) 为准，宿主实测状态见 [兼容性记录](compat.md)。

> 当前实现进度：**`v0.75.0`** 只读 `TaskTree.leaf_list`、CLI `leaves --sort` 与 MCP `leaf_list` 的 `sort` 新增 `created_desc`：先按既有条件 AND 筛选，再把匹配叶按其自身存储的 `created_at` 降序排列，最新创建的叶先；相等创建时间保持稳定创建正序而非反转并列，不按 `updated_at`、完成时间或子树活动代替。默认 `created` 仍按创建顺序从旧到新，其他排序、筛选、字段、匹配集计数、分页与投影不变。排序值绑定续页游标；它不改写任何时间、认领租约或写路径，仍只读、**29 个 MCP 工具**、schema v3，无新表、迁移、事件或写入。 发布证据见 [v0.75.0 发布验证记录](evidence/v0.75.0-release-verification.md)。
>
> **`v0.74.0`（历史版本）** 为只读叶子队列增加创建时间半开窗筛选。
>
> **`v0.73.1`（历史版本）** 同步 CLI `leaves --include-ancestor-path` 的帮助文案并新增真实 `--help` 回归。
>
> **`v0.73.0`（历史版本）** 将 CLI `leaves --include-ancestor-path` 的人读 `path:` 行改为 UTF-8 JSON 字符串数组。
>
> **`v0.13.0`（历史版本）** 为知识搜索增加可选类型分面；`v0.12.0` 新增只读修订目录 `revisions`；`v0.11.0` 新增只读文档正文 `doc`；`v0.10.0` 新增只读节点上下文 `show`。

## 1. 环境要求

- Python **≥ 3.10**
- 领域内核只依赖 Python 标准库与内置 `sqlite3`
- MCP 适配层依赖官方 Python MCP SDK：`mcp>=2.3.0` 与 `pydantic>=2.10,<3`（当前锁文件为 `mcp 2.3.0`、`pydantic 2.14.4`）；导入 `task_tree` 内核本身不导入 MCP SDK
- 开发/测试依赖：`pytest`、`ruff`、`pyyaml`（用于解析并验证工作流契约）
- 可选：`uv`（本仓库用它创建环境、安装与构建；也支持标准 `venv` + `pip`）

当前版本直接验证过的组合包括：Windows + CPython 3.15.0 的 **436** 个非 MCP 用例（内核、CLI、并发、快照、工作队列、诊断、知识检索、节点祖先及摘要文档导航、文档阅读及不可变修订 UUID 直读、有界正文行窗口、修订有界行定位、定位邻接上下文预览、有界 Markdown ATX/单行 Setext 文档大纲及其父标题行号、章节闭区间末行与标题级别范围筛选、终态叶子派生完成时间、修订文本比较、完整产出与沉淀读取、修订目录及正序回放/有界续读、历史审计及多值/实体/时间窗、增量续读、方向回放与边界回执、终端分页续读提示、终端节点自身更新时间人读展示、叶子工作队列按需存储详情投影、叶子工作队列当前可认领筛选、终端领域错误提示、分支焦点树总览、树总览同级近期活动排序、叶子队列最近更新排序与最近终态完成排序、树总览节点级子树进度与按整棵可见子树状态筛选、叶子队列节点存储创建时间、叶子队列当前页祖先分支路径投影、叶子队列直接父分支标题与标题片段筛选、叶子队列规范化标题排序与最早更新优先排序、匹配集五态状态分面计数、叶子工作队列当前终态完成时间窗筛选、最早完成优先排序、租约到期上界筛选、当前有效认领最早到期优先排序、当前有效认领筛选、叶子工作队列按直接父分支当前标题分组排序、续页游标范围与总览上下文绑定、包元数据、SKILL 契约、文档治理契约、M3 与发布契约测试）；WSL2 Linux + CPython 3.10.12 的完整 **481** 个用例（含 MCP 与真实 stdio 协议测试；另有 CPython 3.12.15 完整套件在 `v0.67.0` 时同样 **459 passed**，本版未重跑）；Ruff 与格式检查通过。`v0.55.0` 的 424/396、`v0.50.0` 的 413/388、`v0.44.0` 的 358/379、`v0.43.0` 的 355/375、`v0.42.0` 的 353/373、`v0.41.0` 的 353/373、`v0.40.0` 的 352/372、`v0.39.0` 的 347/366、`v0.38.0` 的 344/363、`v0.34.0` 的 326/342 与更早版本的本地验证数字保留在历史证据中。Windows 本机受限沙箱不能跑异步 MCP 用例，原因见下文。真实 Cursor CLI / Codex CLI 的 `v0.1.0` 验收走的是 Windows 宿主经 `wsl.exe` 启动 WSL2 MCP Server，不是 Windows 原生 Python 进程；`v0.3.0` 发布后的 Claude Code / DSH 单会话补测与此后宿主验证沿用同一 WSL2 MCP 接入方式。

## 2. 获取代码与安装开发环境

### 方式 0：仅使用已发布版本（不克隆仓库）

`v0.75.0` 提交并打标签后可从该 Git 标签安装；当前候选尚未打标签或发布。`task-tree` 尚未发布到 PyPI，必须带 `--from "git+...@v0.75.0"`；Git 标签安装、版本与 `uvx` 路径沿用已验证的分发配置（本版见[v0.75.0 发布验证记录](evidence/v0.75.0-release-verification.md)）：

```bash
uv tool install --from "git+https://github.com/ayukyo/task-tree.git@v0.75.0" task-tree
task-tree --version
uvx --from "git+https://github.com/ayukyo/task-tree.git@v0.75.0" task-tree --version
```

若用户级 bin 目录不在 PATH，按 uv 提示运行 `uv tool update-shell` 并重开终端，或用 `uv tool dir --bin` 查看实际位置。从标签安装后，宿主 MCP 配置的 `command` 应指向该 bin 目录下的 `task-tree`/`task-tree.exe`（发布流水线验证的是安装产物的 CLI 与 stdio 协议冒烟；安装冒烟不替代宿主验收，`v0.3.0` 发布后的 Claude Code/DSH M3 单会话补测另见[兼容性记录](compat.md)）。开发贡献仍使用下面的源码安装：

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

> **跨 Windows/WSL 的工作树护栏：** 根目录 `.venv` 在同一个工作树里只能属于一个操作系统。Windows 上创建的 `.venv` 包含 `Scripts\python.exe`；同一份 NTFS 工作树经 WSL 的 `/mnt/<drive>/...` 访问时，WSL 会把 `.venv` 当作 Linux 环境路径，二者入口和二进制依赖不兼容。如果两个系统都要直接开发，Windows 独占仓库内 `.venv`，WSL 使用仓库外独立 Linux 环境（例如 `/tmp/task-tree-venv`；已有隔离环境者可继续使用），不要用仓库里的 `.venv/bin/python`。特别地，**不要在 WSL 中运行 `uv sync` 或 `uv run` 去操作仓库根目录的共享 `.venv`**：`uv` 可能因缺包或平台不符自动替换环境，把 Windows 开发环境重建成 Linux 环境。`docs/evidence/v0.9.1-release-verification.md` 记录了本机发生并恢复的此类事故；它不是产品数据损坏，但会让后续 Windows 测试或 Ruff 无法启动。隔离环境中的安装与检查只显式指定该环境（例如 `uv pip install --python /tmp/task-tree-venv/bin/python -e ".[dev]"`），不要把根目录 `.venv` 当作 Linux venv。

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

Windows 原生工作树（PowerShell）：

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m ruff format --check .
```

WSL/Linux 原生工作树或 macOS（仓库不属于 Windows 同一工作树，Bash）：

```bash
.venv/bin/python -m pytest -q
uv tool run ruff check .
uv tool run ruff format --check .
```

如果已经把 `dev` 依赖装进当前环境，也可以直接运行其中的 `python -m ruff`。若在 WSL 中访问的是 Windows 工作树，请按上一节的护栏使用仓库外的隔离 Linux 环境（例如 `/tmp/task-tree-venv/bin/python -m pytest -q` 与 `/tmp/task-tree-venv/bin/ruff check .`）；不要运行仓库根的 `uv sync`、`uv run`，也不要调用共享的 `.venv/bin/python`。

测试默认在系统临时目录创建隔离工作区（每个用例独立），不写入仓库工作区。MCP 协议测试会启动本地 asyncio 事件循环与 stdio 子进程，不访问外部网络。

### 受限 Windows 沙箱的已知限制

某些受限 Windows 沙箱禁止 loopback 连接。此时 CPython 的 `asyncio.run(asyncio.sleep(0))` 会卡在 Windows `_fallback_socketpair`，与 task-tree 代码无关；受影响的是 `tests/test_mcp.py` 中的异步/stdio 用例。遇到这种情况请在 WSL/Linux 或正常 Windows 环境运行完整测试，不要将环境卡死误判为内核失败。普通内核/CLI 测试不依赖 asyncio，可直接在 Windows 运行。

`v0.3.0` 实现提交 `fc07846` 在 WSL2 环境运行完整套件，结果为 **132 passed**（CPython 3.10.12，包含真实 stdio MCP 协议、M3 新工具、快照与发布契约测试）；同一代码在 Windows CPython 3.15.0 上排除 `tests/test_mcp.py` 后为 **123 passed**。本机受限沙箱的 `test_mcp.py` 未执行，不宣称通过；四组远端 CI 含 Windows/Linux 的完整 MCP/stdio 测试并已全部通过。`v0.1.0` / `v0.2.0` 历史结果与 CI 运行见[兼容性记录](compat.md#3-自动化协议客户端与平台记录)。

### 测试覆盖概览

截至 2027-01-02，当前测试共 **481 个用例**（`pytest` 收集口径；WSL2 完整套件 481 passed，Windows 排除 `tests/test_mcp.py` 后 436 passed）。`v0.75.0` 新增领域、CLI 与 MCP 三个用例：领域覆盖 `created_desc` 按存储创建时间降序且并列保留创建正序、默认创建正序不变、编辑不改创建排序、归档与分支/标题筛选先于排序、总额/五态计数与分页、游标绑定排序且换排序或筛选拒绝、以及读取前后事件数不变；CLI 覆盖 JSON/人读顺序、默认不变、分页与游标、筛选组合及命令前后整库字节快照不变；MCP 服务调用层覆盖 schema 枚举与说明、默认与 `created_desc` 顺序、筛选/分页/计数、游标拒绝、五张表计数及 `nodes` 行快照只读。完整 WSL 套件保留既有排序/投影与真实 MCP/stdio 回归。`v0.72.0` 新增领域、CLI 与 MCP 三个用例：领域验证嵌套与 Unicode 标题的有序路径、归档祖先、默认/显式关闭、仅当前页投影与同游标切换续页、与 `include_details` 组合、分支筛选、非法布尔值拒绝与逐表只读；CLI 验证投影 JSON、人读 `path:` 行位置、默认输出不含路径、分页与详情组合续页、归档祖先路径及逐表只读；MCP 服务调用层验证 schema 与说明、默认/显式关闭、当前页与详情组合、续页、归档与凭据不泄露。未新增改名、历史标题快照或独立 stdio 专项；完整 WSL 套件保留既有真实 MCP/stdio 回归。`v0.71.0` 当时新增领域、CLI 与 MCP 三个用例：领域与 CLI 用冻结时钟 `FakeClock` 核对新叶默认、详情及完成状态条目的 `created_at` 等于节点表存储值；领域经编辑、认领、完成和阻塞后检查原值、两叶默认顺序与该次编辑后 `updated_at` 独立，仅断言读取前后事件数不变；CLI 经编辑、认领和完成检查 JSON 原值、该次更新的时间与创建时间独立、人读 `branch:`/`created:`/`updated:` 行序、完成状态子集与逐表行数只读；MCP 用默认时钟经编辑、认领和完成检查默认、`include_details` 与完成状态条目原值及五张表行数只读。三个新增用例未新增其他字段、`total_matches`、`status_counts` 或游标/分页断言；这些契约由实现边界和既有全量回归保持。完整 WSL 套件包含既有真实 MCP/stdio 回归，本版未新增独立 stdio 专项用例。新增用例不断言续租或重开，MCP 不断言创建时间早于更新时间，避免同毫秒脆弱断言；公开写路径不改写创建时间由实现边界约束，不将未逐项执行的操作列作新增实测。`v0.70.0` 新增领域、CLI 与 MCP 三个用例：直接父分支当前标题折叠连续片段筛选、原值回显与规范化游标、严格单行输入拒绝、与其他条件 AND、显式归档、先筛选后排序计数分页与逐表只读；其中领域新增用例直接断言 `include_details` 当前页投影，CLI 新用例未开启详情，MCP 新用例虽传 `include_details=True` 但未断言投影字段，CLI 人读/JSON、MCP schema 说明同步。`v0.69.0` 新增领域、CLI 与 MCP 三个用例：领域用例覆盖直接父分支折叠值分组稳定排序、嵌套父分支不以祖父代替、叶标题不决定组序、折叠并列稳定、先按状态筛选再分组分两页读取与详情投影续读、总数与五键计数只随匹配集、游标绑定、非法排序值拒绝及逐表只读；CLI 用例先经公开认领与完成生命周期排除一个非 open 叶，覆盖默认排序、`--status open --sort parent_title --limit 2` 的两页续读、JSON 原始父标题/计数与两页游标、人读排序、无筛选默认分页、遗漏排序值的游标拒绝、argparse 非法值及表行数只读；MCP 服务调用层覆盖同样的状态筛选项下两页 `parent_title` 分组排序、总数与计数、分页与详情投影切换、游标拒绝、入口枚举校验、原父标题与凭据不泄露、表行数只读，schema 说明同步。三个新用例的排序样例只使用 BMP 字符（全角 ASCII、ASCII、中文等），不宣称验证非 BMP 码点；真实 MCP/stdio 由完整 WSL 套件既有回归保持，本版未新增专门 stdio 用例。`v0.68.0` 当时新增领域、CLI 与 MCP 用例：领域覆盖 `claimed=true/false` 的当前有效认领判定、从未认领/已释放/已到期/精确到期边界不命中、`done`/`dropped` 经公开 `leaf_finish` 释放认领后不命中、与 `unclaimed` 冲突的错误和字段、严格拒绝非布尔值、与状态/认领人/claimable/排序 AND、先筛选后排序计数分页、`include_details` 当前页与续页投影、游标绑定及逐表快照只读；CLI 覆盖 `--claimed` JSON/人读、冲突错误、分页续页、遗漏 `claimed` 游标拒绝和表行数只读；MCP 服务调用层覆盖 `claimed` 默认/false/true、`claimed_by` 组合、冲突错误、分页续页、遗漏 `claimed` 游标拒绝、凭据不泄露和表行数只读，schema 说明同步；真实 MCP/stdio 由完整 WSL 套件既有回归保持，本版未新增专门 stdio 用例。`v0.67.0` 当时新增领域、CLI 与 MCP 用例，覆盖 `lease_expires_asc` 的当前有效认领升序优先、未认领/已释放/已到期统一尾组、到期并列与尾组稳定创建顺序、真实公开生命周期完成或丢弃释放认领进入尾组、与筛选/计数/分页/游标组合、领域 `include_details` 投影切换与续页、CLI/MCP 透传与只读性；仍为 29 个 MCP 工具、schema v3。`v0.66.0` 当时新增领域、CLI 与 MCP 用例，覆盖 `lease_expires_before` 的规范化与严格上界、仅当前有效认领（未认领/活动租约/已释放/已到期边界）、与筛选/排序/计数/分页/游标组合、领域与入口校验和透传；仍为 29 个 MCP 工具、schema v3。`v0.65.0` 当时扩展现有领域、CLI 与 MCP 用例，覆盖 `closed_asc` 的最早完成优先、无完成时间叶尾组、同值与尾组稳定创建顺序、`done`/`dropped`、与筛选/计数/分页/游标组合、领域/入口枚举严格校验、CLI JSON/人读与 MCP 服务调用层透传，以及既有真实 stdio 回归；总用例数不变。`v0.64.0` 当时的三项用例覆盖：CLI 人读/JSON 的完成时间窗、空窗与非法边界；领域层当前 `closed_at` 的稳定性、筛选/排序/计数/分页和游标边界；以及 MCP 服务调用层的参数/结果透传（真实 stdio 仍由既有握手与工具调用用例整体回归，未另加专门的完成时间窗 stdio 用例）。`v0.63.0` 在领域、CLI 与 MCP 服务调用层新增三个回归用例：`test_leaf_list_status_counts_cover_filtered_matches_across_views`、`test_leaves_status_counts_json_human_filters_and_read_only` 与 `test_leaf_list_status_counts_through_mcp`。覆盖顶层 `status_counts` 五键固定顺序与零值保留、混合状态且计数值等于整组匹配而非当前页、状态/多状态/认领人/无有效认领/可认领/分支/标题/更新时间/归档等过滤以及 `limit`、排序、分页与 `include_details` 不改变同一匹配集计数、与 `total_matches` 同口径、空匹配五零、读模型与 CRUD 默认返回/条目不变、只读快照无写入，以及 CLI JSON/人读和 MCP 服务调用层透传。完整 WSL 套件同时验证既有真实 MCP/stdio 全量回归；本版在既有真实 stdio 用例中补充工具说明、默认/显式关闭/启用详情与续页响应的 `status_counts` 断言。`v0.62.0` 在领域、CLI 与 MCP 服务调用层新增四个回归用例，覆盖 `claimable=true` 只保留当前未归档且有效状态为 `open` 的叶、与 `unclaimed` 的区别、与状态/认领人/标题/更新时间/归档等条件 AND、在排序与分页前生效且不改计数预算、显式归档仍排除、游标绑定及切换值或旧游标拒绝、领域严格布尔校验、默认省略和保留原始输出，以及 CLI JSON/人读和 MCP 透传；真实 MCP/stdio 场景由完整 WSL 套件中的既有回归保持，本版未单独新增 `claimable` 的 stdio 断言。`v0.61.0` 新增领域、CLI、MCP 服务调用层与真实 MCP/stdio 四个用例，覆盖默认省略详情、启用后原样返回当前页 brief 与完成标准、空 brief 与 `null` 标准的区别、空白/多行内容不裁剪、筛选排序分页预算与总数不变、续页切换选项仍沿用同一游标、领域严格布尔校验、CLI 人读仅显示非空区块及严格 JSON，以及真实 MCP/stdio 子进程的详情、分页与选项切换；`v0.60.0` 新增终端 `show --show-updated` 的人读回归，核对默认/JSON 不变、活动认领/阻塞/终态/普通与显式归档节点的时间来源和行位置、子节点第二页与游标、来源陈旧标记、完整导出快照不变，只读不改库；既有真实 MCP/stdio 由全套回归保持，该版未单独新增对应断言；`v0.59.0` 保持总览活动行覆盖。`v0.56.0` 发布时本地回归为 **428 个用例**（WSL2 完整套件 428 passed，Windows 排除 `tests/test_mcp.py` 后 399 passed）。`v0.56.0` 新增领域/CLI/MCP 服务调用层覆盖，验证叶子队列最早更新优先排序、时间并列的创建顺序、认领或完成后的叶按自身 `updated_at` 参与排序且读取不改写时间、与分支/单状态/无有效认领/标题片段过滤组合、按最早更新分页与游标以及 CLI JSON/人读行为；其余既有筛选、排序和完整 Linux 套件中的既有真实 MCP/stdio 场景由全套回归保持，本轮未单独新增 `updated_asc` 的 stdio 断言。发布后领域回归另补无有效认领的 `expires_at == now` 精确边界及归档组合：当前时刻等于到期时刻即不再算有效租约，过期记录随归档叶只在显式包含归档时可见，读取不改写事件。2026-12-22 的文档索引维护新增一个契约用例，检查建议阅读顺序编号连续、文档清单逐一覆盖全部证据且不重复、当前发布记录入口存在，以及五份参考文档的索引状态包含当前版本；它不改变运行时行为。`v0.55.0` 的 424/396、`v0.54.0` 的 421/394、`v0.53.0` 的 418/392、`v0.52.0` 的 414/389 与更早版本的本地验证数字保留在历史证据中。Windows 本机受限沙箱不能跑异步 MCP 用例，原因见下文。

| 文件 | 关注点 |
| --- | --- |
| `tests/test_workspace.py` | 初始化幂等、主干、事件、重开持久化、v1→v2 迁移、参数校验、过高 schema 拒绝打开 |
| `tests/test_package_metadata.py` | PEP 639 SPDX 许可证表达式、显式许可证文件、Hatchling 版本下限与仓库许可证文本 |
| `tests/test_tree.py` | 分支/叶子创建与编辑 CAS、阻塞/解除/重开、列表分页/裁剪、升格、输入边界；`v0.49.0` 的树总览节点级五键进度汇总覆盖叶自身、混合有效状态、嵌套与深度外后代、归档继承/显式纳入、焦点/分页/排序只读；`v0.50.0` 增加整棵可见子树白名单筛选、规范化顺序、非法输入、未匹配分支/后代剔除、先筛选后深度与分页、顶层旧计数与节点完整子树汇总及只读 |
| `tests/test_documents.py` | 文档创建、修订 CAS、历史读取、修订 UUID 直读及选择器互斥/错配/归档/只读边界、摘要唯一约束、角色与来源校验 |
| `tests/test_claims.py` | 认领、租约边界、续租/释放/完成/放弃、过期接手、fence 失效矩阵 |
| `tests/test_outputs_sediments.py` | 交付产出、沉淀来源校验、权限/状态门禁、升格后的来源保持 |
| `tests/test_invariants.py` | 追加写事件、不可变表触发器、失败 CAS 不破坏状态 |
| `tests/test_concurrency.py` | 真实多进程抢同一叶子恰好一个成功、不同叶子并行、持锁进程被杀后的接手与 WAL 单写入者 |
| `tests/test_cli.py` | `task-tree init/version/export/import` 人类与 JSON 输出、退出码、actor 注入、标准输入/标准输出与原子文件写出 |
| `tests/test_doctor.py` | 只读工作区诊断：健康库、空目录/缺失数据库、未初始化、旧/无/过高 schema、损坏库、完整性与项目异常、只读不初始化不迁移且不改变业务数据、CLI 人类/JSON 输出 |
| `tests/test_cli_leaves.py` | CLI `leaves` 终端工作队列：复用 `leaf_list` 的状态/认领人/分支/归档过滤、可选 `sort` 与稳定分页、有限人读输出与截断提示、单对象 JSON 与错误信封、缺库不初始化、只读不改业务数据 |
| `tests/test_cli_overview.py` | CLI `overview` 终端只读树总览：按真实父子关系缩进、归档/休眠/活动认领/阻塞标记、复用 `tree_overview` 的有界结果与截断原因、`v0.49.0` 的节点级子树进度人读/JSON 一致性及隐藏深度仍展示汇总、游标分页与 v0.31.0 渲染上下文绑定、环境变量路径、单对象 JSON 与错误信封、缺库不初始化、只读不改业务数据；`v0.50.0` 的重复 `--leaf-status`、逗号不拆分、规范化回显、过滤后 JSON/人读/错误信封与游标绑定 |
| `tests/test_cli_search.py` | CLI `search` 终端只读知识检索：节点/文档/产出/沉淀四类命中与所属节点、Unicode 大小写不敏感、归档默认隐藏与显式包含、类型与分支范围过滤、稳定分页与截断提示、单对象 JSON/有限人读输出与错误信封、空/缺/超长查询与参数校验、缺库不初始化、只读不改业务数据 |
| `tests/test_cli_show.py` | CLI `show` 终端只读节点上下文：主干/叶子字段与文档元数据、活动认领仅显示 actor 与到期时间、归档默认隐藏与 `--include-archived` 显式包含、四节上限与游标及人读/JSON 输出、环境变量路径、缺库不初始化、错误信封与只读不改业务数据 |
| `tests/test_closed_at.py` | 终态叶子派生完成时间：`leaf_list` 每项和 `node_get` 顶层仅当前 `done`/`dropped` 非空，与回执一致且为 UTC `Z` 时间；非终态、重开与升格为空，再次完成取新值，归档后显式回读保持；不泄漏凭据/备注、读取不增事件、不改变字段与归档行为 |
| `tests/test_cli_closed_at.py` | CLI `leaves`/`show` 完成时间：终态人读显示派生时间、非终态不显示、JSON 透传可空值及只读契约；重开与再次完成由领域回归覆盖 |
| `tests/test_cli_error_hints.py` | CLI 领域错误呈现：可重复枚举选项（`leaves --status`/`search --type`）误填逗号时的人读与 JSON 可操作 hint、原错误码/消息/details 保留、自由文本标签排除，以及通用参数校验不被误分类 |
| `tests/test_cli_doc.py` | CLI `doc`/`revision` 终端只读文档正文：最新与指定历史修订、按不可变修订 UUID 单读或双 ID 校验、完整正文/元数据/SHA-256/可选备注、归档默认拒绝与 `--include-archived` 显式包含、未知文档/修订或非法 ID/错配/修订号错误信封、环境变量路径、缺库不初始化与只读不改业务数据 |
| `tests/test_cli_diff.py` | CLI `diff` 终端只读修订文本比较：必填修订参数、定向/反向/相同/同文异号、上下文与 `max_lines` 截断计数、人读与单对象 JSON、缺库和参数错误信封且不初始化、只读不改业务数据 |
| `tests/test_mcp.py` | 29 个工具的注册与 schema（含搜索、归档/恢复、叶子工作队列、修订目录、脱敏审计时间线、修订文本差异、正文行窗口、有界行定位及其邻接上下文预览、有界只读 Markdown ATX 文档大纲）、逐工具的只读/幂等/破坏性注解映射与关键说明、工作区与 actor 解析、临时身份、结构化成功/失败信封、未知工具与非法参数、敏感凭证不泄漏、真实 stdio 子进程握手/调用/关闭、跨工具闭环，以及新工具经 MCP 的成功/失败路径；`v0.49.0` 通过 MCP 服务调用层核对总览节点级子树汇总（含截断时隐藏后代仍归入分支）；`v0.50.0` 核对 `leaf_statuses` 输入 schema、真实服务调用与续页绑定；`v0.51.0` 核对叶队列条目的 `parent_title` 随状态、范围和分页返回并与其他分支隔离 |
| `tests/test_leaf_list.py` | `leaf_list` 的有效状态/认领读取时派生、actor 精确过滤、分支自身与后代范围、AND 过滤、默认创建顺序与 `sort=updated` 按叶自身更新时间降序/稳定并列、`v0.48.0` 的 `sort=closed` 按当前终态叶完成时间降序/空值后置/创建顺序稳定并列/重开不参与、`v0.47.0` 续读游标绑定排序及旧游标拒绝、跨不同父与混合状态、`v0.51.0` 直接父分支当前标题 `parent_title`、只读不重算与分页、归档默认隐藏与显式包含、错误码与凭据不泄漏 |
| `tests/test_cursor_binding.py` | `v0.31.0` 树总览游标绑定焦点或全项目模式及深度、归档、休眠选项，改上下文、跨入口与旧格式拒绝；并保留 `v0.30.0` 叶子队列、检索、节点四节的查询范围绑定、等价参数和只读快照。`limit` 不属于绑定上下文。 |
| `tests/test_docs_contract.py` | `AGENTS.md`、README、docs 入口的当前稳定版与本包版本一致；登记的 MCP 工具数与 `_register_tools` 实际注册的 `@server.tool(name=...)` 数量一致且无重复；架构与开发说明的 `event_list` 当前签名含时间窗与增量下界参数；发布收尾的共享主干摘要保鲜约定存在于 AGENTS、CONTRIBUTING、开发说明与开发计划，AGENTS 明示 `doc_revise`、`base_revision`、保留旧修订与不回改发布标签；不导入 MCP SDK，不锁历史发布测试计数或细节。 |
| `tests/test_m3_features.py` | 搜索的中文/Unicode 命中、类型、分支子树范围（含直属和更深后代、不含兄弟）、有界片段、归档过滤与分页；归档隐藏/恢复边界、有效认领拒绝与事务回滚；休眠阈值与全子树活动汇总；来源更新提示；幂等重放/冲突/并发重试/失败不占键/凭据失效后的重放/记录不可改删；v2→v3 向前迁移与 v3 新高版本拒绝 |
| `tests/test_snapshot.py` | JSON 导出摘要与重复导出一致性、全套数据与历史恢复（含活动认领凭证、fence 延续、升格来源、归档状态、旧修订/事件/幂等记录）、恢复后归档边界（归档叶子认领返回 `NOT_CLAIMABLE`、归档父分支下新增叶子返回 `ARCHIVED`）、篡改与非法快照拒绝且不污染目标、非覆盖已有工作区与 CLI 文件写出原子性 |
| `tests/test_release_contract.py` | 发布/CI 工作流静态契约：第三方 `uses` 固定完整 commit SHA；CI 保留 Ubuntu/Windows × Python 3.10/3.14 与既定测试、Ruff 步骤；发布工作流保留标签/手动触发、只读默认权限、构建与干净环境/`uvx` 冒烟步骤、构建产物上传、受仓库变量保护的 OIDC 发布 job、最小权限且无密码/长期令牌 |
| `tests/test_skill.py` | `SKILL.md` frontmatter、10000 字节体量预算、相对参考链接、工具参考覆盖全部暴露工具、恢复参考覆盖关键错误码与凭证保密提示，并锁定 `SKILL.md`/工具参考说明只读 CLI `overview`、`leaves`、`search`、`show`、`doc`、`diff`、`revision`、`revisions`、`history` 的命令、参数、JSON 信封与不写边界，含 `history` 的 UTC 时间窗契约 |

## 4. CLI 用法

Windows PowerShell：

```powershell
.\.venv\Scripts\task-tree.exe --version
.\.venv\Scripts\task-tree.exe init D:\work\my-project --actor alice --project-name "My Project" --json
.\.venv\Scripts\task-tree.exe mcp --workspace D:\work\my-project --actor alice
.\.venv\Scripts\task-tree.exe export D:\work\my-project -o D:\work\tree.json
.\.venv\Scripts\task-tree.exe export D:\work\my-project --format markdown -o D:\work\review.md
.\.venv\Scripts\task-tree.exe import D:\work\tree.json D:\work\restored --actor alice --json
.\.venv\Scripts\task-tree.exe doctor D:\work\my-project
.\.venv\Scripts\task-tree.exe doctor D:\work\my-project --json
.\.venv\Scripts\task-tree.exe overview D:\work\my-project --max-depth 2
.\.venv\Scripts\task-tree.exe overview D:\work\my-project --json
.\.venv\Scripts\task-tree.exe leaves D:\work\my-project --status in_progress --limit 5
.\.venv\Scripts\task-tree.exe leaves D:\work\my-project --json
.\.venv\Scripts\task-tree.exe search "发布" D:\work\my-project --limit 10
.\.venv\Scripts\task-tree.exe search "发布" D:\work\my-project --type document --type output --include-archived --json
.\.venv\Scripts\task-tree.exe show <node-id> D:\work\my-project --json
.\.venv\Scripts\task-tree.exe diff <document-id> D:\work\my-project --from-revision 1 --to-revision 2 --json
```

Linux / macOS：

```bash
.venv/bin/task-tree --version
.venv/bin/task-tree init ~/work/my-project --actor alice --project-name "My Project" --json
.venv/bin/task-tree mcp --workspace ~/work/my-project --actor alice
.venv/bin/task-tree export ~/work/my-project -o ~/work/tree.json
.venv/bin/task-tree export ~/work/my-project --format markdown -o ~/work/review.md
.venv/bin/task-tree import ~/work/tree.json ~/work/restored --actor alice --json
.venv/bin/task-tree doctor ~/work/my-project --json
.venv/bin/task-tree overview ~/work/my-project --max-depth 2
.venv/bin/task-tree overview ~/work/my-project --json
.venv/bin/task-tree leaves ~/work/my-project --status in_progress --limit 5
.venv/bin/task-tree leaves ~/work/my-project --json
.venv/bin/task-tree search "发布" ~/work/my-project --limit 10
.venv/bin/task-tree search "发布" ~/work/my-project --type document --type output --include-archived --json
.venv/bin/task-tree show <node-id> ~/work/my-project --json
.venv/bin/task-tree doc <document-id> ~/work/my-project --revision 1
.venv/bin/task-tree doc <document-id> ~/work/my-project --json
.venv/bin/task-tree revision <revision-id> ~/work/my-project --json
.venv/bin/task-tree diff <document-id> ~/work/my-project --from-revision 1 --to-revision 2
```

- `init` 在目标工作区创建 `.task-tree/tree.db` 与唯一主干根节点；重复初始化同一工作区幂等返回 `already_initialized: true`，不覆盖数据。省略 `--actor` 时依次读取 `TASK_TREE_ACTOR`、当前登录用户名，最后回退为 `owner`。`--json` 需放在 `init` 子命令之后；失败时输出 `{"ok": false, "error": {...}}` 并返回非零退出码。
- `mcp` 在 **stdio** 上运行 MCP Server，正常时不向终端输出交互提示，由宿主进程通过 JSON-RPC 驱动；请勿在普通终端交互运行。`--workspace` 省略时依次读取 `TASK_TREE_WORKSPACE`、当前目录；`--actor` 省略时读取 `TASK_TREE_ACTOR`，仍没有则生成进程内稳定的临时标签 `agent-<6 位十六进制>`。临时身份会写入每条结果的 `meta`，并标记 `temporary_actor: true`；连接临时身份认领的任务前应告知用户该标签，需要跨会话可识别时请配置稳定 actor。
- `mcp` 不自动初始化工作区；数据库不存在时工具调用返回结构化 `NOT_FOUND` 并提示先运行 `task-tree init`。无效的 actor/空白 workspace 在启动阶段以退出码 2 报 `INVALID_ARGUMENT`；正常媒体输入、工具参数错误、领域错误通过工具结果返回，由宿主显示。
- `version` 输出包版本；`--version` 输出 `task-tree <version>`。
- `export [path] [--format json|markdown] [-o FILE]` 从同一读事务导出一个工作区；默认 `--format json`、`-o -` 写标准输出。`--format markdown` 只输出供人审阅的有损视图，**不可导入**。写文件时先在目标目录创建临时文件再原子替换，失败不留下半成品；工作区不存在时返回 `NOT_FOUND`。JSON 含完整历史与活动认领的 `claim_id`/`fence` 等敏感信息，按敏感文件保管，不要贴入聊天、日志或公开仓库。
- `import SNAPSHOT [path] [--actor 标签] [--json]` 只恢复到全新/空工作区；`SNAPSHOT` 可为文件或 `-`（标准输入）。校验通过后先在目标目录构建临时数据库并恢复全部表，再原子发布为 `.task-tree/tree.db`；已有工作区（哪怕数据库不是合法 SQLite）返回 `PROJECT_EXISTS`，不覆盖、不合并，失败不留下临时文件或半初始化的 `.task-tree/`。`--actor` 省略时与 `init` 相同（环境变量、登录用户、`owner`），仅记为导入操作者，不替换快照中的历史归属。JSON 输出含 `project`、`schema_version`、`format_version`、`digest` 与 `counts`。
- 快照信封为 `task-tree-snapshot` v1，摘要为去掉 `integrity` 字段后规范化 JSON 的 SHA-256，用于发现损坏/非预期改动而非身份认证或加密。当前没有远端合并、在线同步或实时热备份；备份语义与格式细节见[架构设计](architecture.md#68-快照导出导入与恢复m3-开发版已实装仅-cli--python)。
- `doctor [path] [--json]` 只读检查**已有**工作区，`path` 省略时依次用 `TASK_TREE_WORKSPACE` 或当前目录；不创建目录/数据库、不初始化、不迁移、不修复、不写任务或认领。输出 `checks`（`workspace/database/schema/integrity/foreign_keys/project`）、`summary`、节点计数、`status` 与 `ok`；旧 schema 是 warning，高于支持版本或无 schema 是 error。健康或仅有 warning 退出 0，存在 error 退出 1，参数错误退出 2。活动 WAL 下只读连接可能更新 SQLite 共享内存边车，但任务库内容不变；它不是 MCP 工具，具体语义见[架构设计](architecture.md#610-只读工作区诊断v060仅-cli)。
- `overview [path] [--max-depth N] [--limit N] [--cursor CURSOR] [--include-archived] [--dormant-after-days DAYS] [--leaf-status STATUS] [--json]` 是 `tree_overview` 的终端只读树总览，`path` 省略时读取 `TASK_TREE_WORKSPACE` 再回退当前目录；默认主干深度 0、`--max-depth` 默认 2（1–10）、`--limit` 默认 100（1–500）、`--dormant-after-days` 默认 30（1–3650）。人读输出显示版本、项目/schema、已显示/可见节点数、过滤条件、叶子状态计数；`--leaf-status` 可重复，每次仅取一个精确状态且不拆分逗号，激活时显示规范化 `Filters: leaf_statuses=...`，省略保持旧视图，并按真实 `parent_id` 缩进显示节点类型、状态或子节点数、归档/休眠、活动认领人/到期时间、截断原因与下一页游标；分支标签还显示整棵可见子树的非零叶状态汇总（如 `leaves: open=1, in_progress=1`，无叶为 `leaves: none`），叶行不重复；父节点不在当前页时子节点作为独立根显示，不虚构关系。`--json` 返回 `command="overview"`、`version`、`workspace`，并透传 `project`、`schema_version`、`nodes`、`total_visible_nodes`、`max_depth`、`limit`、`include_archived`、`dormant_after_days`、`sort`、`leaf_statuses`、`leaf_status_counts`、`truncated`、`truncated_reasons`、`next_cursor`；每个节点另含完整五键 `subtree_leaf_status_counts`（包括页内叶与因深度/分页未返回的后代），顶层 `leaf_status_counts` 仍只统计本次深度内可见叶；错误返回 `{"ok":false,"error":{...}}` 与退出码 1。它只查询，不认领、不续租、不写任务或事件，输出不含 `claim_id`/fence；缺库返回 `NOT_FOUND` 而不初始化，已有库仍执行正常迁移检查（不是 `doctor` 式只读连接）。它是 CLI-only 视图，当时 MCP 工具面为 21 个（`v0.27.0` 起为 22 个），具体语义见[架构设计](architecture.md#612-终端只读树总览v080仅-cli)。
- `leaves [path] [--status STATUS] [--claimed-by ACTOR] [--branch NODE_ID] [--include-archived] [--limit N] [--cursor CURSOR] [--sort {created,updated,updated_asc,title,closed}] [--json]` 是 `leaf_list` 的终端工作队列视图，`path` 省略时读取 `TASK_TREE_WORKSPACE` 再回退当前目录；筛选条件按 AND 组合，默认隐藏归档子树，`--limit` 默认 50、范围 1–200，`--sort` 默认 `created` 保持创建顺序，`updated` 在筛选后分页前按叶自身更新时间降序并稳定保留并列的创建顺序，`updated_asc` 使用同一叶自身 `updated_at` 升序、时间并列保留创建顺序，只作久未更新优先的浏览顺序，不筛选状态或有效认领、不判断阻塞或是否可接手；`title` 在全部过滤后按叶自身标题经 NFKC→casefold→NFKC 折叠的 Unicode 码点稳定升序，折叠等价并列保留创建顺序，不用 locale、拼音或数字自然序，不按分支分组或父分支标题排序；`closed` 把当前已关闭叶按 `closed_at` 降序置前，无 `closed_at` 的项排在后面并保留创建顺序。结果都返回稳定 `next cursor`（续读须保留排序）。人读输出为有限行摘要（版本、项目与 schema、筛选条件及非默认排序、已显示/匹配总数、叶子 ID/有效状态/归档标记/当前认领与到期时间/标题/阻塞原因），截断时提示下一页；`--json` 返回 `command="leaves"`、`version`、`workspace`、`project`、`schema_version`、`leaves`、`total_matches`、`limit`、`filters`、`sort`、`truncated`、`next_cursor`，参数或领域错误返回 `{"ok":false,"error":{...}}` 与退出码 1。它只查询，不认领、不续租、不写产出或事件，也不提供认领/完成参数；打开已有库时正常做迁移检查，目录或数据库缺失返回 `NOT_FOUND` 而不初始化，输出不包含 `claim_id`/`fence`。它是 CLI-only 视图，不是新的 MCP 工具，具体语义见[架构设计](architecture.md#611-终端工作队列视图v070仅-cli)。
- `search "<query>" [path] [--type TYPE]... [--limit N] [--cursor CURSOR] [--include-archived] [--json]` 是领域 `TaskTree.search` 的终端只读检索视图，`path` 省略时读取 `TASK_TREE_WORKSPACE` 再回退当前目录。查询必须非空且最多 200 字符，按 Unicode 大小写不敏感匹配节点、文档、产出与沉淀，不区分大小写重复实现匹配规则；默认隐藏归档子树与归档内容，`--include-archived` 显式包含。可重复 `--type` 仅接受 `node`、`document`、`output`、`sediment`，交给领域去重并按固定顺序规范化；空值、未知值或错误类型返回统一 JSON 错误信封（`INVALID_ARGUMENT`）。类型过滤在分页切片前执行，`total_matches`、`truncated` 与 `next_cursor` 只针对所选类型；省略类型仍为四类全选。`--limit` 默认 20、范围 1–50，按更新先后排序并返回稳定游标；`--json` 返回 `command="search"`、`version`、`workspace` 与领域 `query`、`types`、`items`、`total_matches`、`limit`、`include_archived`、`truncated`、`next_cursor`，错误返回 `{"ok":false,"error":{...}}` 与退出码 1。人读输出默认保持旧格式，有类型或归档过滤时显示 `Filters`；显示版本、查询、命中数/上限与每条命中的类型、节点/修订或来源、有限摘要；截断时显示下一页游标。它只查询，不认领、不续租、不写任务或事件，输出不含认领凭据，也不替代 `doc_get` 阅读全文；缺库返回 `NOT_FOUND` 而不初始化，已有库仍执行正常迁移检查（不是 `doctor` 式只读连接）。它是 CLI-only 视图，不是新的 MCP 工具，具体语义见[架构设计](architecture.md#613-终端只读知识检索v090仅-cli)。
- `diff <document_id> [path] --from-revision N --to-revision N [--context N] [--max-lines N] [--include-archived] [--json]` 是领域 `TaskTree.doc_diff` 的终端只读文本比较入口，同时有第 24 个只读 MCP 工具 `doc_diff`。两个修订号各至少为 1 且不要求递增，`--context` 默认 3、范围 0–20，`--max-lines` 默认 80、范围 1–500；只截断差异行页并保留完整 `total_lines`。`--json` 返回 `command="diff"`、`version`、`workspace` 及领域结果；人读显示方向、逐行差异、返回/省略行数或截断提示。缺库、未知修订、归档默认拒绝和越界参数走结构化错误，参数错误即使带 `--json` 也不初始化缺失工作区。它是逐行文本比较，不是语义评审、合并或回滚，不写修订或事件；详见[架构设计](architecture.md#639-v0350-文档修订只读文本差异)。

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

已实测的 Windows 宿主 + WSL2 接入形态：Cursor CLI `2026.11.22-e9042b2`、Codex CLI `0.167.0-alpha.3.2`（`v0.1.0`），以及 `v0.3.0` 发布后补测的 Claude Code `2.1.351`、DSH `0.3.0-rc.1`。宿主在 Windows 上启动 `wsl.exe`，由 WSL2 中的 Python 解释器执行 `-m task_tree mcp --workspace /mnt/d/... --actor ...`。Cursor 的项目级配置模板、Codex 的命令行 `-c mcp_servers.task-tree.command/args` 等价结构，以及补测时实测的 Claude Code `--strict-mcp-config --mcp-config`、DSH 隔离 `--patch` 插件配置形状都在[兼容性记录](compat.md#已验证的启动结构)及[v0.3.0 M3 真实宿主补测证据](evidence/v0.3.0-m3-host-retest.md)中；Codex 没有单独验证写入用户配置文件后的加载，补测也没有覆盖 Windows 原生 Python 或其它宿主。不要把配置示例当作其它宿主或 Windows 原生进程已经验证的证据。

SKILL 位于 [`skills/task-tree/`](../skills/task-tree/SKILL.md)，包含 `SKILL.md` 与 `references/tools.md`、`references/recovery.md`。将整个目录复制或链接到宿主的技能发现位置，或让 Agent 直接读取它；不同宿主的目录、字段与启用步骤不同。真实验收中完整目录分别放到工作区的 `.cursor/skills/task-tree/`（Cursor）、`.agents/skills/task-tree/`（Codex）、`.claude/skills/task-tree/`（Claude Code）与 `.dsh/skills/task-tree/`（DSH）后被会话加载；实际验证状态与边界统一记录在 [兼容性记录](compat.md)，Claude Code 与 DSH 的证据见[v0.3.0 M3 真实宿主补测证据](evidence/v0.3.0-m3-host-retest.md)。

### 稳定版本全局安装（维护者本机已验证）

需要让每个项目会话都能直接使用 task-tree 时，把**已带稳定标签**的版本安装为用户级环境，而不是指向开发工作树：

1. 确认该标签对应已通过自动化、有发布证据且版本号清晰的里程碑；工作树、候选标签和临时构建产物不替换稳定安装。
2. 从标签导出完整技能目录，例如 `git archive --format=zip v0.11.0 skills/task-tree`，解压后把整个 `skills/task-tree` 放到宿主的用户级技能目录。本机实测位置是 Claude Code 的 `~/.claude/skills/task-tree` 与 Codex 的 `~/.agents/skills/task-tree`；只复制 `SKILL.md` 会丢失工具与恢复参考。
3. 用该版本的安装产物常驻安装 CLI/MCP，推荐 `uv tool install --from "git+https://github.com/ayukyo/task-tree.git@v0.16.2" task-tree`；若网络不允许直连而本地已有同版本发布产物，可从标签干净导出后构建或使用已核对的产物，但必须核对版本、来源与 README/发布证据中的摘要。确认 `task-tree --version` 与标签一致。
4. 用宿主自己的 CLI 添加**用户级** stdio MCP。Windows 宿主可指向 `wsl.exe` 与 WSL2 中持久安装的可执行文件；不要传 `--workspace`，让各项目会话读取宿主当前工作目录所属的 `.task-tree/tree.db`，并用不同 actor 区分宿主。
5. 分别从真实项目目录启动 Claude Code 与 Codex，调用只读 `tree_overview`（`{}`）、`leaf_list`（如 `{"status":"in_progress","limit":5}`）、`search`（如 `{"query":"发布","limit":3}`）或 `show`（如 `{"node_id":"trunk"}`），核对返回的版本、项目、节点数量与叶子/检索/节点上下文摘要。该核对只证明安装、连接和读取；写路径、并发及跨会话能力仍按兼容性记录单独验收。
6. 发布收尾还要核对真实任务树的共享主干摘要：先用 `task-tree doc <document_id> [path]` 与 `task-tree revisions <document_id> [path]` 查最新正文、历史与版本事实；若摘要仍把旧稳定版当现状，不要直接改库或覆盖旧修订。获授权维护者以刚读到的 `base_revision` 调用 `TaskTree.doc_revise` 写入新修订，遇到并发冲突应重新读取后合并事实再试；随后用只读 `doc` 分别读取最新与旧修订、用 `revisions` 核对顺序与元数据，并在当轮证据记录旧/新修订号、SHA-256 与真实读取结果。`doc`/`revisions` 自身不写库；`doc_revise` 是有意写入，不能用“读取前后 DB 哈希不变”描述它。这里只保鲜任务树资料，不升版本、不重装宿主或改写已发布标签。

2026-12-18 的 `v0.8.0` / `v0.9.0` 全局安装经验：每个版本都从 annotated tag 干净导出并构建 wheel；`v0.8.0` 在 WSL2 安装并同步到 Claude Code/Codex 后，两宿主真实只读 `tree_overview` 成功；`v0.9.0` 更新到相同两个用户级入口并验证 `search` 返回 `meta.version=0.9.0` 与实际命中。一次安装只证明该标签的落位、发现、连接与当轮只读读取，不证明自动触发、写路径或并发；每个版本的产物摘要、技能哈希、调用记录与边界见[v0.8.0 发布验证记录](evidence/v0.8.0-release-verification.md)和[v0.9.0 发布验证记录](evidence/v0.9.0-release-verification.md)。更早的 `v0.5.0` 安装记录仍见[v0.5.0 发布验证记录](evidence/v0.5.0-release-verification.md)。

`v0.9.1` 的补丁虽只涉及技能示例版本，仍按同一契约从标签构建、隔离安装并把完整技能同步到两宿主：两宿主真实读取到参考中的 `0.9.1` 示例，同时各自通过 MCP `tree_overview` 得到运行时 `meta.version=0.9.1`。若是为了修参考示例而只更新技能、不更新全局 CLI，两个版本会继续不一致；因此文档示例与安装的运行时必须作为一次发布一起核对。证据见[v0.9.1 发布验证记录](evidence/v0.9.1-release-verification.md)。

2026-12-18 已把本机全局宿主从 `v0.3.0` 同步到稳定 `task-tree 0.4.1`：从 annotated tag 干净导出后重新构建 wheel（摘要不同于发布前工作树产物），`uv tool install --force` 安装 29 个包并确认 `/home/orbbec/.local/bin/task-tree --version` 为 `task-tree 0.4.1`；Claude Code 与 Codex 两处全局技能目录替换为该标签归档的三个文件，既有用户级 MCP 注册保持指向 WSL2 入口。Claude Code `2.1.330` 与 Codex CLI `0.178.0-alpha.5` 最终各一次真实只读 `tree_overview` 均返回同一项目 `eb7b6e23-807e-49e0-a961-a2f8f44e7ac8`、7 个可见节点与 `meta.version=0.4.1`；Codex 首次因传入不支持的 `project_root` 失败，未计通过，新会话以 `{}` 重试成功。产物/技能摘要、日志、失败与边界见[v0.4.1 全局宿主安装验证](evidence/v0.4.1-global-host-install.md)。这次只验证标签安装、连接与只读读取，没有测试全局技能自动触发、写路径或并发；`v0.4.0` 的历史安装记录仍见[v0.4.0 全局宿主安装验证](evidence/v0.4.0-global-host-install.md)。

2026-12-18 此前已把本机全局宿主从 `v0.3.0` 同步到稳定 `task-tree 0.4.0`：从 annotated tag 干净导出并构建 wheel，`uv tool install --force` 安装到 WSL2，Claude Code 与 Codex 两处全局技能目录同步为标签中的三个文件，既有用户级 MCP 注册保持指向该 WSL2 入口。实测 Claude Code `2.1.346` 与 Codex CLI `0.177.4` 各一次只读 `tree_overview` 均返回同一真实项目、5 个可见节点与 `meta.version=0.4.0`。产物/技能摘要、调用、边界与“每个稳定里程碑再同步”的约定见[v0.4.0 全局宿主安装验证](evidence/v0.4.0-global-host-install.md)；这次没有测试全局技能自动触发、写路径或并发。`v0.3.0` 的历史安装记录仍见[v0.3.0 全局宿主安装验证](evidence/v0.3.0-global-host-install.md)。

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

发布流水线使用同一命令链：先完整测试与 Ruff，再 `uv build --out-dir dist`，将 wheel 安装进全新虚拟环境，并以 [`scripts/smoke_installed.py`](../scripts/smoke_installed.py) 验证版本、`init --json` 与真实 MCP stdio 闭环；随后用独立缓存创建 `uvx --from <wheel>` 包装入口重跑冒烟。本地 Linux / WSL 可复现：

```powershell
uv build --out-dir dist
uv venv C:\Temp\task-tree-clean
uv pip install --python C:\Temp\task-tree-clean\Scripts\python.exe dist\*.whl
C:\Temp\task-tree-clean\Scripts\task-tree.exe --version
C:\Temp\task-tree-clean\Scripts\python.exe scripts\smoke_installed.py --task-tree C:\Temp\task-tree-clean\Scripts\task-tree.exe --expected-version 0.3.0
```

Linux / macOS：

```bash
uv build --out-dir dist
uv venv /tmp/task-tree-clean
uv pip install --python /tmp/task-tree-clean/bin/python dist/task_tree-*.whl
/tmp/task-tree-clean/bin/task-tree --version
/tmp/task-tree-clean/bin/python scripts/smoke_installed.py --task-tree /tmp/task-tree-clean/bin/task-tree --expected-version 0.3.0
```

免克隆运行与常驻安装（已实测）：

```bash
uvx --from "git+https://github.com/ayukyo/task-tree.git@v0.3.0" task-tree --version
uv tool install --from "git+https://github.com/ayukyo/task-tree.git@v0.3.0" task-tree
```

安装 wheel 会从包索引拉取 MCP 依赖（`mcp`、`pydantic` 及其传递依赖）。`dist/`、`.venv/`、`.task-tree/` 与测试缓存已在 [`.gitignore`](../.gitignore) 中使用忽略规则，不应提交。2026-12-17 在 WSL2 Ubuntu + uv 0.13.0 上实测 `0.3.0`：`uv build` 生成 wheel 与 sdist；全新 venv 安装 wheel 后 `task-tree --version` 返回 `0.3.0`，`smoke_installed.py --expected-version 0.3.0` 通过（20 个工具、写探针可回读）；另用独立缓存与 `uvx --from <wheel>` 包装入口运行同一冒烟也通过。`uv tool install --from ...@v0.2.0` 的安装命令语法先在 `v0.2.0` 上验证，`v0.3.0` 标签上的实际安装结果见[v0.3.0 分发与安装验证记录](evidence/v0.3.0-distribution-verification.md)。这些是安装/协议层 smoke，不替代真实宿主验收。

## 8. 持续集成

[`.github/workflows/ci.yml`](../.github/workflows/ci.yml) 在 `ubuntu-latest`、`windows-latest` 与 `macos-latest` 上使用 Python 3.10 与 3.14 运行（checkout 与 Python 安装 Actions 固定到完整 commit SHA）：

- `python -m pip install -e ".[dev]"`
- `python -m pytest -q`
- `python -m ruff check .`
- `python -m ruff format --check .`

[`.github/workflows/release.yml`](../.github/workflows/release.yml) 由 `v*` 标签推送（或手动触发构建）激活：

- `build` job：`ubuntu-latest`、`windows-latest`、`macos-latest` 三系统矩阵，各在 Python 3.10 上 `uv sync --frozen --extra dev`，运行完整 `pytest -q` 与 Ruff 检查/格式检查；`uv build --out-dir dist` 生成 wheel 与 sdist；在仓库相对路径 `.release-venv` 的全新环境安装 wheel 并运行 `scripts/smoke_installed.py`（标签上断言包版本）；再用该脚本的 `--task-tree uvx --task-tree-arg=...` 以 `uvx --from dist/<wheel>` 在 `$RUNNER_TEMP/task-tree-uvx-cache` 独立缓存环境运行相同的 CLI + MCP stdio 冒烟。脚本在切换到临时工作区前，会把存在的相对可执行文件与相对 `--from` 本地路径转为绝对路径，因此 CLI 与 MCP 两个阶段都指向同一个已安装命令或 wheel。上传前移除临时环境，仅上传 `dist/` 为 OS 命名 artifact：`task-tree-linux`、`task-tree-windows`、`task-tree-macos`。第三方 Actions 均 pin 到完整 SHA，`enable-cache: false`，默认 `contents: read`。所有 shell 步骤显式使用 `bash`，只使用仓库相对路径与 `$RUNNER_TEMP`，不假设 `/tmp`、Unix venv 路径或 Windows 盘符路径。
- `publish` job：仅当 `github.ref` 是 `refs/tags/v*` 且仓库变量 `PYPI_PUBLISH_ENABLED == 'true'` 时运行，`needs: build`，下载且只下载 `task-tree-linux` 作为规范构建产物，关联受保护的 `pypi` environment，单独授予 `id-token: write`，用 `pypa/gh-action-pypi-publish` 做 Trusted Publishing 与 attestation；不引用任何密码或长期 token。Windows/macOS 的构建产物用于证明各自平台可测试、构建与安装，不重复上传同一版本的发行文件。**当前该变量与 PyPI Trusted Publisher 尚未配置、实际发布未执行，因此不得把此 job 写成已上传；`uvx --from task-tree`（不带 `--from git+...`）当前仍不可用。**

本地未运行过的平台/版本不要宣称已通过；以 GitHub Actions 结果与 [兼容性记录](compat.md) 为准。

`v0.3.0` 实现提交 `fc07846` 的四组远端 CI [全部通过](https://github.com/ayukyo/task-tree/actions/runs/50076483322)，包含新增发布契约测试。`v0.3.0` 标签触发的发布以及此前 `0.1.0` / `0.2.0` 的运行记录见[兼容性记录](compat.md)与[v0.3.0 分发与安装验证记录](evidence/v0.3.0-distribution-verification.md)；不要把旧提交的运行结果当作当前提交的证明。

## 9. 文档与实现状态

- 架构文档已将 schema v3 幂等表、搜索/归档/恢复、休眠/来源提示、叶子工作队列、29 个 MCP 工具与信封格式同步到第 5–9 节，精确 schema 以运行中的 MCP `tools/list` 与[工具参考](../skills/task-tree/references/tools.md)为准。
- 此前版本 `0.51.0`：`leaf_list` 每项返回直接父分支当前标题 `parent_title`，CLI 人读显示 `branch:`，JSON/MCP 透传；只读，不改变筛选、排序、分页、归档/认领、`closed_at` 或游标，详见[v0.51.0 发布验证记录](evidence/v0.51.0-release-verification.md)。
- 此前版本 `0.59.0`：只读终端 `task-tree overview --show-activity` 在每个返回节点标题下额外显示 `  last activity: <last_activity_at>`（无活动为 `none`），直接取同一结果已有的最近活动字段，汇总节点所在完整子树（含未显示及已归档后代）的直接或间接活动；默认人读不带选项及 `--json`、MCP、领域字段不变，筛选、`sort=recent`、分页、游标、计数、归档与只读语义保持。选项不筛选或重排、不判断认领/可接手性；仍只读、schema v3、29 工具、无新表/迁移/写入，详见[工具参考](../skills/task-tree/references/tools.md)与[v0.59.0 发布验证记录](evidence/v0.59.0-release-verification.md)。
- 当前版本 `0.75.0`：只读 `TaskTree.leaf_list`、CLI `leaves --sort` 与 MCP `leaf_list` 的 `sort` 新增 `created_desc`；先按既有条件 AND 筛选，再按叶自身存储的 `created_at` 降序稳定排序，最新创建的叶先，相等时间保留创建正序。默认 `created` 仍从旧到新，其他排序、筛选、字段、计数、分页、投影、游标及只读边界不变，仍 29 工具、schema v3。
- 此前版本 `0.74.0`：只读叶子队列增加创建时间半开窗筛选，边界规范化并绑定游标，不改写时间戳或租约。
- 此前版本 `0.73.0`：CLI `leaves --include-ancestor-path` 的人读 `path:` 行改以 UTF-8 JSON 字符串数组展示祖先分支当前标题，如 `path: ["根项目", "Top / 顶层"]`；编码保留原文，转义引号、反斜杠与控制字符，不转义非 ASCII。标题自身含斜杠或引号不再改变可解析的标题段数。该改动只影响启用投影时的人读文本行，不改变领域 `leaf_list` 的 `ancestor_path`、JSON 输出、MCP、参数、筛选、排序、计数、分页、游标、只读性或任何写路径；依赖旧 ` / ` 人读拼接的脚本应改用 `--json` 或解码 `path:` 后的 JSON 数组。仍只读、29 个 MCP 工具、schema v3，无新表、迁移、事件或写入。
- 此前版本 `0.72.0`：只读 `TaskTree.leaf_list`、CLI `leaves --include-ancestor-path` 与 MCP `leaf_list` 新增可选布尔值 `include_ancestor_path`，默认 `false`。为 `true` 时仅为当前页每项增加 `ancestor_path`：同一只读快照中从根主干到直接父分支的 `{"id", "title"}` 有序数组，按分支当前标题由根向叶排列，不含叶自身，不内联 `brief`、完成标准或文档。它是筛选、排序、计数与分页之后的返回投影，不是筛选或游标选项；不改变匹配、顺序、状态计数、预算、归档可见性或其他字段，同一续读切换该开关仍使用原游标。领域严格校验布尔值，CLI 人读仅在启用时于 `branch:` 后显示 `path:`，JSON 与 MCP 原样透传。仍只读、29 个 MCP 工具、schema v3，无新表、迁移、事件或写入。
- 此前版本 `0.71.0`：只读 `TaskTree.leaf_list`、CLI `leaves` 与 MCP `leaf_list` 的每个叶条目新增 `created_at`，返回该叶节点存储的创建时间（UTC 毫秒 `Z` 文本），默认及 `include_details` 均返回；编辑、认领、续租、完成、阻塞和重开不改写它，它与可变的 `updated_at`、终态派生的 `closed_at` 独立。不新增筛选或排序，不改其他字段、状态计数、分页预算或写入；CLI 人读在 `branch:` 后显示 `created:`，JSON/MCP 原样透传。仍只读、29 个 MCP 工具、schema v3，无新表、迁移、事件或写入。
- 此前版本 `0.70.0`：只读叶子队列新增 `parent_title_contains` / `--parent-title-contains TEXT`，仅保留直接父分支当前标题经 NFKC→casefold→NFKC 折叠后连续包含给定折叠片段的叶；省略或 `null` 不限制，回显去首尾空白原值并绑定规范化游标，不读叶标题、祖父或高层祖先，不改写标题或其他排序、字段、计数、预算、当前页投影和写入，仍只读、29 工具、schema v3。
- `v0.69.0`：只读叶子队列的 `sort`/`--sort` 新增 `parent_title`，在全部既有 AND 筛选后按每个叶的直接父分支当前标题经 NFKC→casefold→NFKC 折叠的 Unicode 码点升序稳定分组；同父分支组内、并列折叠值均保留创建顺序，无单独尾组、不反转，不按叶标题、祖父标题、`brief` 或子树活动排序，不改写原文。其他排序、筛选、字段、计数、分页、投影和写入不变，排序绑定游标，仍只读、29 工具、schema v3。
- 此前版本 `0.68.0`：只读叶子队列新增 `claimed` / `--claimed` 当前有效认领筛选。`true` 仅保留快照当前未释放且未到期的认领，`false` 或省略只关闭筛选而非要求无认领；与 `unclaimed=true` 互斥返回 `INVALID_ARGUMENT`/`details.field=claimed`。与其他筛选 AND、先筛选后排序计数分页，布尔值绑定游标，只读不改租约或时钟、不解锁凭据，仍只读、29 工具、schema v3。
- 此前版本 `0.67.0`：只读叶子队列按当前有效认领最早到期优先排序。`sort=lease_expires_asc` 在全部既有筛选后，把当前有有效认领的叶按该认领的 `expires_at` 升序置前，无有效认领的叶统一列后；到期并列与尾组保留创建顺序，尾组不反转。当前有效性沿用只读快照的当前时钟判断；不认领、不续租、不释放或延长租约、不改写时间，仍只读、29 工具、schema v3。
- 此前版本 `0.66.0`：只读叶子队列按当前有效认领租约到期上界筛选。新增可选 `lease_expires_before`，显式 UTC 偏移/`Z` 时间截断到毫秒并规范化；保留当前有效认领 `expires_at < boundary` 的叶，无有效认领或等于边界不命中。只读已有租约，不认领、不续租、不修改租约；当前有效性沿用只读快照的当前时钟判断，不调时或写回时钟。条件在排序计数分页前生效并绑定游标，仍只读、29 工具、schema v3。
- 此前版本 `0.65.0`：只读叶子工作队列最早完成优先排序。`leaf_list`、CLI `leaves`、MCP `leaf_list` 的 `sort` 新增 `closed_asc`；全部既有筛选 AND 后，当前 `done`/`dropped` 且自身派生 `closed_at` 非空的叶按完成时间升序置前，其余叶随后并保留创建顺序；同值与尾组保留稳定创建顺序，不反转 `closed`，不改 `updated_at`、其他排序、计数、分页或写入。游标继续绑定排序值，仍只读、29 工具、schema v3。
- 此前版本 `0.64.0`：只读叶子工作队列当前终态完成时间窗。`leaf_list`、CLI `leaves`、MCP `leaf_list` 支持 `closed_since` / `closed_before`（CLI `--closed-since` / `--closed-before`）；严格解析带显式 UTC 偏移或 `Z` 的 ISO 8601 至毫秒并存 UTC，边界按 AND 在排序分页前过滤，`closed_since <= closed_at < closed_before`，任一侧可省略、相等为空、下界晚于上界拒绝。仅当前 `done`/`dropped` 叶自身派生 `closed_at` 命中，重开/升格/仅历史完成不命中；规范化边界绑定游标，源码/测试/说明/技能与发布证据同步，仍只读、29 工具、schema v3。
- 此前版本 `0.63.0`：只读 `TaskTree.leaf_list`、MCP `leaf_list` 与 CLI `leaves` 顶层始终返回 `status_counts`，固定五键按有效状态汇总完整过滤匹配集，在排序计数分页前计算且不受 `limit`、当前页或 `include_details` 影响，五值之和等于 `total_matches`。CLI 默认人读在列表前显示 `Matched leaf status:` 固定顺序五项，JSON/MCP 始终透传；它是匹配集分面而非整树/子树统计，不改变叶项、排序、分页、游标、详情投影或只读写入边界。仍只读、schema v3、29 工具、无新表/迁移/写入，详见[工具参考](../skills/task-tree/references/tools.md)与[v0.63.0 发布验证记录](evidence/v0.63.0-release-verification.md)。
- 此前版本 `0.62.0`：只读 `TaskTree.leaf_list`、MCP `leaf_list` 与 CLI `leaves --claimable` 新增可选 `claimable`。为 `true` 时只保留未归档且当前有效状态为 `open` 的叶，即符合 `leaf_claim` 所需状态；不认领、不预占、不续租，即使 `include_archived=true` 也不纳入归档叶。省略或 `false` 不要求 `open`，不同于可包含阻塞/终态的 `unclaimed`。`filters.claimable` 始终回显布尔值并参与游标绑定，切换值或缺少该绑定的旧游标被拒，改 `limit` 仍可续页。领域严格校验布尔值，CLI JSON/MCP 透传，CLI 仅 `true` 时人读显示 `claimable=true`。仍只读、schema v3、29 工具、无新表/迁移/写入，详见[工具参考](../skills/task-tree/references/tools.md)与[v0.62.0 发布验证记录](evidence/v0.62.0-release-verification.md)。
- 此前版本 `0.61.0`：只读 `TaskTree.leaf_list`、MCP `leaf_list` 与 CLI `leaves --include-details` 新增可选 `include_details`。默认叶项仍无 `brief` 与 `done_criteria`；启用后只为筛选、排序和分页选出的当前页各项加存储原文，空 brief 保留空字符串，缺省完成标准为 `null`，不裁剪、规范化或截断，不加载文档、产出、沉淀。它是返回投影，不是筛选、搜索、排序、计数、预算或游标绑定选项；同一游标在续页切换布尔值仍等价。领域严格校验布尔值，CLI JSON/MCP 透传，CLI 人读只打印非空文本块；顶部不回显该布尔值。仍只读、schema v3、29 工具、无新表/迁移/写入，详见[工具参考](../skills/task-tree/references/tools.md)与[v0.61.0 发布验证记录](evidence/v0.61.0-release-verification.md)。
- 此前版本 `0.60.0`：只读终端 `task-tree show --show-updated` 仅在默认人读的 `Revision:` 行后额外显示 `Updated at: <updated_at>`，直接取同一结果已有的节点自身存储 UTC 时间，活动认领、阻塞、终态、普通和显式归档节点均适用。不是整棵子树活动汇总、来源更新或派生完成时间；不续租、不检查认领有效性、不筛选或重排、不改变各节分页、游标、计数与归档。默认人读、`--json`、MCP 与领域字段及只读语义保持；仍只读、schema v3、29 工具、无新表/迁移/写入，详见[工具参考](../skills/task-tree/references/tools.md)与[v0.60.0 发布验证记录](evidence/v0.60.0-release-verification.md)。
- 此前版本 `0.58.0`：终端只读 `task-tree leaves` 在每个叶标题的 `branch:` 行后、可空 `closed:` 行前显示 `  updated: <updated_at>`，值直接取同一次领域结果已有的叶自身 UTC 时间，活动认领、未认领和终态叶都显示。`--json`、MCP 与领域字段不变，筛选、排序、分页、游标、计数、归档、认领与只读语义保持；不重算或改写时间。仍只读、schema v3、29 工具、无新表/迁移/写入，详见[工具参考](../skills/task-tree/references/tools.md)与[v0.58.0 发布验证记录](evidence/v0.58.0-release-verification.md)。
- 此前版本 `0.57.0`：`leaf_list`（MCP `leaf_list`、CLI `leaves`）新增可选 `updated_since`（含）和 `updated_before`（不含）/ `--updated-since` / `--updated-before`。两者都是带显式 UTC 偏移的 ISO 8601 时间，先截断到毫秒再规范化为 UTC；只比较每个叶自身的 `updated_at`，在状态、多状态、认领人、无有效认领、分支、标题片段及归档等全部 AND 过滤后、排序计数分页前应用半开区间 `updated_since <= updated_at < updated_before`。任一边界可省略，相等边界为空区间，下界晚于上界明确拒绝。`filters` 始终回显规范化 UTC 值或 `null`，游标绑定规范化边界，同一时刻不同偏移写法可续页；CLI 仅在设置边界时人读显示对应值时 JSON/MCP 透传。它不检查认领到期、不汇总父分支活动、不改写时间或返回字段，既有排序不变；只读、schema v3、29 工具、无新表/迁移/写入，详见[工具参考](../skills/task-tree/references/tools.md)与[v0.57.0 发布验证记录](evidence/v0.57.0-release-verification.md)。
- 此前版本 `0.54.0`：`leaf_list`（MCP `leaf_list`、CLI `leaves`）新增可选 `unclaimed`/`--unclaimed` 筛选。`true` 只保留当前没有有效认领的叶，`false` 与省略参数保持原有集合；有效性沿用认领过期与 CLI/MCP 显式续租入口的现有规则，判断时不自动过期、不写事件或数据库，也不以是否曾认领过来代替。该筛选与状态、认领人、分支、归档、标题片段和排序 AND，在排序分页前应用；`filters.unclaimed` 回显布尔值，游标绑定该值，切换筛选须从头。只读、schema v3、29 工具、无新表/迁移/写入，详见[工具参考](../skills/task-tree/references/tools.md)与[v0.54.0 发布验证记录](evidence/v0.54.0-release-verification.md)。
- 此前版本 `0.53.0`：`leaf_list`（MCP `leaf_list`、CLI `leaves`）新增可选叶标题连续片段筛选 `title_contains`/`--title-contains`，去首尾空白后须为 1–500 字符的单个非空行且不含控制/行段分隔字符，查询与叶自身标题分别做 NFKC→casefold→NFKC 折叠后再判一个连续子串，仅折叠结果相同的查询写法才等价（并非任意大小写都等价）；不搜索父分支标题、`brief` 或其他字段，不分词、不折叠内部空白。与状态、认领人、分支、归档和排序 AND，在排序分页前应用；`filters.title_contains` 回显去除首尾空白后的原查询写法或 `null`，游标绑定最终折叠字符串并接受折叠结果相同的写法续页，换语义拒绝。只读、schema v3、29 工具、无新表/迁移/写入，详见[工具参考](../skills/task-tree/references/tools.md)与[v0.53.0 发布验证记录](evidence/v0.53.0-release-verification.md)。
- 此前版本 `0.50.0`：`tree_overview` 可选 `leaf_statuses`（CLI 重复 `--leaf-status`，MCP 字符串数组）只保留整棵当前可见子树含匹配有效叶状态的节点；五态白名单精确、非空、去重、固定顺序回显，省略默认不过滤。候选先于深度截断与分页，未匹配分支/后代不返回不占预算；顶层旧计数、匹配总数和截断描述筛选后视图，节点 `subtree_leaf_status_counts` 仍为完整可见子树，`child_count`/归档/休眠/认领元数据不变。规范化白名单绑定游标，等价重复可续页；只读、schema v3、29 工具、无新表/迁移/写入，详见[工具参考](../skills/task-tree/references/tools.md)与[v0.50.0 发布验证记录](evidence/v0.50.0-release-verification.md)。
- 此前版本 `0.49.0`：`tree_overview` 的每个返回节点（含叶）新增 `subtree_leaf_status_counts`，固定五键汇总该节点整棵当前可见子树的叶子有效状态。默认排除归档整棵，`include_archived=true` 时纳入；汇总不受 `max_depth`、当前页、排序或截断影响，叶自身计为一。旧顶层 `leaf_status_counts` 仍只统计本次深度内可见叶。CLI `overview` 分支人读显示非零汇总或 `leaves: none`，JSON/MCP 返回完整对象；既有请求、排序、分页和旧字段不变，不改变工具面、schema 或写路径，仍只读、schema v3、29 工具。既有树总览近期/排序/认领/归档能力与叶子队列、文档大纲、终态 `closed_at`、祖先摘要保持。详见[工具参考](../skills/task-tree/references/tools.md)，本地与发布边界见[v0.49.0 发布验证记录](evidence/v0.49.0-release-verification.md)。
- 此前版本 `0.48.0`：`leaf_list` 的 `sort`（CLI `leaves --sort`、MCP 同名参数）新增 `closed`。`created` 默认保持稳定创建顺序；`updated` 仍按每个叶自身 `updated_at` 降序；`closed` 在状态、认领人、分支和归档 AND 过滤后、分页前，把当前 `done`/`dropped` 且 `closed_at` 非空的叶按完成时间降序置前，再把没有 `closed_at` 的项按创建顺序列后，并列与后一组保留创建顺序。它不从 `updated_at` 推断完成、不聚合子树、不重算或写回时间，匹配集合、`total_matches`、分页预算、状态/认领/归档语义与既有字段不变。响应回显 `sort`，仅非默认时人读显示 `Filters: sort=...`，续页须保留 `sort` 并由游标绑定；领域严格枚举、MCP schema 与 CLI choices 先校验。不改变工具面、schema 或写路径，仍只读、schema v3、29 工具。既有 `updated`、总览近期排序、文档大纲、终态叶子 `closed_at`、祖先摘要与有界读取保持。详见[工具参考](../skills/task-tree/references/tools.md)，本地与发布边界见[v0.48.0 发布验证记录](evidence/v0.48.0-release-verification.md)。
- 此前版本 `0.39.0`：`doc_find`/CLI `find` 可选 `context_lines`（CLI `--context`，0–5，默认 0）为命中页附加有界、可重复的规范化前后片段，不改变匹配计数与续读起点，不替代精确的 `doc_excerpt`/`doc_get`；见[v0.39.0 发布验证记录](evidence/v0.39.0-release-verification.md)。
- 此前版本 `0.36.0`：`output_get`/`sediment_get` 与 CLI `output`/`sediment` 按 ID 完整读取产出或沉淀，不加载父节点或来源正文；详见第 33 节，本地与发布边界见[v0.36.0 发布验证记录](evidence/v0.36.0-release-verification.md)。
- 此前版本 `0.35.0`：`doc_diff`/CLI `diff` 只读比较同一文档的两个修订，返回有界统一格式文本差异及完整行数/截断信息；详见第 32 节，本地与发布边界见[v0.35.0 发布验证记录](evidence/v0.35.0-release-verification.md)。
- 此前版本 `0.34.0`：`node_get` 的每个祖先返回当前摘要文档元数据指针或 `null`，CLI `show` 同步 JSON 并逐行显示仅元数据摘要，详见第 31 节；本地、分发与宿主边界见[v0.34.0 发布验证记录](evidence/v0.34.0-release-verification.md)。
- 此前版本 `0.33.0`：`node_get` 顶层返回根到直接父节点的轻量 `ancestors`，CLI `show` 同步 JSON 并打印路径，详见第 30 节；历史见[v0.33.0 发布验证记录](evidence/v0.33.0-release-verification.md)。
- 此前版本 `0.32.0`：按不可变修订 UUID 直接读取历史正文，`doc_get` 同时支持双 ID 校验，新增只读终端入口 `revision`，详见第 29 节；历史见[v0.32.0 发布验证记录](evidence/v0.32.0-release-verification.md)。
- 历史版本 `0.31.0`：树总览续页游标绑定规范化焦点及深度、归档与休眠选项，详见第 28 节；本地、分发与宿主边界见[v0.31.0 发布验证记录](evidence/v0.31.0-release-verification.md)。
- 历史版本 `0.30.0`：列表续页游标绑定规范化查询范围，详见第 27 节；证据见[v0.30.0 发布验证记录](evidence/v0.30.0-release-verification.md)。
- 历史版本 `0.29.1`：分支焦点总览的深度零与游标绑定契约补丁，详见第 26 节；证据见[v0.29.1 发布验证记录](evidence/v0.29.1-release-verification.md)。
- 历史版本 `0.27.1`：修复 `v0.27.0` 安装冒烟工具清单遗漏，详见第 23 节；证据见[v0.27.1 发布验证记录](evidence/v0.27.1-release-verification.md)。`0.27.0` 仍为 MCP 修订目录功能的发布标签。
- 历史版本 `0.26.0`：文档修订正序回放与定向续读，详见第 21 节；证据见[v0.26.0 发布验证记录](evidence/v0.26.0-release-verification.md)。
- 历史版本 `0.25.0`：终端领域错误可操作提示，详见第 20 节；证据见[v0.25.0 发布验证记录](evidence/v0.25.0-release-verification.md)。
- 历史版本 `0.24.0`：终端分页人读续读指引，详见第 19 节；证据见[v0.24.0 发布验证记录](evidence/v0.24.0-release-verification.md)。
- 历史版本 `0.22.0`：`event_list`/`history` 审计正序回放，详见第 17 节；证据见[v0.22.0 发布验证记录](evidence/v0.22.0-release-verification.md)。
- 历史版本 `0.21.0`：`event_list`/`history` 增量审计续读，详见第 16 节；证据见[v0.21.0 发布验证记录](evidence/v0.21.0-release-verification.md)。
- 历史版本 `0.20.0`：`event_list`/`history` 只读时间窗，详见第 15 节；证据见[v0.20.0 发布验证记录](evidence/v0.20.0-release-verification.md)。
- 历史版本 `0.19.1`：技能文档按需加载补丁。常驻 `SKILL.md` 为 9,876 个 UTF-8 字节，低于收紧后的 10,000 字节预算；逐错误码恢复矩阵与快照命令细节保留在按需参考，安全边界、核心协议与停写红线仍在主文。仅文档、版本元数据与契约测试变化；历史证据见[v0.19.1 发布验证记录](evidence/v0.19.1-release-verification.md)。
- 历史版本 `0.19.0`：领域 `TaskTree.event_list` 与 CLI `history` 增加可选实体类型/UUID 过滤；按脱敏后的实体字段匹配并与事件类型/actor 条件取交集，流式过滤后分页；归档边界、响应白名单、凭据隐藏、schema v3、21 个 MCP 工具与写路径不变。证据见[v0.19.0 发布验证记录](evidence/v0.19.0-release-verification.md)。
- 历史版本 `0.18.0`：领域 `TaskTree.search` 增加可选 `branch_id`，MCP `search` 同名参数与 CLI `--branch` 透传；只命中分支自身及后代，有类型过滤时取交集，均在分页前；证据见[v0.18.0 发布验证记录](evidence/v0.18.0-release-verification.md)。
- 历史版本 `0.16.2`：标准包许可证元数据补丁，不改变运行时行为（[发布验证记录](evidence/v0.16.2-release-verification.md)）；`0.16.1` 校准当前文档、事件历史读取边界与重复说明（[文档校准记录](evidence/v0.16.1-doc-truth-verification.md)）。
- 历史版本 `0.16.0`：修复 `history` 的 `--type`/`--actor` 多值筛选。领域 `TaskTree.event_list` 新增可选 `event_types`/`actors`，CLI 两个标志可重复；同维多值 OR、类型与 actor 两维 AND，去重后先过滤再按 `seq DESC` 分页。旧单值参数与 `filters.type`/`filters.actor` 保留，`filters.types`/`filters.actors` 始终为规范化数组。输出白名单、脱敏、归档可见性、缺库不初始化和只读语义保持不变。测试先行与发布/双宿主只读验证见[v0.16.0 发布验证记录](evidence/v0.16.0-release-verification.md)，`v0.15.0` 首次引入历史审计的记录保留在下一节与历史证据。
- 历史版本 `0.10.0`：新增 CLI-only `task-tree show <node_id> [path]`，复用 `node_get` 读取单个分支或叶子的字段、有效状态、活动认领摘要、来源更新、子节点、文档元数据、产出与沉淀；不新增 MCP 工具（仍 21 个）、schema、领域字段或写路径。CLI 与技能文档契约测试先失败后通过，本地回归与构建冒烟覆盖新视图的只读、归档、游标/上限、凭据隐藏与 JSON/错误信封；发布提交、CI/Release、标签安装与 Claude Code/Codex 真实只读 `show` 结果以[v0.10.0 发布验证记录](evidence/v0.10.0-release-verification.md)为准，不代表自动触发、写路径、租约或并发验收。M3 的搜索/归档/幂等与快照仍由本地 WSL 自动化、Windows 非 MCP 回归及发布流水线覆盖；`v0.3.0` 发布后，Claude Code `2.1.351` 与 DSH `0.3.0-rc.1` 各补做一次真实 M3 单会话验收（各有边界），证据见[v0.3.0 M3 真实宿主补测证据](evidence/v0.3.0-m3-host-retest.md)。Cursor 的 M3 复测仍被周配额阻断；后续范围以[开发计划](development-plan.md)为准，不把规划中的 PyPI 实际发布、叶子依赖、宿主插件等能力当作已可用功能。


## 10. v0.14.0 终端工作队列多状态筛选

`leaf_list(statuses=[...])`、MCP `leaf_list` 的 `statuses` 与 CLI `task-tree leaves --status S1 --status S2` 支持一次筛选多个有效状态。`statuses` 必须是非空合法值列表，按 `open → in_progress → blocked → done → dropped` 去重规范化；与 `claimed_by`、`branch_id` 仍然 AND，先过滤再分页。旧 `status` 继续可用，且与 `statuses` 互斥；领域/MCP 错误返回 `INVALID_ARGUMENT`。`filters.statuses` 始终为规范化数组（旧单 status 是单项数组），旧 `filters.status` 保留兼容。CLI 单状态打印 `status=...`，多状态打印 `statuses=...`。它只读、不认领、不改 schema、不新增 MCP 工具，也不是第 22 个工具。归档与凭据边界同 `leaf_list`。本地回归为 WSL2 完整套件 **211 passed**、Windows 非 MCP **201 passed**，Ruff、格式与 `uv lock --check` 通过。


## 11. v0.15.0 终端只读审计时间线

`v0.15.0` 引入的 `event_list` 只读查询已有 `events`，先过滤再按 `seq DESC` 分页；`next_before` 用于延续下一页。返回事件元数据与规范化后的认领事件叶子引用：SQL 会读取 `payload_json`，但只对认领类事件提取非秘密的 `leaf_id`，响应永不投影该列，因此不含 `claim_id`、fence 或载荷内容。`actor`/`event_type` 均精确匹配；`event_type` 是 1–64 字符的非空单行标签，`actor` 是 1–128 字符的非空单行标签，空/超长/多行或非字符串参数返回 `INVALID_ARGUMENT`，合法但当前不存在的类型返回空页；`--actor` 是事件标签筛选，不是登录认证。CLI `task-tree history [path]` 支持 `--limit`（默认20，1–100）、`--before N`、`--type`、`--actor`、`--json`；缺库返回 `NOT_FOUND` 且不初始化，已归档实体的历史事件仍可见；不写事件或任务、不认领，不是 MCP 工具，打开已有数据库仍执行正常迁移检查而非 `doctor` 式只读连接。多值入口与当前完整签名见下一节。`SKILL.md`/`references/tools.md` 已同步说明。本地回归为 WSL2 完整套件 **233 passed**、Windows 非 MCP **223 passed**，Ruff、格式与 `uv lock --check` 通过；发布与双宿主只读验证结果见[v0.15.0 发布验证记录](evidence/v0.15.0-release-verification.md)。


## 12. v0.16.0 历史审计多值筛选

`TaskTree.event_list` 保持原有响应白名单、认领事件叶子规范化和 `seq DESC` 稳定分页；新增可选 `event_types` 与 `actors`，分别与旧 `event_type`、`actor` 互斥。当前签名如下，其中 `event_types`/`actors` 可接受 `list`、`tuple`、`set` 或 `frozenset`：

```python
TaskTree.event_list(self, *, limit=20, before_seq=None, event_type=None, actor=None, event_types=None, actors=None, entity_type=None, entity_id=None, since=None, until=None)
```

集合入口仅接受非空 list/tuple/set/frozenset：每项用与单值相同的 `require_text`（类型 1–64、actor 1–128、非空单行）校验；list/tuple 保序去重，set/frozenset 排序去重。SQL 以参数化 `IN` 表达同维多值 OR，类型维度与 actor 维度以 AND 连接，过滤在 LIMIT 之前；无过滤不生成 IN。底层 `SELECT` 包含 `payload_json` 用于认领事件解析 `leaf_id`；响应映射只构造白名单字段，`payload_json` 永不复制到结果，因此结果不含载荷、`claim_id`、fence 或正文。返回 `filters.type`/`filters.actor` 为旧单值或 `null`，`filters.types`/`filters.actors` 为规范化数组。CLI `history --type`/`--actor` 用 `action="append"`；一个值仍走单值入口，多值走集合入口，人读 `type=`/`actor=` 单值沿用、多值显示 `types=a,b`/`actors=a,b`，JSON 四键齐全。空值、非字符串、空列表/非列表输入、单值与多值并用、非法游标/limit 均返回结构化 `INVALID_ARGUMENT`；合法但不存在标签返回空页。它不认证 actor，不写事件或任务；`SKILL.md`/`references/tools.md` 同步该约定。本地回归、静态检查与发布/宿主验证结果见[v0.16.0 发布验证记录](evidence/v0.16.0-release-verification.md)。

`v0.19.0` 在同一签名末尾追加 `entity_type=None, entity_id=None`。类型须为非空单行标签且去空白后不超过 64 字符；ID 必须是合法 UUID 并规范化为小写。SQL 只负责序号、事件类型、actor 与倒序读取，随后对脱敏后的可见实体做精确过滤并计数分页，不能对 SQL `LIMIT` 后的旧页再过滤，`next_before` 继续使用最后一条已返回事件的 `seq`。认领事件规范化为 `leaf`/叶子 UUID，原始 `claim_id` 不能用于匹配。`filters` 追加 `entity_type`/`entity_id`；无过滤为 `null`，只用 ID 也合法。CLI 新增 `--entity-type`/`--entity-id`，人读出现时显示 `entity_type=`/`entity_id=`，JSON 增加两个键。详见[领域与 CLI 的实现和验收](development.md)。

## 13. v0.16.1 文档真实性补丁

仅修改文档、版本元数据与契约测试，不改变任何运行时分支。`docs/architecture.md` 与本节上一节统一说明 SQL 读取 `payload_json` 与响应脱敏的区别；AGENTS 当前阶段去掉重复的搜索类型分面句；当前安装说明、版本状态与开发计划指向 `v0.16.1`，历史版本记录与旧证据不改写。文档契约测试先真实失败（3 failed、3 passed），修复后全绿；标签构建、双宿主同步和真实只读验证见[v0.16.1 文档校准记录](evidence/v0.16.1-doc-truth-verification.md)。

## 14. v0.16.2 标准包许可证元数据

本版只修改打包声明、版本、当前状态文档与契约测试，不改任何运行时分支或公开行为。`pyproject.toml` 以 Hatchling `>=1.26` 为构建后端下限，使用 PEP 639 的字符串 `license = "Apache-2.0"` 和显式 `license-files = ["LICENSE"]`，并移除旧式 `license` 表及重复的许可证 classifier；`src/task_tree/__init__.py`、Git 标签和技能参考示例统一到 `0.16.2`。新增 `tests/test_package_metadata.py` 先真实失败（旧元数据格式与 Hatchling 下限），修复后目标测试通过；完整回归在 WSL2 为 256 passed、Windows 排除 `tests/test_mcp.py` 后为 246 passed，Ruff、格式与 `uv lock --check` 通过。wheel/sdist 元数据检查、隔离安装、CI/Release、备份后同步 Claude Code/Codex 用户级完整技能和真实只读回查以[v0.16.2 发布验证记录](evidence/v0.16.2-release-verification.md)为准。

## 15. v0.20.0 只读审计时间窗

`TaskTree.event_list` 在上述签名末尾增加 `since=None, until=None`；CLI `task-tree history` 增加 `--since TIMESTAMP` 与 `--until TIMESTAMP`。两端须为字符串、1–64 字符、非空单行，带显式 UTC 偏移的 ISO 8601 可由 `datetime.fromisoformat` 解析；无时区、仅有日期、畸形值均返回结构化 `INVALID_ARGUMENT` 并标明字段。输入经 `format_time` 转为 UTC、毫秒精度、`Z` 后缀，超出毫秒的精度截断后再比较；等价偏移按同一 UTC 时刻比较。`since > until` 以 `field=until` 拒绝，等值是合法空窗口。

SQL 在已有 `WHERE project_id = ?` 后按 AND 追加 `created_at >= ?`（有下界时）与 `created_at < ?`（有上界时），故起点包含、终点不包含；省略一端不设界。时间、序号、类型与 actor 在 SQL 读取时收窄；认领事件到叶子的规范化和实体精确过滤继续流式执行，收满页后再遇见匹配才标记 `has_more` 并返回页尾 `seq` 作为 `next_before`。时间窗不是服务端游标状态：续页必须继续传同一组过滤条件。结果新增 `filters.since` 与 `filters.until`（规范化字符串，未指定为 `null`）；事件响应字段、脱敏、缺库不初始化与已有库迁移检查不变。

领域与 CLI 对等测试覆盖偏移归一、边界毫秒（起含止不含）、单边窗口、空窗、反向窗口、畸形与无时区输入、越界精度截断、与类型/actor/实体 OR/AND 维度及分页、归档事件和凭据隐藏；技能参考契约固定 `--since`/`--until` 文档。MCP 仍 21 个工具、schema 仍 v3、无表/事件/写路径变更。测试先行、最终回归、发布与宿主验证事实见[v0.20.0 发布验证记录](evidence/v0.20.0-release-verification.md)。

## 16. v0.21.0 增量审计续读

`TaskTree.event_list` 在当前签名末尾增加 `after_seq=None`；CLI `task-tree history` 增加 `--after SEQ`。参数必须为最小 `0` 的非负整数，拒绝布尔与非整数；SQL 在既有 `WHERE project_id = ?` 后按 AND 追加 `seq > ?`，与 `before_seq`、类型、actor、时间窗一起先过滤再分页。`after_seq == before_seq` 是合法空窗口，`after_seq > before_seq` 以 `field=before_seq` 返回 `INVALID_ARGUMENT`。认领事件规范化后的实体过滤、完整页判定与 `next_before` 不变；续页保持同一下界，读完新事件切片后才由调用方把游标推进到本批最大序号。`filters` 兼容追加 `after_seq` 或 `null`。

领域与 CLI 测试覆盖严格下界、`0` 全量、单边、相等空窗、反向与类型校验、`after_seq` + `before_seq` 跨页时复用下界、与 actor/type/entity/time 的组合筛选、只读不写事件及凭据隐藏；技能参考契约固定 `--after` 文档。MCP 仍 21 个工具、schema 仍 v3、无表/事件/写路径变更。测试先行、最终回归、发布与宿主验证事实见[v0.21.0 发布验证记录](evidence/v0.21.0-release-verification.md)。

## 17. v0.22.0 审计正序回放

`TaskTree.event_list` 签名末尾追加 `order="desc"`，CLI `task-tree history` 追加 `--order {desc,asc}`。方向必须是字符串 `asc` 或 `desc`；`None`、空串、大小写变体、前后空白、布尔、数字、列表等一律以 `details.field=order` 返回 `INVALID_ARGUMENT`，不做宽松归一。`desc` 保持原 SQL `ORDER BY seq DESC` 与输出；`asc` 只将 SQL 方向改为 `ASC`，仍以白名单纯化认领实体后在内存中过滤并计满页，稳定按序号排列。上下界仍是不含端点的严格比较，`after`/`before` 与类型、actor、实体、时间条件先过滤再按所选方向取页；`after == before` 不论方向都是合法空窗。空方向（不传 `order` 的 Python/旧 JSON 消费方）默认倒序兼容。

响应新增顶层 `order` 回显；`next_before` 只在 `desc` 且还有匹配时是页尾事件序号，`next_after` 只在 `asc` 且还有匹配时是页尾事件序号，否则均为 `null`。`filters` 各键及类型不变。正序增量消费者可用 `after_seq=checkpoint` 与 `order="asc"` 拉取全量方向，先消费返回页、保存本页最高 `seq`（即使最后页 `next_after=null`，它也不是清空检查点的信号）；若用了 `next_after` 翻页或还有其他上界与过滤，应复用这些条件。CLI 人读按方向显示 `oldest first`/`newest first`，正序有下一页时提示 `--after N --order asc` 并提醒复用其他筛选与边界。它仍只读、不认证 actor、不写事件、不增加 MCP 工具（仍 21 个）、表、schema 变更（仍 v3）或迁移。

先在 `tests/test_event_history.py` 追加领域与 CLI 契约并运行目标测试，得到 **10 failed**（缺少参数，非环境问题）；实现后新增用例 **10 passed**、完整历史模块 **74 passed**，随后完整 WSL 回归、Windows 非 MCP 回归、静态检查和发布同步事实见[v0.22.0 发布验证记录](evidence/v0.22.0-release-verification.md)。

## 18. v0.23.0 审计过滤回执

`TaskTree.event_list` 已用 `after_seq`/`before_seq` 过滤，但 `filters` 原先只返回 `after_seq`，CLI 人读 `Filters` 也遗漏设置后的上界。现在响应始终包含 `filters.before_seq`：指定上界时为整数，未指定时为 `null`；`before_seq` 仍严格排他，不从首条或末条事件反推。人读输出在 `Filters` 行紧接 `after_seq` 显示 `before_seq=值`。倒序翻页可以把 `next_before` 作为下一轮上界并保留原下界，正序续读可保留固定上界、把 `next_after` 作为下一轮下界；每页回执都能核对实际使用的切片。方向、游标、过滤、校验、白名单、脱敏和只读语义均未改，MCP 仍 21 个工具、schema v3、无新表/迁移/事件。

`tests/test_event_history.py` 的既有精确回执断言先因缺少 `before_seq` 失败；实现后完整历史模块 **75 passed**。新增契约覆盖倒序与正序切片的上下界回显、续页后一侧保留而另一侧推进、单边/无界回执、CLI 双向人读显示和凭据不泄露。完整本地回归、静态检查、发布与宿主事实见[v0.23.0 发布验证记录](evidence/v0.23.0-release-verification.md)。

## 19. v0.24.0 终端分页续读指引

终端只读查询已经返回不透明游标或修订号边界，但人读输出的下一页信息有时只给出游标值或 `--before`，没有说明如何再次调用。`leaves`、`overview` 与 `search` 现在在原游标/下一页行后追加指引：复用同一组筛选条件、查询和其他选项，使用 `--cursor` 传入上一页显示的游标。`show` 的四个分页区由 `_print_show_section_tail` 分别给出 `--children-cursor`、`--docs-cursor`、`--outputs-cursor` 与 `--sediments-cursor`；`revisions` 的 `--before N` 行改为 `Next page: --before N (reuse the other options)`。

仅实际存在下一页时提示：`overview` 同时可能因 `--max-depth` 截断却无下一页，此时不显示续读指引。旧游标行及机器可读 JSON 保持原样，CLI 只是增加 stdout 指引；不新增自动翻页、不把游标保存到服务端、不改参数校验、脱敏、领域 API、MCP 工具面（21 个）、schema v3 或写路径。先在 `tests/test_cli_leaves.py`、`tests/test_cli_overview.py`、`tests/test_cli_search.py`、`tests/test_cli_show.py` 与 `tests/test_cli_revisions.py` 固定人读契约，新增断言后目标回归真实失败 5 项（39 passed）；实现后目标回归 44 passed。完整本地回归与发布事实见[v0.24.0 发布验证记录](evidence/v0.24.0-release-verification.md)。

## 20. v0.25.0 终端领域错误可操作提示

`leaves --status` 和 `search --type` 原本就是可重复选项；把它们误写成逗号分隔的一个值时，领域按约定返回 `INVALID_ARGUMENT`，但终端人读只显示通用提示。现在 CLI 统一经 `_report_error` 渲染领域异常：`_cli_error_hint` 只在错误码为 `INVALID_ARGUMENT`、错误消息包含 `must be one of:` 且字段为 `status`/`statuses` 或 `types` 时，给出逐值重复选项及示例；其余场景沿用领域 hint（若有）或省略。人读保留原错误首行并增加 `hint:`；JSON 的 `hint` 同样给出，原 `details`（如 `field`）不动。`history` 的 `--type`/`--actor` 是任意单行文本而非枚举，不纳入提示，逗号也不被静默拆分。新增 `tests/test_cli_error_hints.py` 先固定错误码、可操作建议、JSON 结构和排除范围；目标回归在隔离 WSL 环境先验证失败假设，因 history 接受自由标签而移除该错误预期，之后定向回归全部通过。本版不改领域校验、MCP 工具面（21 个）、schema v3 或写路径。完整本地回归与发布事实见[v0.25.0 发布验证记录](evidence/v0.25.0-release-verification.md)。

## 21. v0.26.0 文档修订正序回放与定向续读

`TaskTree.doc_revisions` 与 `task-tree revisions` 增加可选 `order`/`--order` 和 `after`/`--after`。`order` 必须是字符串 `desc`（默认、最新优先）或 `asc`（最早优先）；`after` 是不小于 `0` 的整数，与既有 `before`（不小于 `1`）均为严格修订号边界并先于分页组合，`after > before` 拒绝而相等为合法空窗。SQL 使用参数化下界与方向白名单，归档默认隐藏、显式包含、正文不返回与元数据白名单不变。响应回显 `order` 并新增 `next_after`（仅 `asc` 且有下一页）；倒序 `next_before` 保持，末页游标 `null` 不代表清空调用方的最高已读修订号检查点。人读输出显示方向与对应续读参数；JSON 字段与 CLI 错误信封保持约定。先扩展 `tests/test_cli_revisions.py` 覆盖方向、边界、完整回放、固定上界、末页、非法参数与只读快照，实现后定向回归通过。完整本地回归与发布事实见[v0.26.0 发布验证记录](evidence/v0.26.0-release-verification.md)。

## 22. v0.27.0 MCP 修订目录

`doc_revisions` 是第 22 个 MCP 工具，在 `TaskTreeMCPServer._register_tools()` 注册并只读委托 `TaskTree.doc_revisions`。工具参数为必填 `document_id`，以及 `limit`（1–100，默认 20）、`before`、`after`、`order`（仅字符串 `desc` 默认或 `asc`）、`include_archived`（默认 `false`）；Pydantic 负责传输边界，领域是排序、排他边界、反向边界、未知文档与归档拒绝的单一真源。它只读生成式注释不改变 ToolAnnotations，无写入参数、表、schema、事件或领域改动。

返回的 `document`、`latest_revision`、`revisions`、`limit`、`next_before`、`next_after`、`order` 与 `include_archived` 来自同一领域结果。每项修订字段限定为 `id`、`revision_no`、`title`、`content_sha256`、`note`、`created_by`、`created_at`；不读取或返回正文、正文片段。标题和内容哈希仍是元数据，不能把“不返回正文”误写成“不返回标题/哈希”。倒序默认用 `next_before`；正序用 `next_after`；末页 `null` 应保留已读最高修订号。归档默认拒绝，显式允许才返回同一元数据。`tests/test_mcp.py` 的进程内场景覆盖注册/参数/注解、双方向、固定切片、空窗、无匹配、归档、非法参数、元数据白名单、无正文泄漏与业务表只读快照；真实 stdio 场景在写入 v1/v2 后经 MCP 正序分页并确认正文不出现。`tests/test_skill.py` 同步工具计数与参数说明。

`v0.27.0` 功能提交的本地回归记录后被补丁继承并扩展；失败标签与 `v0.27.1` 的本地、发布、安装、宿主及真实树回填事实统一见[v0.27.1 发布验证记录](evidence/v0.27.1-release-verification.md)。

## 23. v0.27.1 安装冒烟工具面对账


0.27.0 功能回归与三平台 CI 测试通过，但标签 Release 的安装 wheel 冒烟在 Linux、macOS、Windows 均失败：scripts/smoke_installed.py 的预期工具清单没有 doc_revisions。安装 wheel 的真实握手已报告 22 个工具，缺陷在发布验收清单，不在 MCP 注册或领域查询。
0.27.1 仅将新工具加入安装冒烟预期清单，并新增 	ests/test_release_contract.py::test_release_smoke_expected_tools_match_registered_tool_surface，从实际 MCP 注册方法提取工具名与冒烟脚本常量对账。测试先在遗漏未修复时真实失败、修复后通过；历史
0.27.0 标签保持不可变，不回写 CI 结论。
0.27.0 功能的领域/MCP契约仍由既有测试与 v0.27.1 的回归覆盖；补丁发布事实和边界见[v0.27.1 发布验证记录](evidence/v0.27.1-release-verification.md)。

## 24. v0.28.0 MCP 脱敏审计时间线

`event_list` 是第 23 个 MCP 工具，在 `TaskTreeMCPServer._register_tools()` 注册并只读委托 `TaskTree.event_list`，不复制 SQL、不新增领域参数、表、schema、迁移、CLI 或写路径。可选参数为 `limit`（1–100，默认 20）、严格排他 `before_seq`/`after_seq`、`order`（仅字符串 `desc` 默认或 `asc`）、`since`/`until`、`entity_type`/`entity_id`、互斥的单值/多值事件类型 `event_type`/`event_types`，以及互斥的单值/多值历史标签 `event_actor`/`event_actors`。历史标签映射到领域的 `actor`/`actors`；MCP 的通用调用身份 `actor` 不是历史过滤参数，过滤也不改变本次调用或写入身份。写入方自述标签不构成认证、独立评审或跨供应商验证。

返回的 `project`、`schema_version`、`events`、`limit`、`order`、`filters`、`next_before` 与 `next_after` 来自同一领域结果。每条事件只含 `seq`、`type`、`actor`、脱敏后的 `entity_type`/`entity_id` 与 `created_at`；认领类事件仍规范为叶子引用，工具不返回原始认领 ID、fence、事件载荷、任务说明或文档正文。领域负责方向、严格边界、反向组合拒绝、时间窗归一、单值/多值互斥、归档实体历史可见与分页；倒序用 `next_before`，正序用 `next_after`。末页 `null` 清空续页提示不等于清空消费者最高已读序号，检查点由实际见到的事件保存。

`tests/test_mcp.py` 覆盖注册、只读生成式注解、参数 schema、方向与有界切片、默认兼容、时间窗和多值过滤、认领事件脱敏与调用身份不变、元数据白名单、无载荷/正文泄漏、业务表只读快照，以及真实 stdio 中写入产生事件后经 MCP 正序续读。`tests/test_skill.py` 与安装冒烟期望清单同步到 23 个工具，发布对账契约继续防止真实注册与安装验收入口漂移。完整本地、发布、安装与宿主边界见[v0.28.0 发布验证记录](evidence/v0.28.0-release-verification.md)。

## 25. v0.29.0 分支焦点总览（原发布范围）

领域、MCP 与 CLI 的分页与输出契约见[架构文档第 6.33 节](architecture.md#633-v029x-分支焦点总览)。原标签覆盖分支焦点只返回后代、相对深度至少 1、局部状态计数、深度截断、同范围续页与跨页认领、缺失/非分支/归档与参数校验、只读快照；CLI 覆盖 JSON 单对象、焦点范围、同范围游标、人读与错误信封；MCP 覆盖可选参数与真实 stdio。**安装版实测发现原标签拒绝深度 0，游标也未绑定焦点，原测试没有覆盖这两项，因此不把它们计作 v0.29.0 验收。** 原发布记录见[v0.29.0 发布验证记录](evidence/v0.29.0-release-verification.md)。

## 26. v0.29.1 分支焦点总览契约补丁

安装版 `overview --branch ... --max-depth 0` 真实返回 `INVALID_ARGUMENT` 后，补丁把主干与焦点深度校验分开，增加概览专用绑定游标并同步 CLI/MCP 描述。`tests/test_tree.py`、`tests/test_cli_overview.py` 与 `tests/test_mcp.py` 补测试深度零只读分支头、主干拒绝零、跨焦点/模式/旧格式游标拒绝和 UUID 规范化续页；其它列表游标未改，仍 23 工具、schema v3、只读。没有保留失败测试先于实现的记录：先改实现，再新增并通过回归；v0.29.0 安装版缺口的失败证据与完全本地/发布/安装/真实树事实见[v0.29.1 发布验证记录](evidence/v0.29.1-release-verification.md)。

## 27. v0.30.0 列表续页游标范围绑定

领域实现用专用编码器把规范化查询范围与页偏移封装为不透明游标，`leaf_list`、`search` 与 `node_get` 的四个分节各自校验绑定后才恢复偏移。叶子队列绑定规范化状态、认领人、分支及归档选项；检索绑定不区分大小写的查询词、规范化类型集合、分支及归档；节点清单绑定规范化节点 ID、分节与归档选项。改变范围、跨节点/分节、用错入口或旧通用游标均以 `INVALID_ARGUMENT` 拒绝，`details.field` 指向游标参数，需从头分页；`limit` 可调整，稳定排序、过滤先后、脱敏字段、只读快照与权限保持。`tree_overview` 已是范围专用，`doc_revisions` 与 `event_list` 使用修订号/序号边界和方向，均不改为不透明范围游标。`tests/test_cursor_binding.py`、`tests/test_cli_leaves.py`、`tests/test_mcp.py` 等覆盖正反例；新增 MCP 回归是在实现完成后补跑，先红后绿的记录只适用于领域四个用例。完整仓库/文档/技能/发布与宿主边界见[v0.30.0 发布验证记录](evidence/v0.30.0-release-verification.md)。

## 28. v0.31.0 树总览续页的上下文绑定

`tree_overview` 的旧概览编码只携带页偏移和规范化分支焦点；调用方改变 `max_depth`、`include_archived` 或 `dormant_after_days` 时，旧偏移仍被接受，可能落到不同节点序列的任意位置。领域现构造包含规范化 `branch_id`（或 `null`）、`max_depth`、`include_archived`、`dormant_after_days` 的上下文，用统一范围编码器写入 `next_cursor`，读页前同时校验范围 `tree_overview` 与完整上下文，失败为 `INVALID_ARGUMENT`、`details.field=cursor`。`limit` 可调整；等价焦点拼写可续页；旧概览游标、旧通用游标和其它视图的游标不再兼收。响应字段、查询与脱敏行为、23 个工具和 schema v3 均不变。

先新增领域用例并实际观察到改深度、归档、休眠后仍错误成功，再更换实现；CLI/MCP 的正反例随后补齐并跑过，不能把这部分写成先红后绿。原有叶子、检索、节点范围绑定继续保留；`doc_revisions` 与 `event_list` 的方向和显式边界不变。完整本地回归、分发、安装、宿主及真实树回填见[v0.31.0 发布验证记录](evidence/v0.31.0-release-verification.md)。

## 29. v0.32.0 按不可变修订 UUID 直读

沉淀保存的 `source_doc_revision_id` 已是不可变修订主键，但此前 `TaskTree.doc_get(document_id, *, revision_no=None, include_archived=False)` 与 MCP/CLI 都要求先持有文档 ID；只拿来源引用回看正文要再枚举修订或猜修订号。现在 `doc_get` 的 `document_id` 可为 `None`，并新增可选 `revision_id`：只给 `revision_id` 时在同一只读事务中定位所属文档与修订号，再复用既有文档、归档、修订与响应查询；两个 UUID 同时给出时必须匹配，否则 `INVALID_ARGUMENT`、`details.field=document_id`。`revision_id` 与 `revision_no` 互斥，并用时以 `details.field=revision_id` 拒绝；两个选择器都缺时指向 `document_id`。非法 UUID 仍按参数错误，未知修订为 `NOT_FOUND`、实体 `document_revision`；归档由所属文档控制，仍须显式 `include_archived=true`。返回保持 `document`、`revision`、`latest_revision`、`is_latest` 与 `include_archived`，不修改正文、元数据或快照。

CLI-only `task-tree revision <revision_id> [path]` 复用同一个 `doc_get(revision_id=...)`，保留 `--include-archived`、`--json` 与既有错误信封；旧 `task-tree doc` 保持兼容。它仍是只读入口，不是新的 MCP 工具；MCP 仍为 23 个工具、schema v3，无新表、迁移或写入口。领域 `tests/test_documents.py` 先新增用例并实际观察到旧签名拒绝 `revision_id` 等失败，再完成实现；CLI `tests/test_cli_doc.py`、MCP `tests/test_mcp.py` 与技能契约在实现后补齐，不记为先红后绿。完整本地回归、分发、安装、宿主及真实树回填见[v0.32.0 发布验证记录](evidence/v0.32.0-release-verification.md)。

## 30. v0.33.0 节点祖先路径

`TaskTree.node_get` 顶层新增 `ancestors`，按根到直接父节点排序，每项仅含 `id`、`kind`、`title`、`archived_at`；根节点为空数组，目标自身不列入路径。归档目标的默认拒绝、显式 `include_archived=true` 与四个分页节保持，祖先自身归档标记不改变目标门禁。领域 `tests/test_tree.py` 与 CLI `tests/test_cli_show.py` 扩充行为断言，MCP `tests/test_mcp.py` 在真协议调用中核对有序摘要。实现、测试与文档同步完成；初始测试中的语法与错误预期未形成有效红测，故不记为先红后绿。完整本地回归、分发、安装与宿主边界见[v0.33.0 发布验证记录](evidence/v0.33.0-release-verification.md)。

## 31. v0.34.0 祖先摘要文档导航

`TaskTree.node_get` 返回的每个祖先现新增固定字段 `summary_document`。服务层沿父链取得祖先节点后，以 `documents.node_id` 和 `role='summary'` 左连接当前摘要，再取该文档最高 `revision_no` 的元数据；没有摘要时为 `null`，`material` 文档不参与。非空对象与节点 `documents.items` 的条目同形：`id`、`node_id`、`role`、`title`、`current_revision`、`content_sha256`、`created_by`、`created_at`、`revision_created_at`；不含正文，也不修改或自动刷新摘要。摘要改版后指针显示最新标题、修订号和哈希，调用方用返回的文档 ID 显式调 `doc_get`。归档分支只阻止默认正文读取，不妨碍祖先路径返回其自身归档标记与摘要元数据；`include_archived=true` 才可读归档摘要正文。

CLI `show --json` 透传同一字段；人读保留 `Ancestors:` 路径，并为有摘要的祖先逐行打印 `Ancestor summary: [kind; archived if applicable] 祖先标题 (祖先 ID) -> 摘要标题 (摘要 ID), revision N`，不输出正文。MCP `node_get` 说明同步但工具面仍为 23 个、无参数变化、schema v3，无新表、迁移、写入口或分页/游标变化。领域 `tests/test_tree.py` 新用例与既有归档用例在旧实现上实际失败，CLI `tests/test_cli_show.py` 的 JSON/人读断言也有效失败，随后实现通过；MCP `tests/test_mcp.py` 新增的真实协议正例与既有返回形状断言在实现后补齐并通过。完整本地回归、分发、安装及宿主边界见[v0.34.0 发布验证记录](evidence/v0.34.0-release-verification.md)。

## 32. v0.35.0 文档修订只读文本差异

`TaskTree.doc_diff(document_id, from_revision, to_revision, context_lines=3, max_lines=80, include_archived=False)` 在开启读事务前校验 ID、两个正整数修订号、`context_lines`（0–20）、`max_lines`（1–500）与布尔归档选项；事务内执行既有归档门禁，读取文档最新修订号及两个指定修订的标题和正文。未找到文档或任一修订为 `NOT_FOUND`，归档文档默认 `ARCHIVED` 且不泄漏正文。它用 `difflib.unified_diff` 比较按行切分的正文，返回固定 `document`、`latest_revision`、`from_revision`、`to_revision`、`context_lines`、`max_lines`、`changed`、`diff`、`total_lines`、`returned_lines`、`omitted_lines` 与 `truncated`。`changed` 只表示差异行非空；相同修订或同文异号可为空，文本无差异不代表元数据相同。方向严格按调用方的旧/新参数，不要求旧到新；截断只减少返回的差异行，不影响完整 `total_lines`，调用方应同时看 `truncated`。这不是语义判断、审查、合并、回滚或写入入口，不修改修订或写事件。

`tests/test_documents.py` 的领域用例先于实现加入，旧接口因无 `doc_diff` 有效失败；实现后覆盖定向/反向与增删行、上下文和无变更、相同修订及同文异号、未知修订、零/越界参数、归档默认拒绝与显式包含及只读边界。`tests/test_cli_diff.py` 在旧 CLI 上先因无 `diff` 命令而红，首版实现后的红测进一步发现差异列表把 `---`/`+++` 文件头误计为增删行；随后以差异行前缀统计修正，覆盖 JSON/人读、截断、必填与越界选项、缺库和含 `--json` 的参数错误不初始化及只读快照。MCP 的第 24 个只读工具 `doc_diff` 在核心实现完成后接入，`tests/test_mcp.py` 覆盖注册与 schema、正反比较、截断、非法参数、归档门禁和真实 stdio；技能更新后 `tests/test_skill.py` 补上 24 工具与只读 `diff` 契约。MCP 与技能回归属于实现后补齐，不记作先红后绿。发布、安装、宿主及真实树边界见[v0.35.0 发布验证记录](evidence/v0.35.0-release-verification.md)。

## 33. v0.36.0 完整产出与沉淀直读

`TaskTree.output_get(output_id, include_archived=False)` 与 `sediment_get(sediment_id, include_archived=False)` 在只读事务内按不可变主键直读单条记录。输出 getter 先校验 ID/布尔，再以固定列查询 `outputs` 并检查所属节点的归档状态；默认归档为 `ARCHIVED` 且 `details.node_id` 是该叶子，显式包含才返回 `{"output": {...}}`。返回不含 `claim_id`、fence 或幂等键，不拼装父节点。沉淀 getter 固定读取目标、来源节点、来源产出/修订 ID、完整摘要、创建者/时间，返回 `{"sediment": {...}}`；只查目标分支归档状态，不加载来源，也不因来源归档/升格隐藏；可空来源保持 JSON `null`。两者不写事件，仍 schema v3。

MCP `output_get`/`sediment_get` 是第25/26个工具，必填 ID 字符串、可选 `include_archived=False`；`_read_annotations` 使用完整记录读取描述。CLI `task-tree output OUTPUT_ID [PATH] [--include-archived] [--json]` 与 `sediment ...` 将领域结果交给人读函数或 JSON（保留领域字段并增加 command/version/workspace）；人读用不换行截断的文本块输出摘要，空摘要 `(empty)`，缺失引用/来源 `(none)`；领域错误沿同一信封，缺库不初始化。技能入口必须保留既有独立 CLI 名称与 `types` 说明，字节预算 ≤10000；本版恢复命令名并压缩措辞后为 9964 字节，详细规格在工具参考与恢复参考，不放宽预算。

测试新增 2 个领域、2 个 CLI 与 1 个 MCP 收集用例：完整多行摘要与引用、空摘要及可空来源、默认拒绝归档及显式包含、来源归档而目标活跃时沉淀仍可见、归档拒绝不泄漏、非法/未知 ID、只读快照、CLI 人读/JSON/缺库不初始化，以及 MCP 注册/参数/真实 stdio。领域/CLI 首轮因旧接口缺新方法/命令而有效失败；CLI 红测中夹具误将活跃证据置于归档分支，修正夹具后通过，未放宽归档门禁。MCP 与技能实现后补齐，不记为先红后绿。当前本地回归 Windows 排除 MCP **335 passed**、WSL2 完整 **352 passed**（含真实 stdio），Ruff 与格式通过；分发热装、宿主和回填边界见[v0.36.0 发布验证记录](evidence/v0.36.0-release-verification.md)。
