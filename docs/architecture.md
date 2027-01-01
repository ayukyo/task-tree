# task-tree 架构设计草案

| 项目 | 内容 |
| --- | --- |
| 文档状态 | 实现说明 v0.9；`v0.1.0` 至 `v0.16.2` 交付内核、只读视图、工作队列、审计筛选与许可证元数据；`v0.18.0` 至 `v0.51.0` 的增量见 §6，其中 `v0.51.0` 的叶子工作队列直接父分支标题见第 6.55 节；`v0.52.0` 为只读树总览顶层增加整棵所选范围可见子树叶子状态汇总 `scope_leaf_status_counts`（第 6.56 节）；`v0.53.0` 为叶子工作队列增加基于叶自身标题的 NFKC→casefold→NFKC 连续片段筛选 `title_contains`（第 6.57 节）；`v0.54.0` 为工作队列增加按当前有效租约的无有效认领筛选 `unclaimed`（第 6.58 节）；`v0.55.0` 为工作队列增加规范化标题升序排序 `sort=title`（第 6.59 节）；`v0.56.0` 为工作队列增加最早更新优先排序 `sort=updated_asc`（第 6.60 节），共 29 个工具；schema v3 与写路径不变；`v0.57.0` 为工作队列增加基于叶自身 `updated_at` 的半开更新时间窗筛选 `updated_since`/`updated_before`（第 6.61 节），仍共 29 个工具、schema v3 与既有写路径不变；`v0.58.0` 让终端工作队列人读在每个叶标题下显示叶自身 UTC `updated_at`（第 6.62 节），仍共 29 个工具、schema v3 与既有读模型不变；`v0.59.0` 为只读终端 `overview` 增加可选 `--show-activity` 人读行，直接展示每节点节点所在完整子树（含未显示及已归档后代）的已有最近活动时间，默认人读及 JSON/MCP/领域不变（第 6.63 节）；`v0.60.0` 为只读终端 `show` 增加可选 `--show-updated` 人读行，直接展示同一 `node_get` 结果已有的节点自身存储更新时间，不取子树活动汇总或派生完成时间，默认人读及 JSON/MCP/领域不变（第 6.64 节）；`v0.61.0` 为工作队列增加默认关闭的 `include_details` 返回投影，仅为当前页叶项按原样返回存储的 brief 与完成标准，不改筛选、排序、计数、分页、游标或写入（第 6.65 节）；`v0.62.0` 为只读叶子工作队列增加可选 `claimable` 筛选，仅保留当前有效状态为 `open` 且未归档的叶，不认领、不保留（第 6.66 节），仍共 29 个工具、schema v3；`v0.63.0` 为只读叶子工作队列顶层增加始终返回的匹配集五态计数 `status_counts`，按全部 AND 过滤后、分页前的匹配集计算，不改叶项、顺序、预算、游标或写入（第 6.67 节），仍共 29 个工具、schema v3；`v0.64.0` 为只读叶工作队列增加当前终态完成时间窗（第 6.68 节）；`v0.65.0` 为同一只读工作队列增加最早完成优先排序 `sort=closed_asc`（第 6.69 节）；`v0.66.0` 增加按当前有效认领租约到期上界筛选 `lease_expires_before`（第 6.70 节）；`v0.67.0` 增加按当前有效认领最早到期优先排序 `lease_expires_asc`（第 6.71 节），仍共 29 个工具、schema v3；`v0.68.0` 为只读叶子工作队列增加当前有效认领筛选 `claimed`（第 6.72 节），与 `unclaimed` 互斥、布尔值绑定游标，仍共 29 个工具、schema v3 与既有写路径不变；`v0.69.0` 为只读叶工作队列增加按直接父分支当前标题折叠值分组稳定排序 `sort=parent_title`（第 6.73 节），不改其他排序、筛选、字段、计数或写入；`v0.70.0` 为只读叶队列增加直接父分支当前标题片段筛选 `parent_title_contains`（第 6.74 节），只复用折叠匹配，不改变持久化、排序、计数或写入。 | `v0.71.0` 为只读叶队列条目新增节点存储创建时间 `created_at`（第 6.75 节），不改筛选、排序、其他字段、计数、分页或写入；`v0.72.0` 为只读叶队列增加默认关闭的 `include_ancestor_path` 当前页投影（第 6.76 节），仍 29 工具、schema v3，无写入；`v0.73.0` 仅将启用 `include_ancestor_path` 时的 CLI 人读 `path:` 行改为 UTF-8 JSON 字符串数组（第 6.77 节），领域/JSON/MCP 与写入不变 | 本版 `v0.73.1` 仅同步 CLI 祖先路径帮助并新增真实 `--help` 回归，见 §6.78。 本版 `v0.74.0` 增加叶子队列创建时间半开窗筛选，见 §6.79。 本版 `v0.75.0` 增加叶子队列按存储创建时间倒序且并列保留创建顺序的排序，见 §6.80。
| 更新日期 | 2027-01-02 |
| 适用范围 | v0.x 的组件边界、数据模型、并发协议、接口与分发方案 |
| 相关文档 | [需求文档](requirements.md) · [开发计划](development-plan.md) |

本文档描述系统的目标架构与已落地的实现边界。M1 的表结构、触发器、事件类型与错误码，以及 M3 新增的 schema v3 幂等表、搜索、归档/恢复、休眠/来源提示、JSON/Markdown 快照导出与受控导入已按第 5、6 节实装；MCP 工具面（第 7 节）与 SKILL 文件（第 8 节）已按 `v0.2.0` 落地，精确参数 schema 以运行中的 `tools/list` 与 [SKILL 工具参考](../skills/task-tree/references/tools.md) 为准。`v0.3.0` 补齐第 10.3 节的分发流水线、安装冒烟与默认关闭的 PyPI 可信发布配置；`v0.4.0` 仅在 `tree_overview` 的节点条目增加由现有有效认领派生的只读 `active_claim`（`actor`、`expires_at`）；`v0.4.1` 只校准工具安全注解与说明文字；`v0.5.0` 只新增读取侧的 `leaf_list` 工作队列；`v0.6.0` 只新增 CLI 侧的只读诊断 `doctor`（第 6.10 节）；`v0.7.0` 只新增 CLI 侧的终端工作队列视图 `leaves`（第 6.11 节），复用 `leaf_list` 而不新增 MCP 工具、表、状态或写路径；`v0.7.1` 只补齐第 8 节宿主可见技能文档中对该 CLI 的说明及文档回归测试；`v0.8.0` 只新增 CLI 侧的终端只读树总览 `overview`（第 6.12 节），复用 `tree_overview` 而不新增 MCP 工具、表、状态或写路径；`v0.9.0` 只新增 CLI 侧的终端只读知识检索 `search`（第 6.13 节），复用 `TaskTree.search` 而不新增 MCP 工具、表、状态或写路径；`v0.10.0` 只新增 CLI 侧的终端只读节点上下文 `show`（第 6.14 节），复用 `node_get` 而不新增 MCP 工具、表、状态或写路径；`v0.11.0` 只新增 CLI 侧的终端只读文档正文 `doc`（第 6.15 节），复用 `doc_get` 而不新增 MCP 工具、表、状态或写路径；`v0.12.0` 只新增 CLI 侧的终端只读修订目录 `revisions`（第 6.16 节），复用 `doc_revisions` 而不新增 MCP 工具、表、状态或写路径。`v0.29.0` 只扩展 `tree_overview` 的分支焦点与有界子树，不新增 MCP 工具、表或写路径；真实宿主验收状态、已验证边界与未验证项见[兼容性记录](compat.md)：`v0.1.0` 由 Cursor 与 Codex 完成多会话验收；`v0.2.0` 新工具与快照由两个独立 Codex 会话完成自举复测，Cursor 的 M3 复测被周配额阻断；`v0.3.0` 发布后 Claude Code 与 DSH 各补录一次 M3 单会话实测（未完成多会话支持性验收），见[v0.3.0 M3 真实宿主补测证据](evidence/v0.3.0-m3-host-retest.md)。安装、测试与 Python 用法见[开发与测试说明](development.md)。

## 1. 设计原则

1. **一个内核，两种接口，多家宿主。** 领域规则只实现一次；MCP 暴露可执行能力，SKILL 教 Agent 何时以及按什么顺序使用这些能力。
2. **内核强制，SKILL 引导。** 独占认领、fencing、修订冲突、幂等键冲突与不可变历史必须由内核与存储保证；SKILL 不承担安全职责，只负责行为流程。
3. **本地优先、进程无状态。** 每个宿主可启动自己的 MCP Server 进程；状态全部在本地数据库中，通过 SQLite 事务协调，不依赖常驻 daemon。
4. **追加便宜，改写谨慎。** 树生长、产出、沉淀、事件记录以追加为主；修改已有文档必须产生新修订并校验基准版本。
5. **不绑定执行器。** 内核不知道 Git、PR、IDE 或具体宿主；执行外部动作是 Agent 宿主的事，结果以产出引用记录回来。
6. **上下文经济。** MCP 面向 Agent，默认返回骨架、元数据与截断提示，不把整棵树或所有文档一次塞进上下文。

## 2. 架构总览

```mermaid
flowchart LR
    subgraph H1[宿主 A：例如 Claude Code]
        S1[SKILL：任务树使用协议] --> A1[Agent 会话 A]
    end
    subgraph H2[宿主 B：例如 Codex / DSH]
        S2[SKILL：任务树使用协议] --> A2[Agent 会话 B]
    end

    A1 -->|MCP stdio| P1[task-tree MCP Server 进程 A]
    A2 -->|MCP stdio| P2[task-tree MCP Server 进程 B]

    P1 --> C[领域内核 task_tree.core]
    P2 --> C
    C --> DB[(共享 SQLite WAL 数据库<br/>workspace/.task-tree/tree.db)]

    A1 -.宿主自身工具.-> W[代码仓库 / 文档 / 外部系统]
    A2 -.宿主自身工具.-> W
    W -.产出引用.-> C
```

没有单独的调度中心或队列：谁做什么由人和 Agent 通过读树、认领叶子自行决定；内核只保证同一叶子不会同时有两个有效执行者，并保存协作历史。

## 3. 分层与职责

| 层 | 组成 | 职责 | 不负责 |
| --- | --- | --- | --- |
| 宿主/Agent | Claude Code、Codex、DSH 等 | 理解用户意图，执行调研/编码/测试，决定使用哪些宿主工具。 | 不直接写数据库；不靠宿主私有语义保证一致性。 |
| 使用协议 | `skills/task-tree/SKILL.md` + 参考文档 | 触发时机、读树顺序、认领/续租/记录/沉淀/完成流程、失败与禁忌。 | 不替代内核校验；不硬编码某家宿主专属工具名。 |
| 接口层 | MCP Server（stdio） | 参数/输出 schema、actor 注入、错误映射、输出截断、协议版本握手。 | 不把业务规则写进 handler；不访问业务外部系统。 |
| 领域内核 | `task_tree.core`（纯 Python） | 结构、文档修订、认领租约、状态机、产出、沉淀、事件；事务边界与不变量。 | 不依赖 MCP SDK、宿主 API、Git 或网络。 |
| 存储 | SQLite（WAL）+ 迁移 | 持久化、唯一约束、外键、原子事务、崩溃恢复。 | 不做跨机同步或分布式共识。 |
| 外部执行器 | 宿主工具（Shell、编辑器、Git、CI…） | 实际修改文件、运行测试、创建 commit/PR。 | 内核不调用它们；只记录其产出引用。 |

## 4. 技术选型（暂定）

| 项 | 选择 | 理由与备注 |
| --- | --- | --- |
| 语言 | Python ≥ 3.10 | 团队熟悉；`sqlite3`、`datetime`、`json`、`uuid` 等足够实现内核；MCP 有官方 Python SDK。 |
| 核心依赖 | 仅标准库 | 领域逻辑可脱离 MCP 单测；避免 ORM 隐藏事务与并发语义，直接使用参数化 SQL。 |
| MCP 层 | 官方 Python MCP SDK `mcp 2.3.0`，stdio 传输；配套 `pydantic 2.14.4` | 只做薄适配；版本锁定在 `uv.lock`，测试覆盖工具 schema、结构化信封与真实 stdio 握手。 |
| 存储 | SQLite 3，WAL 模式 | 单文件、随工作区、跨平台、支持多进程并发读写；写入由事务串行化。 |
| 打包与分发 | `pyproject.toml` + `hatchling` + `uv` 构建/`uvx`；`v0.3.0` 支持从 Git 标签用 `uv tool install`/`uvx --from git+...` 安装；PyPI 可信发布工作流已配置但默认关闭，尚未配置上传 | `task-tree` 尚未在 PyPI 发布，`uvx --from task-tree` 当前不可用；标签分发与本地 wheel 已验证。 |
| 测试 | `pytest`（开发依赖） | 单元、事务/并发、迁移、MCP 协议 smoke、跨平台 CI。 |
| 许可证 | Apache-2.0（暂定，版权声明为 task-tree contributors） | 可在首次公开发布前调整。 |

## 5. 数据模型

### 5.1 实体关系

```mermaid
erDiagram
    projects ||--o{ nodes : "owns"
    nodes ||--o{ nodes : "parent of (branches only)"
    nodes ||--o{ documents : "attached to"
    nodes ||--o{ claims : "leaf claims"
    nodes ||--o{ outputs : "leaf-stage outputs"
    documents ||--o{ document_revisions : "immutable revisions"
    document_revisions ||--o{ sediments : "optional source"
    outputs ||--o{ sediments : "optional source"
    nodes ||--o{ sediments : "target / source"
```

每个项目恰好有一个主干根节点，由 `projects.root_node_id` 指向；其余节点属于该项目并形成父子树。

id 统一为不透明 UUID 字符串；时间统一为 UTC ISO-8601（毫秒精度，字典序可比较），由注入的 `Clock` 产生（测试用假时钟）。M1 已按以下表名与字段实装，M3 开发版迁移至 `schema_version=3`（新增幂等表与守卫）；后续字段变更通过新迁移完成，不改写既有迁移。

### 5.2 表设计与完整性约束（schema v3）

**`schema_migrations`**：已有迁移版本；数据库结构版本高于服务端支持版本时拒绝打开。

**`projects`**

| 字段 | 说明 |
| --- | --- |
| `id` | 项目 ID。 |
| `name` | 项目名称。 |
| `root_node_id` | 主干节点 ID（唯一）。 |
| `created_at` | 创建时间。 |

v0.1 一个数据库只放一个项目；保留项目表便于未来扩展多项目。

**`nodes`**：分支与叶子共用一张表，`kind` 区分。

| 字段 | 说明 |
| --- | --- |
| `id`, `project_id`, `parent_id` | 主键、所属项目、父节点；主干 `parent_id` 为空。 |
| `kind` | `branch` 或 `leaf`。 |
| `title`, `brief`, `done_criteria` | 标题（必填，trim 后非空）、简要说明、完成标准（仅叶子使用）。 |
| `status` | 仅叶子：`open` / `blocked` / `done` / `dropped`；分支必须为空。`in_progress` 不落库。 |
| `blocked_reason` | 仅 `blocked` 时必填。 |
| `origin` | 仅叶子：`adhoc` 或 `document`。 |
| `source_doc_id`, `source_revision`, `source_anchor` | 来源文档、固定修订号、可选锚点；`document` 来源时文档与修订必须存在。 |
| `fence_seq` | 该叶子历史上签发过的最大 fence，单调递增。 |
| `revision` | 节点元数据的乐观并发版本，每次 `leaf_edit` 等修改递增。 |
| `archived_at` | 仅分支使用；归档只写该分支自身标记、不改变子树数据，恢复只清自身标记；默认读取隐藏自身或祖先已归档的子树。 |
| `promoted_at` | 叶子升格为分支的时间，保留历史。 |
| `created_by`, `created_at`, `updated_at` | 归属与时间。 |

约束与说明：

- 子节点父级必须是 `branch`；叶子的 `status`、`done_criteria`、`origin` 等字段仅按叶子语义校验。`parent_id` 不能指向自身；跨行约束（父节点存在、未归档且为分支）在事务中校验。
- 主干是 `kind='branch'` 且 `parent_id IS NULL` 的特殊节点，不可归档、不可删除。
- 升格在同一事务中完成：清理过期未关闭的 claim、确认无未过期认领，`kind: leaf → branch`，叶子专用字段清空，`promoted_at` 记录，ID、文档、产出、沉淀与外键不变；旧任务状态留在事件历史中。
- 归档分支时写入 `archived_at`；节点是否“已归档”看自身或任意祖先是否归档。归档/恢复是 M3 已实装能力，只能经内核校验后执行。

**`claims`**

| 字段 | 说明 |
| --- | --- |
| `id` | 认领 ID。 |
| `leaf_id` | 被认领的叶子节点。 |
| `actor` | 持有者协作标签。 |
| `fence` | 本次认领的 fencing token，对同一叶子严格递增。 |
| `acquired_at`, `last_renewed_at`, `expires_at` | 取得、最近续租、到期时间。 |
| `released_at`, `release_reason` | 关闭时间与原因（释放、完成、放弃、过期被接手）。为空表示尚未显式关闭。 |

- 唯一约束 `(leaf_id, fence)`；部分唯一索引 `claims(leaf_id) WHERE released_at IS NULL`，从存储层保证一个叶子至多一行未关闭认领。
- **有效认领** = `released_at IS NULL AND expires_at > now`。被接手时，旧行在同一事务里关闭（`release_reason='expired'`），再插入新行。
- claim 记录永久保留；叶子升格为分支后不能新增 claim，历史 claim 仍在。
- 不把 lease 放内存；任何进程只需读库即可判断持有者与到期时间。

**`documents` / `document_revisions`**

- `documents`：`id`、`node_id`、`role`（`material` / `summary`）、`created_by`、`created_at`。仅分支（含主干）可创建 `summary`，叶子只允许 `material`；部分唯一索引保证每个节点至多一个 `summary` 文档；普通资料不限数量。
- `document_revisions`：`id`、`document_id`、`revision_no`（从 1 递增）、`title`、`content`、`content_sha256`、`note`（修订说明，可选）、`created_by`、`created_at`；唯一约束 `(document_id, revision_no)`。
- 标题与正文都属于修订内容，因此改标题同样产生新修订。当前修订 = 最大 `revision_no`。历史修订不可更新或删除（由内核无相应语句 + SQLite 触发器双重保证）。

**`outputs`**

| 字段 | 说明 |
| --- | --- |
| `id`, `node_id` | 产出 ID 与产生它的叶子节点（升格后保留同一节点 ID，成为该节点叶子阶段的产出）。 |
| `kind`, `title`, `summary`, `ref` | 类型（开放文本，文档给出常用值如 `note`/`document`/`link`/`commit`/`pr`/`file`/`test-report`）、标题、可选摘要、可选外部引用文本。 |
| `created_by`, `created_at` | 归属与时间；可记 `claim_id` 作为产生凭据。 |

产出只追加，不改写、不删除；内核不解析或访问 `ref` 指向的内容。

**`sediments`**

| 字段 | 说明 |
| --- | --- |
| `id` | 沉淀条目 ID。 |
| `target_node_id` | 接收知识的分支或主干（必须未归档）。 |
| `source_node_id` | 来源叶子节点。 |
| `source_output_id`, `source_doc_revision_id` | 二选一：来源产出，或来源叶子上某文档修订；`CHECK` 约束恰有一个非空且外键匹配来源叶子。 |
| `summary` | 必填的沉淀摘要：为什么这条知识值得进入目标节点。 |
| `created_by`, `created_at` | 归属与时间。 |

只追加；不修改目标节点任何文档。摘要是沉淀记录自身的内容，不是对被沉淀正文的自动改写。

**`idempotency_keys`（schema v3）**

| 字段 | 说明 |
| --- | --- |
| `project_id`, `actor`, `operation`, `idempotency_key` | 四列联合主键：同一项目、同一 actor、同一写操作、同一个键只允许一条记录；`operation` 为 `output_add` 或 `sediment_add`。 |
| `request_hash` | 规范化请求参数的 SHA-256；重放时若同一键的请求哈希不同，返回 `IDEMPOTENCY_CONFLICT`，不执行写入。 |
| `result_json` | 首次成功写入时生成的冻结结果数据；重放直接返回它，不再插入产出/沉淀。 |
| `created_at` | 首次记录时间。 |

幂等记录与业务写入（产出或沉淀及其事件）在同一事务提交；失败回滚不留下键。表只允许插入，SQLite 触发器禁止更新与删除，内核没有改写路径。`output_add` 的请求包含叶子、认领凭据与产出字段；`sediment_add` 的请求包含目标、来源、来源引用与摘要；两者都把规范化后的摘要等参数纳入哈希。重放先于当前凭证/状态校验，因此网络超时后用同一组参数重试可拿回首次结果；但用同一键提交不同参数会被 `IDEMPOTENCY_CONFLICT` 拒绝。

**`events`**

`seq`（自增主键）、`project_id`、`type`、`actor`、`entity_type`、`entity_id`、`payload_json`、`created_at`。M1 事件类型为：`project.initialized`、`branch.created`、`leaf.created`、`leaf.edited`、`leaf.blocked`、`leaf.reopened`、`leaf.promoted`、`document.created`、`document.revised`、`leaf.claimed`、`leaf.renewed`、`leaf.released`、`leaf.finished`、`output.created`、`sediment.created`。只追加；`payload_json` 保存变更要点与前后状态，不重复保存整篇文档正文。用于审计、历史展示与后续排障，不要求仅靠事件重建整个数据库（修订表本身已保存全部历史正文）。

**完整性守卫**：迁移 1 建立基表、外键、部分唯一索引与 CHECK；迁移 2 增加 SQLite 触发器作为内核校验之外的第二道防线；迁移 3 新增 `idempotency_keys` 表并增加禁止更新/删除幂等记录的触发器。项目不可改删、节点不可物理删除且身份列（`id`/`project_id`/`parent_id`/创建信息）不可变、分支不可降级为叶子、`documents`/`document_revisions`/`outputs`/`sediments`/`events`/`idempotency_keys` 不可更新或删除、认领历史不可删除且关闭后不可重开。触发器还校验新建子节点的父级必须是同项目未归档分支、`summary` 文档只能挂在分支、修订号连续递增、新叶子从 `fence_seq=0` 开始、认领的叶子与 fence 匹配、升格时叶子专用字段已清空，以及产出/沉淀的来源确实属于声明节点。内核同时执行面向调用方的业务校验并返回稳定错误码；触发器错误只作为存储层兜底。

### 5.3 有效状态推导

```text
if kind == leaf:
    if status in {blocked, done, dropped}: 展示该状态
    elif 存在有效认领:                     展示 in_progress
    else:                                  展示 open
else:
    branch 无任务状态
```

因此租约到期后无需后台任务“把状态改回 open”：有效认领一失效，叶子自动显示为 `open` 并可被认领。所有查询与写入判断使用同一时钟与同一事务快照。

归档与休眠是叠加在上述任务状态上的可见性/导航信息：归档隐藏整棵子树，但不把叶子改成完成或放弃，也不改变认领的存储；休眠（`dormant`）由节点子树的最近活动时间与请求阈值按需派生，默认 30 天，仅作提示且不阻止认领。文档来源叶子可附带 `source_update`，比较固定来源修订与文档最新修订并提示 `stale`，不自动改写叶子来源。

## 6. 并发与一致性协议

### 6.1 SQLite 配置

- 打开时设置 `journal_mode=WAL`、`foreign_keys=ON`、`busy_timeout`（默认 5,000 ms，可配置）；持久性优先，M1 保持 `synchronous=FULL`；尚未做放宽持久性的基准，后续调整必须记录测量依据。
- 只支持本地磁盘工作区；WAL 不保证在多数网络共享文件系统上可靠，v0 不对此作承诺。
- 每个写操作是一个独立事务，统一使用 `BEGIN IMMEDIATE` 预先获得写锁后再读取判断，避免“先读后写”的竞态；读操作使用只读事务/普通 SELECT。
- 锁等待超时返回稳定错误 `STORE_BUSY`，提示客户端稍后重试；不静默丢失写入。
- 领域服务函数接收 `Clock`；生产环境使用系统 UTC 时钟，测试注入假时钟以验证到期边界，不需要真实等待 30 分钟。
- v0 以同一数据库所在机器的系统 UTC 墙钟判定租约，不提供跨机时钟仲裁；系统时钟大幅回拨可能延长租约，这是已知边界，若实际出现风险再评估单调时间或数据库侧策略。

### 6.2 认领（`leaf_claim`）事务步骤

输入：`leaf_id`、可选 `lease_seconds`；actor 由服务端配置注入。

```text
BEGIN IMMEDIATE
now = clock.now()
node = SELECT * FROM nodes WHERE id = leaf_id
校验：节点存在；kind == leaf；自身及祖先未归档；base status == open
existing = SELECT * FROM claims WHERE leaf_id = ? AND released_at IS NULL
if existing 且 existing.expires_at > now:
    ROLLBACK → CLAIM_HELD（返回持有者 actor 与 expires_at；不返回其 claim_id/fence）
if existing（已过期）:
    UPDATE claims SET released_at = now, release_reason = 'expired' WHERE id = existing.id
fence = node.fence_seq + 1
UPDATE nodes SET fence_seq = fence, updated_at = now WHERE id = leaf_id
INSERT claims(id, leaf_id, actor, fence, acquired_at=now, last_renewed_at=now, expires_at=now+ttl)
INSERT events('leaf.claimed', ...)
COMMIT
返回 claim_id、fence、expires_at、lease_seconds
```

`lease_seconds` 默认 1,800 秒（30 分钟），范围为 60 秒至 24 小时（86,400 秒）；所有校验与写入在同一 `BEGIN IMMEDIATE` 事务内。并发调用被 SQLite 写锁串行化，后到者看到前者的有效认领并得到 `CLAIM_HELD`。

### 6.3 续租、释放、完成与交付写入

- **凭证**：后续调用携带 `claim_id`、`fence`（以及 `leaf_id`）；服务端使用自身 actor。校验条件：claim 存在、属于该叶子、`fence` 一致、`actor == claim.actor`、`released_at IS NULL`、`expires_at > now`。任何不满足都不得写入，并映射到稳定错误码（见 6.6）。
- **`leaf_renew`**：`BEGIN IMMEDIATE`，校验凭证；把 `expires_at` 设为 `now + ttl`（可指定不超过上限的新租期），更新 `last_renewed_at`，写事件。已过期的租约不能续租，必须重新走 `leaf_claim` 并重新阅读状态。
- **`leaf_release`**：校验凭证；关闭 claim（`release_reason='released'`），叶子基态仍为 `open`，立即可被任何人重新认领（获得新 fence）。
- **`leaf_finish(outcome=done|dropped, closing_note?)`**：校验凭证；同一事务把节点 `status` 设为 `done` 或 `dropped`、关闭 claim，写事件与收尾说明。完成后不存在有效认领；旧凭证永久失效（该行已关闭）。
- **`output_add`**：校验凭证；插入产出与事件。凭证无效时不写入任何数据。可选 `idempotency_key` 启用重试保护，语义见 6.7 与表定义。
- **`leaf_block` / `leaf_reopen`**：`leaf_block` 仅允许作用于基态为 `open` 且无未过期有效认领的叶子，写入 `blocked` 与必填原因；存在有效认领时返回 `HAS_ACTIVE_CLAIM`。`leaf_reopen` 把阻塞叶子解除为 `open`，或把 `done`/`dropped` 叶子显式重新打开为 `open`；回到 `open` 时清空 `blocked_reason`，但不改写历史，也不重置 `fence_seq`，后续执行仍需重新 `leaf_claim`。两类操作不需要现有认领凭证，但都记录 actor 与事件。
- **`sediment_add`**：不要求有效认领（历史成果在认领结束后仍可沉淀）；校验来源属于指定叶子、目标为未归档的分支/主干，写沉淀与事件。归属记录为当前 actor，不修改目标节点正文。可选 `idempotency_key` 启用重试保护，语义见 6.7。
- **不做自动续租**：服务端没有后台线程替 Agent 续租。长任务由 SKILL 指导 Agent 在到期前显式续租；这是对执行者的诚实约束，也避免失联进程被服务端“保活”。
- **v0 不支持提前强制抢占**：未过期租约只能由持有者释放或完成。需要人工解锁的场景先作为后续需求评估，不提供绕过 fencing 的默认后门。

### 6.4 文档修订（CAS，不锁整棵树）

```text
BEGIN IMMEDIATE
doc = SELECT ... FROM documents WHERE id = doc_id
current = SELECT MAX(revision_no) FROM document_revisions WHERE document_id = doc_id
if current != base_revision:
    ROLLBACK → REVISION_CONFLICT（返回 latest_revision，不返回/不覆盖正文）
INSERT document_revisions(document_id, current+1, title, content, sha256, note, actor, now)
INSERT events('doc.revised', ...)
COMMIT
```

- 数据层唯一约束兜底：两个相同基准的并发修订不可能同时成功。
- 修订是不可变值；任何“更新”都是新行。`doc_create` 若节点已有 `summary` 文档，应返回冲突并提示修订已有摘要。
- `doc_create` 为叶子创建 `summary` 时返回 `INVALID_ARGUMENT`（叶子只支持 `material`）。文档创建与修订不校验 claim 凭证：内核不做角色权限控制，SKILL 中的“先得到授权再更新摘要/主干”是团队治理规范，不是内核强制。
- 追加类操作（新增分支/叶子、产出、沉淀、事件）不修改父节点正文，不需要锁住父分支，只校验父节点存在、类型与归档状态；因此不同叶子、不同分支之间可以并行，冲突范围仅是同一条记录或同一叶子。

### 6.5 归档与升格

- **升格**：`BEGIN IMMEDIATE`；确认是叶子、清理过期未关闭 claim、确认无未过期认领，否则 `HAS_ACTIVE_CLAIM`；把 `kind` 置为 `branch` 并清空叶子专用字段，写事件。不触碰文档、产出、沉淀来源与 claim 历史。
- **归档**（M3 已实装）：仅分支且非主干；查询该分支子树内是否存在未过期的有效认领，有则 `HAS_ACTIVE_CLAIM`；否则写入该分支 `archived_at` 并写事件。默认读取隐藏已归档子树；恢复只清除该分支自身 `archived_at`，祖先与后代的归档状态各自保留，因此恢复后可能仍因祖先已归档而不可见/不可写。归档重复调用幂等返回已归档节点；对自身未归档但祖先已归档的分支写入归档返回 `ARCHIVED`。

### 6.6 稳定错误码（已实装）

| 错误码 | 触发场景 | 客户端应做什么 |
| --- | --- | --- |
| `INVALID_ARGUMENT` | 参数缺失/格式非法、标题为空等。 | 修正参数后重试。 |
| `INVALID_NODE_KIND` | 操作要求的节点类型不符，例如对分支执行仅限叶子的认领/编辑。 | 重新读取节点类型并选择正确工具。 |
| `INVALID_STATE` | 当前状态不允许该转换，例如对非阻塞叶子解除阻塞、对已认领叶子修改元数据等。 | 重新读取有效状态，按允许的转换操作。 |
| `NOT_FOUND` | 节点、文档、修订、产出等不存在。 | 重新读取，不要重复盲写。 |
| `CLAIM_HELD` | 叶子已有未过期有效认领。 | 停止重试；查看持有者与到期时间，改做其他叶子或等待。 |
| `NOT_CLAIMABLE` | 叶子被阻塞、已完成/放弃、已归档，或节点不是叶子。 | 重新读取状态；需要时先解除阻塞/重新打开。 |
| `INVALID_CLAIM` | claim_id/fence/leaf 不匹配，或 actor 不一致。 | 重新读取叶子与凭证，不要猜测。 |
| `CLAIM_EXPIRED` | 凭证所属租约已过期（尚未被接手或已关闭）。 | 停止旧交付写入；重新认领并重读树。 |
| `FENCE_STALE` | 凭证已被更新的认领取代或已释放/结束，属于旧执行者。 | 停止写入，视为失去执行权；不要原样重放。 |
| `REVISION_CONFLICT` | 文档修订基准号过期。 | 读取最新修订，人工合并内容后再提交新修订。 |
| `NODE_REVISION_CONFLICT` | 叶子元数据编辑基准号过期。 | 读取最新元数据后重试。 |
| `HAS_ACTIVE_CLAIM` | 升格、阻塞或归档时仍有有效认领（归档检查整个分支子树）。 | 先完成或释放相关认领。 |
| `ARCHIVED` | 目标节点或祖先已归档。 | 恢复分支后再操作。 |
| `CYCLE_DETECTED` | 依赖关系成环（P1 预留，M1 尚未提供依赖功能）。 | 调整依赖。 |
| `SCHEMA_TOO_NEW` | 数据库结构版本高于当前服务端支持版本。 | 升级 task-tree；不要用旧版本写入或尝试降级数据库。 |
| `SNAPSHOT_INVALID` | 快照 JSON 无法解析、格式/结构/字段/时间戳/引用/生命周期不变量不合法，或完整性摘要不匹配，或恢复写入被数据库约束拒绝。`details.path` 指出定位信息。 | 不要把损坏或被改动的快照静默导入。重新导出或向提供者索取原始快照；不要手改摘要后尝试绕过。目标工作区未发布半成品。 |
| `SNAPSHOT_TOO_NEW` | 快照 `format_version` 高于当前 task-tree 支持的版本（当前为 1）。 | 使用支持该快照版本的较新 task-tree；不要用旧版强行导入或降级快照。 |
| `STORE_BUSY` | 数据库写锁等待超时。 | 短暂退避后重试同一操作；交付写入仍需重新校验凭证。 |
| `STORAGE_ERROR` | 未预期的本地存储/SQLite 故障。 | 保留现场并查看服务端日志；不要假定操作成功，先重新读取再决定。 |
| `IDEMPOTENCY_CONFLICT` | 同一 actor 用同一幂等键提交了与首次成功请求不同的参数。 | 读取已有产出/沉淀确认首次结果；不要改写历史，确需不同结果时用新键并说明。 |

MCP 层把领域错误映射为工具调用的结构化错误结果（如 `isError: true` 的 JSON 内容），不通过解析人类可读文案判断错误类型；未知内部错误返回通用错误并记录日志，不泄露文件路径或堆栈给模型。

### 6.7 搜索、归档与幂等实现（M3 开发版已实装）

- **搜索 `search`**：在单个读事务内按固定顺序检索节点标题/说明、每篇文档的当前修订（标题与正文）、产出（标题与摘要）和沉淀摘要；不区分大小写，查询最长 200 字符，最少 1 个非空白字符。文本归一化使用 Unicode `casefold`，中文子串匹配直接生效。节点或文档/产出/沉淀所属节点被归档时默认隐藏（判断自身或祖先归档）；`include_archived=true` 时包含，但归档分支及其后代不提供写入或认领。命中返回类型、节点 ID、可选文档/产出/沉淀 ID、标题、有界片段与截断标记，不返回完整长正文。结果按节点→文档→产出→沉淀的固定类型顺序排列，游标为不透明偏移量；跨页期间若有新写入，偏移分页不保证同一快照，需要强一致遍历时应重新查询。每次响应最多 50 条，默认 20 条。`v0.13.0` 起可选 `types` 只保留指定类型：必须是非空容器（领域接受 list/tuple/set/frozenset），元素仅限 `node`、`document`、`output`、`sediment`；去重后按固定类型顺序规范化，省略/`None` 等于全部四类，空集合/未知值/错误类型返回 `INVALID_ARGUMENT`。类型过滤在全部命中收集之后、分页切片之前，响应新增规范化 `types`；`total_matches`、`truncated` 与 `next_cursor` 只针对过滤后的集合，未过滤时行为与旧版一致。`v0.18.0` 另增可选 `branch_id`（CLI `--branch`）：仅保留该分支自身及所有后代节点的命中，类型过滤与之取交集，并先于分页；不存在的分支为 `NOT_FOUND`，叶子或主干不是该参数的有效分支范围并返回 `INVALID_NODE_KIND`，归档分支自身或祖先归档时默认 `ARCHIVED`，显式包含不会越过子树。
- **归档/恢复**：`branch_archive` 与 `branch_restore` 只接受分支；主干不可归档；归档前在同一 `BEGIN IMMEDIATE` 事务中检查该分支自身与全部后代的未关闭且未过期认领，存在则 `HAS_ACTIVE_CLAIM`。归档只更新目标分支的 `archived_at` 与时间并写事件，不修改任何叶子状态、文档或认领行；`branch_restore` 只清除目标分支自身标记。所有读写统一以“自身或任意祖先已归档”判断隐藏/拒绝写入；已归档节点只读访问需显式 `include_archived`。
- **休眠、认领与来源提示**：`tree_overview` 返回的节点条目带 `archived`、`dormant`、`last_activity_at` 与 `active_claim`；`active_claim` 对当前未释放且未过期的叶子认领返回 `{actor, expires_at}`，其他节点为 `null`，不暴露 `claim_id` 或 fence，也不因分页而遗漏页内节点的认领信息。`node_get` 返回 `source_update` 而不重复计算休眠。总览的 `sort=recent` 与叶子队列的 `sort=updated` 是不同口径：前者使用整棵子树汇总时间，后者只排序叶自身节点 `updated_at`，不读取该映射也不写回时间。最近活动时间为节点子树中以下时间的最大值：各节点的 `updated_at`，认领的获取/续租/释放时间，文档修订、产出与沉淀的创建时间（沉淀同时计入目标与来源节点）；汇总覆盖完整子树，不受概览深度或分页影响。仅非主干、自身及祖先均未归档、子树内无有效认领且最近活动距今不少于 `dormant_after_days` 的分支标记 `dormant=true`；主干、叶子、已归档分支及子树内仍有有效认领的分支始终 `false`。`dormant_after_days` 默认 30、范围 1–3650，是只读派生值，不落库。`v0.46.0` 起 `tree_overview(..., sort="created"|"recent")` 可让同级兄弟按整棵子树的上述最新活动降序；仅改变每层兄弟入队顺序，仍父先于子广度优先，计数、深度、分页、休眠与归档派生不变，`sort` 进入响应与游标上下文（第 6.50 节）。`node_get` 对固定到来源文档的叶子（`origin=document`）返回 `source_update`，包含来源文档、锚定修订、最新修订、最新标题与创建时间及 `stale`（最新修订号大于锚定修订号）；内核不改变来源或任务状态。
- **幂等写入**：`output_add` 与 `sediment_add` 在写事务内先按 `(project_id, actor, operation, idempotency_key)` 查记录：存在且请求哈希一致则直接返回首次的 `result_json`（不再做当前凭证/归档/来源校验，也不再写事件）；存在但哈希不同则 `IDEMPOTENCY_CONFLICT`；不存在才校验凭证/来源、写入业务行与事件并保存幂等记录。请求哈希是规范化 JSON 的 SHA-256，`output_add` 纳入叶子、认领、fence、kind、标题、摘要与引用，`sediment_add` 纳入目标、来源、摘要与两类来源引用之一（不含时间戳与 actor；actor 是键的一部分）。键为去除首尾空白后 1–128 个字符的单行文本，不允许控制字符，不可跨 actor/项目共享；首次失败回滚不占键。若业务写入后事务提交前中断，SQLite 原子性保证两者都不存在，客户端可用同键安全重试；提交成功后的重试得到首次结果，不重复追加。该保证只覆盖这两个追加操作，不扩展成通用命令去重。

### 6.8 快照导出、导入与恢复（M3 开发版已实装，仅 CLI / Python）

- **载体与边界**：快照由 [`src/task_tree/snapshot.py`](../src/task_tree/snapshot.py) 定义信封、校验与 Markdown 渲染，由 `TaskTree.export_snapshot()` / `export_markdown()` / `TaskTree.import_snapshot(...)` 和 `task-tree export` / `task-tree import` 暴露；**不属于 MCP 工具面**（`v0.2.0` 时工具面为 20 个，当前为 21 个）。它用于审阅、归档和手工搬运，不做远端同步、在线合并、加密或访问控制。
- **JSON 信封 v1**：顶层固定为 `format="task-tree-snapshot"`、`format_version=1`、`exported_at`（带时区时间）、`generator={"name":"task-tree","version":"<包版本>"}`、`data` 与 `integrity={"algorithm":"sha256","digest":"<64 位十六进制>"}`。摘要为去掉 `integrity` 后整个信封的规范化 JSON（UTF-8、键排序、无多余空格）的 SHA-256；能发现传输损坏或内容不一致，但不防持有密钥/可重算摘要有意伪造的提供者。`format_version>1` 返回 `SNAPSHOT_TOO_NEW`。
- **导出内容**：`export_snapshot()` 在单个读事务中读取 `project`、`nodes`、`documents`、`document_revisions`、`claims`、`outputs`、`sediments`、`events`、`idempotency_keys` 全部行，不裁剪历史、不隐藏归档、不脱敏。节点按主干先序排列（同级按 `created_at, id`，形成确定顺序），其它表按稳定顺序输出；若存在从根不可达的节点仍原样导出，由导入校验拒绝，不会静默丢弃。快照中的活动认领保留真实 `claim_id`、`fence` 与租约时间，因此 JSON 属于敏感文件；Markdown 刻意省略这些凭证。导出是时点一致性视图，不是持续热备份。
- **导入流程与原子性**：`import_snapshot(target, actor=..., snapshot=...)` 先校验 actor 与快照，再拒绝已有工作区的覆盖：目标路径是文件、已有数据库（即使不是合法 SQLite）或非法目录时分别报错且不删除任何文件；合法目标在新目录中构造 `.task-tree/.tree.db.import-<随机>.tmp`，在单个事务中按外键顺序写入所有表并核对 `PRAGMA foreign_key_check`，成功关闭/检查点后通过原子发布（POSIX 硬链接后删临时名；Windows 不覆盖重命名）变成最终 `.task-tree/tree.db`；任何失败都清理临时数据库、WAL/SHM 与本次新建的目录，不留下半初始化工作区。并发下若目标在发布前被别人创建，仍拒绝覆盖。已有目录但尚无 `.task-tree` 时允许在其中全新初始化；目标目录本身不存在时会创建它。
- **校验层次**：严格检查顶层字段集合、`format`/版本、生成器信息、UTC 时间与摘要；每张表的字段集合、类型、可空性与时间戳；项目根唯一且为正根分支、节点唯一/父子引用/可达且无环/分支与叶子字段及生命周期标志；文档唯一摘要角色、修订号从 1 连续且正文哈希匹配；认领 fence 连续、单叶至多一个未关闭认领、关闭时间/原因与叶子状态匹配；产出和沉淀的来源引用、归属与 actor 关系；事件序号与实体引用；幂等记录的键、请求/结果 JSON 与操作类型。校验通过后 SQLite 约束与触发器仍是最终防线。错误带 `details.path`，不回显整份快照。
- **恢复语义**：所有行（包括历史修订、已关闭/仍有效认领、事件、幂等记录、归档标记、升格标记、来源锚点、fence 计数与时间戳）按快照值保留；不重写历史归属 actor、不重新生成 ID、不按导入时刻重算过期或归档。因此恢复后仍有效的原认领凭证可继续使用（前提仍是其 actor 持有凭证），换机器也不自动续期；过期租约按快照时点不复活，接手前仍需正常认领。导入只做整库恢复，不支持部分实体合并或把快照合入现有项目。
- **Markdown 审阅稿**：`render_snapshot_markdown(validate_snapshot(...))` 生成单文件审阅稿：头部含格式、导出时间、生成器、项目 ID、快照 SHA-256 与计数；Tree 区按主干层级展示标题、类型、有效叶子状态（`in_progress` 按 `exported_at` 对活动认领派生，显示 actor/过期时间但不显示认领 ID）、说明、验收标准、阻塞原因与子项计数；Documents 区只展示每篇文档当前最新修订的标题/正文与元信息；Outputs/Sediments 区展示产物与沉淀摘要。旧修订、认领令牌、事件与幂等记录不出现在 Markdown，**不能用于导入**。Markdown 模板将标签折叠为单行，但文档正文按原文输出，渲染方应继续按不可信内容处理链接/HTML。

### 6.9 叶子工作队列（v0.5.0）

- **只读派生**：`leaf_list` 在单个读事务中按节点创建顺序（`created_at, rowid`）枚举叶子，沿用 `effective_status` 的有效认领派生规则：只有未释放且未过期的租约才算 `in_progress` / 当前认领人，因此租约过期后无需写库，列表就回到 `open` 且不再归属原 actor。可选 `sort` 默认 `created` 保持该顺序；`updated` 在筛选后、分页前仅按每个叶自身 `updated_at` 降序稳定排序，时间相同回退创建顺序；`closed` 在筛选后、分页前把当前 `done`/`dropped` 且派生 `closed_at` 非空的叶按完成时间降序置前，其余项按创建顺序列后，终态并列与后一组保留创建顺序（见第 6.52 节）。它们不是子树活动，不重算或写回时间，不改变筛选集合与计数。续读游标绑定规范化排序。它不续租、不认领、不改变任何节点、认领或事件。
- **AND 过滤**：`status` 接受 `open`、`in_progress`、`blocked`、`done`、`dropped`；`claimed_by` 是精确 actor 单行文本，只命中当前有效认领；`branch_id` 必须是已存在的分支，命中其自身及所有后代中的叶子（不要求直属）。三组条件同时给出时取交集；不存在的分支 ID 返回 `NOT_FOUND`，非分支返回 `INVALID_NODE_KIND`。
- **归档边界**：自身或祖先已归档的叶子默认隐藏；传入的 `branch_id` 自身或祖先已归档时默认返回 `ARCHIVED`，`include_archived=true` 才能读取该子树及归档叶子。归档只是可见性与写入边界，不把叶子状态改成 `dropped`，也不从历史中删除。
- **稳定分页与有界字段**：`limit` 默认 50、范围 1–200，游标是不透明偏移量；响应含 `leaves`、`total_matches`、`limit`、`filters`、`sort`、`truncated` 与 `next_cursor`。每项只含 `id`、`parent_id`、`title`、`effective_status`、`blocked_reason`、`revision`、`archived`、`active_claim`（仅 `actor`/`expires_at` 或 `null`）、`updated_at` 与派生 `closed_at`，不返回文档正文、完成标准、事件、历史或任何 `claim_id`/fence。和搜索一样，跨页期间有新写入时偏移分页不保证同一快照。

`v0.14.0` 在同一只读 `leaf_list` 增加可选 `statuses` 列表（MCP/领域），CLI `--status` 可重复。合法值按 `open`、`in_progress`、`blocked`、`done`、`dropped` 固定顺序去重；与 `claimed_by`、`branch_id` 仍按 AND 组合，过滤先于游标分页。旧单 `status` 参数保留；与 `statuses` 并用、空/未知列表返回 `INVALID_ARGUMENT`。filters 始终给出规范化 `statuses`（旧单 status 为其单项数组），不新增表、状态或写路径。

### 6.10 只读工作区诊断（v0.6.0，仅 CLI）

- `task-tree doctor [path] [--json]` 面向维护者与排障 Agent，在正常运行 `TaskTree.open` 或 MCP 之前核验已有工作区。它刻意不通过会初始化、自动迁移的 `TaskTree`/`Database` 入口，而是直接以 `mode=ro`、`query_only` 与只读事务打开现有 SQLite；没有 `-wal`/`-shm`/`-journal` 边车时使用 `immutable=1` 防止在静止 WAL 库上新建空边车。存在活动 WAL 时仍走普通只读连接以读取最新已提交帧。
- 检查项为 `workspace`、`database`、`schema`、`integrity`（`PRAGMA integrity_check`）、`foreign_keys`（`PRAGMA foreign_key_check`）和 `project`（唯一项目行、主干存在且为 root branch）；还从 `nodes` 读取分支、叶子与归档节点总数。报告含 `read_only=true`、`supported_schema_version`、可获得的 `schema_version`、`checks`、`summary`、`status=healthy|warning|unhealthy` 与 `ok`。旧 schema 是 warning，当前 schema 是 ok，高于支持版本或无 schema 是 error；warning 或 healthy 退出 0，存在 error 时退出 1。
- `path` 省略时依次使用 `TASK_TREE_WORKSPACE` 或当前目录。目录或数据库缺失时只报告错误，不会创建目录、初始化数据库或触发迁移；它不执行修复、备份、解锁或业务写入。`--json` 输出单对象，人类可读模式逐项显示 `OK/WARN/ERR`、提示与汇总。doctor 是运维辅助入口，不是新的领域工具或健康保障；active WAL 下只读连接仍可能由 SQLite 更新共享内存边车，不承诺文件系统零副作用，但任务数据库内容不变。

### 6.11 终端工作队列视图（v0.7.0，仅 CLI）

- `task-tree leaves [path]` 是第 6.9 节 `leaf_list` 的终端适配层，不重复实现状态派生或过滤：状态、认领人、分支子树、归档边界与稳定分页均来自同一领域调用。默认人读输出仅显示有限行：项目与 schema、筛选条件、已显示/总匹配数、每个叶子的 ID、有效状态、归档标记、当前有效认领人/到期时间、标题，存在阻塞时再显示原因；被截断时给出 `next cursor`。
- `--json` 输出机器可读对象：`command="leaves"`、CLI `version`、解析后的 `workspace`、`project`、`schema_version`、`leaves`、`total_matches`、`limit`、`filters`、`sort`、`truncated`、`next_cursor`；领域参数错误沿用 `{"ok": false, "error": {...}}` 信封与退出码 1。`--status`、`--claimed-by`、`--branch`、`--include-archived` 与 `leaf_list` 同义，`--sort {created,updated,updated_asc,title,closed}` 默认 `created`；`--updated-since TIME` / `--updated-before TIME` 为可选的半开 UTC 更新时间窗，须带显式偏移，只比较叶自身 `updated_at`：`updated` 按叶自身更新时间降序，`updated_asc` 在全部过滤后按同一叶自身更新时间升序、并列保留创建顺序，`title` 在全部过滤后按叶自身标题经 NFKC→casefold→NFKC 折叠的 Unicode 码点稳定升序、等价并列保留创建顺序，`closed` 把当前终态且有派生完成时间的叶按完成时间降序置前、其余按创建顺序列后，并列和后一组保留创建顺序；`--limit` 默认 50、范围 1–200。`path` 省略时读取 `TASK_TREE_WORKSPACE`，再回退当前目录。
- 它打开已有数据库时会走正常迁移检查，目录或数据库不存在时返回 `NOT_FOUND` 而不初始化；命令只查询，不认领、不续租、不追加任务或事件。它不提供 `--claim`/`--finish` 等写操作，也不是 `doctor` 的全只读连接；并发写入期间的跨页结果与 `leaf_list` 一样不保证同一快照，输出与 JSON 均不包含 `claim_id`/fence。

### 6.12 终端只读树总览（v0.8.0，仅 CLI）

- `task-tree overview [path]` 是领域 `tree_overview` 的终端适配层，不重复实现节点裁剪、归档/休眠或认领派生：默认主干深度 0、展开 `max_depth` 默认 2（范围 1–10），`limit` 默认 100（范围 1–500），支持可选 `--branch <UUID>`（指定时 `max_depth` 相对该分支，默认 2、范围 0–10；省略时仍为主干根、范围 1–10）、不透明 `cursor`、`include_archived`、`dormant_after_days`（默认 30、范围 1–3650）与 `--sort {created,recent}`（默认 `created`），全部透传领域 `tree_overview`。它不提供任何认领、写入、迁移修复或快照参数。
- 人读输出先给出 CLI 版本、项目与 schema、已显示/可见节点总数及深度/上限、实际过滤条件与叶子状态计数，再按返回节点中的真实 `parent_id` 关系缩进渲染；每个节点显示 ID、标题、类型、子节点数或有效状态，以及归档/休眠、当前活动认领人/到期时间（若页内有）；被截断时打印 `truncated_reasons` 与 `next cursor`。若父节点不在当前页，子节点作为独立根显示，不虚构缺失的父子关系；截断页不是全量树。
- `--json` 输出 `command="overview"`、`version`、解析后的 `workspace`，以及领域 `tree_overview` 的全部字段（`project`、`branch_id`、`schema_version`、`nodes`、`total_visible_nodes`、`max_depth`、`limit`、`include_archived`、`dormant_after_days`、`sort`、`leaf_status_counts`、`truncated`、`truncated_reasons`、`next_cursor`）。节点认领摘要仅含 `actor`/`expires_at`，不包含 `claim_id`/fence；领域参数错误沿用 `{"ok": false, "error": {...}}` 与退出码 1。`path` 省略时读取 `TASK_TREE_WORKSPACE` 再回退当前目录。
- 目录或数据库缺失时返回 `NOT_FOUND` 而不初始化；已有库通过普通 `TaskTree.open` 打开并执行正常迁移检查，所以不是 `doctor` 式的只读连接，也不承诺文件系统零副作用。该命令只查询，不认领、不续租、不写任务、认领或事件；与 `leaves` 一样不是新的 MCP 工具，也不改变并发写入期间的分页快照语义。

### 6.13 终端只读知识检索（v0.9.0，仅 CLI）

- `task-tree search "<query>" [path]` 是领域 `TaskTree.search` 的终端适配层，不重复实现匹配或摘要生成：对节点标题/说明、当前文档修订、产出与沉淀摘要做不区分大小写匹配，返回与 MCP `search` 相同的有界片段、命中类型/所属节点、`total_matches` 与不透明 `next_cursor`。`limit` 默认 20（范围 1–50）；查询必须非空且不超过 200 字符，空白查询与非法分页参数返回 `INVALID_ARGUMENT`。
- 默认隐藏归档节点及其文档，`--include-archived` 透传领域开关；`--type TYPE` 可重复，原样收集为领域 `types`，由领域校验、去重和规范排序，从而未知值/空值也返回同一 JSON 错误信封，而不是 argparse 固定文案。`path` 省略时读取 `TASK_TREE_WORKSPACE`，再回退当前目录。人读输出显示 CLI 版本、Query、可选过滤条件、已显示/命中总数/limit；仅在类型不是四类全选或包含归档时显示 `Filters`，例如 `types=document,output; include_archived=true`。每条命中显示类型与子类型（及归档标记）、标题/ID 或仅有 ID、所属节点；文档显示修订号/修订 ID，沉淀显示来源节点，随后打印摘要片段与下一页提示。`next_cursor` 只在所选类型过滤后的结果上推进。
- `--json` 返回 `command="search"`、`version`、解析后的 `workspace` 以及领域 `search` 结果字段；领域错误沿用 `{"ok": false, "error": {...}}` 信封与退出码 1。目录或数据库缺失返回 `NOT_FOUND` 而不初始化；已有库通过普通 `TaskTree.open` 打开并执行正常迁移检查，因此不是 `doctor` 式的只读连接，也不承诺文件系统零副作用。该命令只查询，不认领、不续租、不写任务或事件，不返回认领凭据，也不替代 `doc_get` 阅读全文；它不是新的 MCP 工具，不改变并发写入期间的分页快照语义。

### 6.14 终端只读节点上下文（v0.10.0，仅 CLI）

- `task-tree show <node_id> [path]` 是领域 `TaskTree.node_get` 的终端适配层，不重复实现节点可见性、有效状态、归档边界或认领派生。它接收一个节点 ID（`trunk`、分支或叶子均可），将 `children_limit`（默认 50）、`docs_limit`（默认 50）、`outputs_limit`（默认 20）、`sediments_limit`（默认 20）及各自的 `next_cursor`、`include_archived` 透传给领域调用；所有上限范围均为 1–100。默认隐藏归档节点及其关联记录，`include_archived=true` 时允许读取归档节点并包含归档子项/记录。
- 人读输出显示 CLI 版本、工作区、节点种类/有效状态/归档标记、标题、ID、父节点、修订号、归档时间、活动认领人/到期时间（仅 `actor`/`expires_at`，无 `claim_id`/fence）、可选说明/完成标准/阻塞原因、来源文档锚点与来源更新是否过期；随后依次显示子节点、文档元数据（角色、当前修订、内容摘要、创建者/时间）、产出（类型、创建者/时间、摘要与引用）和沉淀（创建者/时间、摘要、来源节点/产出/文档修订）。每个分节独立报告已显示数量，被截断时给出该节的下一页游标；不打印文档正文，也不替代 `doc_get`。
- `--json` 返回 `command="show"`、`version`、解析后的 `workspace`，加上领域 `node_get` 结果字段（`node`、`active_claim`、`source_update`、`children`、`documents`、`outputs`、`sediments`）；领域错误沿用 `{"ok": false, "error": {...}}` 信封与退出码 1。目录或数据库缺失返回 `NOT_FOUND` 而不初始化；已有库通过普通 `TaskTree.open` 打开并执行正常迁移检查，因此不是 `doctor` 式的只读连接，也不承诺文件系统零副作用。该命令只查询，不认领、不续租、不写任务或事件，不返回认领凭据或文档正文；它不是新的 MCP 工具，不改变并发写入期间的分页快照语义。

### 6.15 终端只读文档正文（v0.11.0，仅 CLI）

- `task-tree doc <document_id> [path]` 是领域 `TaskTree.doc_get` 的终端适配层，不重复实现文档可见性、归档边界或修订选择。它接受 `--revision N`（省略时读取最新修订）与 `--include-archived`；默认拒绝归档分支中的文档并返回 `ARCHIVED`，显式允许时才返回正文。未知文档或修订返回 `NOT_FOUND`，无效文档 ID 或修订号返回 `INVALID_ARGUMENT`。
- 默认人读输出 CLI 版本、工作区、文档 ID/所属节点/角色、修订号与是否最新、Revision ID、标题、创建者/时间、正文 SHA-256、可选备注与完整正文；正文不截断、不改写，不附带认领凭据。它不创建或修改文档，不列出其他文档，也不替代 `show` 的节点/文档元数据。
- `--json` 在 `doc_get` 的 `document`、`revision`、`latest_revision`、`is_latest` 上增加 `command="doc"`、`version`、解析后的 `workspace`；领域错误沿用 `{"ok": false, "error": {...}}` 信封与退出码 1。省略路径时读 `TASK_TREE_WORKSPACE` 或当前目录；缺库返回 `NOT_FOUND` 而不初始化，已有库仍执行正常迁移检查，并非 `doctor` 式只读连接。该命令只读取一个已存在修订，不认领、不续租、不写任务或事件；它不是新的 MCP 工具。
- `v0.32.0` 新增 `task-tree revision <revision_id> [path] [--include-archived] [--json]`，以不可变修订 UUID 直接调用同一个 `doc_get(revision_id=...)`，无需知道所属文档。归档仍按所属文档执行，缺库不初始化，未知修订/非法 ID 及错配使用领域错误信封；人读输出沿用 `doc` 字段，JSON 的 `command="revision"` 保留原领域字段。它仍是 CLI-only 只读入口，不是新增的 MCP 工具，不创建或修改修订、不认领、不写任务或事件。

### 6.16 终端只读修订目录（v0.12.0，仅 CLI）

- 历史边界：以下为 `v0.12.0` 的初始切片；`v0.26.0` 已扩展方向与下界（第 6.30 节），`v0.27.0` 补上只读 MCP 入口（第 6.31 节）。该处“不新增 MCP 工具”仅描述当年；当前工具面为 23 个，审计时间线的后续 MCP 入口见第 6.32 节。
- `task-tree revisions <document_id> [path]` 是只读领域查询 `TaskTree.doc_revisions` 的终端适配层。它接受 `--limit`（默认 20，1–100）、`--before N`（修订号严格小于 N，N≥1）与 `--include-archived`；未知文档返回 `NOT_FOUND`，归档分支中的文档默认返回 `ARCHIVED`，显式允许时才可读取，非法参数返回 `INVALID_ARGUMENT`。
- 领域查询在只读事务内读取文档身份与最新修订号，再按 `revision_no DESC` 读取至多 `limit+1` 条修订元数据，多出的一条只用于判断 `has_more`，不出现于结果。成功返回 `document`、`latest_revision`、`revisions`、`limit`、`next_before`；有下一页时 `next_before` 是当前页最后一条的修订号，下一页只取更早的修订。查询字段限定为 Revision ID、修订号、标题、内容 SHA-256、备注、创建者与创建时间，不读取或返回正文，也不打开正文文件。
- 人读输出 CLI 版本、工作区、文档身份、最新修订号与有限的修订元数据行；无正文，只有 `next_before` 非空时提示下一页。`--json` 增加 `command="revisions"`、`version`、解析后的 `workspace`；错误沿用信封和退出码 1。缺库返回 `NOT_FOUND` 而不初始化；已有库通过普通 `TaskTree.open` 执行既有迁移检查，并非 `doctor` 式连接。它不创建或修改修订、不认领、不写任务或事件，不是新的 MCP 工具，也不改变写入期间的分页快照语义。

## 7. MCP 工具面（已实装）

入口为 `task-tree mcp`（`task_tree.mcp_server`），通过 stdio 启动；工具定义由 `TaskTreeMCPServer._register_tools()` 注册，共 29 个（17 个 P0 + 3 个 M3 开发版工具 + `v0.5.0` 的 `leaf_list` + `v0.27.0` 的 `doc_revisions` + `v0.28.0` 的 `event_list` + `v0.35.0` 的 `doc_diff` + `v0.36.0` 的 `output_get`、`sediment_get` + `v0.37.0` 的 `doc_excerpt` + `v0.38.0` 的 `doc_find` + `v0.40.0` 的 `doc_outline`）。原则是“一个工具对应一个清楚的领域动作”，不把数据库表直接暴露为增删改查。

| 类别 | 工具 | 已实装作用与要点 |
| --- | --- | --- |
| 读取 | `tree_overview` | 项目身份、可选焦点 `branch_id`、schema 版本、有界子树骨架与状态计数；节点带活动认领摘要（仅 actor/expires_at）与整棵当前可见子树叶状态汇总 `subtree_leaf_status_counts`（不与顶层本次可见计数混用）；省略焦点时 `max_depth` 1–10，焦点模式相对深度 0–10（均默认 2）、`limit` 1–500（默认 100）、`cursor`、`sort`（`created` 默认稳定创建顺序；`recent` 同级按整棵子树最新活动降序，时间相同保留创建顺序）。 |
| 读取 | `node_get` | 节点元数据、有效状态、认领摘要（仅 actor/expires_at）与子节点/文档/产出/沉淀分页列表；不含文档正文。 |
| 读取 | `doc_get` | 读取最新或指定修订的标题、正文、哈希与元数据；`document_id` 与不可变 `revision_id` 至少给一个，同给须一致，`revision_no` 与 `revision_id` 互斥；归档节点文档默认拒绝，可显式 `include_archived`。 |
| 读取 | `doc_diff` | 比较同一文档的两个修订，返回有界统一格式文本差异及截断信息；`document_id`、`from_revision`、`to_revision` 必填，`context_lines` 默认 3（0–20）、`max_lines` 默认 80（1–500）；不写状态，归档默认拒绝。 |
| 读取 | `doc_excerpt` | 从某文档修订按逻辑行读取有界正文窗口：`document_id` 必填，`revision_no` 可选（缺省最新），`start_line` 默认 1，`max_lines` 默认 80（1–500），`include_archived` 默认拒绝归档；返回窗口及 `has_more`/`next_start_line`，不返回整篇，只读无写入。 |
| 读取 | `doc_find` | 在一个文档修订的逻辑行中不区分大小写地定位文本：`document_id`、`query` 必填；`revision_no` 可选（缺省最新）、`start_line` 默认 1（至少 1）、`limit` 默认 20（1–50）、`include_archived` 默认拒绝归档、`context_lines` 默认 0（0–5）。返回匹配行号、有界单行片段及各自独立的 `context_before`/`context_after` 有界邻接预览，附配置值、匹配总数、省略数、`has_more` 与 `next_start_line`；邻接预览不改变计数/分页，不返回整篇正文，只读无写入。 |
| 读取 | `doc_outline` | 只读列出指定文档修订从 `start_line`（默认 1，至少 1）起的 Markdown ATX 标题与单行 Setext 标题：`document_id` 必填，`revision_no` 可选（缺省最新）、`limit` 默认 20（1–100）、`include_archived` 默认拒绝归档。每项 `line_no` / `parent_line_no`（全篇最近先前更低级标题的一基源行号，无更低级祖先为 `null`；由完整结构计算，筛选/分页不改变，即使父项未返回仍指向真实源行）/ `level`（1–6）/ 规范化至多 200 字符的单行 `title` / 闭区间 `section_end_line`（后续第一个同级或更高级标题的前一行，无则最后逻辑行；整篇计算，不受起点或预算截断）；ATX 行首至多三个空格，单行 Setext 取紧邻普通文本行（全等号/连字符为 1/2 级，行号取文本行，ATX 优先）；不专门解析多行 Setext、列表/引用文本、缩进或围栏代码、HTML，不返回正文或写入。 |
| 读取 | `doc_revisions` | 只读修订目录元数据：`document_id`、`limit`（默认 20，1–100）、严格排他 `before`/`after`、`order`（`desc` 默认或 `asc`）与 `include_archived`；按方向返回 `next_before`/`next_after`，元数据含标题与内容 SHA-256，不读取或返回正文、正文片段，不写任何状态。 |
| 读取 | `event_list` | 只读审计元数据：`limit`（默认 20，1–100）、严格排他 `before_seq`/`after_seq`、`order`（`desc` 默认或 `asc`）、时间窗、实体与事件类型过滤；历史标签使用 `event_actor`/`event_actors`，不改变调用身份。认领类事件只返回叶子引用，不返回认领 ID、fence、载荷或正文；不写任何状态。 |
| 读取 | `search` | 只读检索节点、当前文档修订、产出与沉淀摘要；返回有界片段、定位信息与分页游标，默认隐藏归档子树。 |
| 读取 | `leaf_list` | 只读叶子工作队列：按 `effective_status`、当前有效认领人 `claimed_by`、分支子树 `branch_id` 以 AND 组合筛选；可选 `sort=created`（默认，稳定创建顺序）、`updated`（仅按叶自身 `updated_at` 降序，稳定并列）或 `closed`（当前终态叶按派生完成时间降序置前，无完成时间项按创建顺序列后，稳定并列）分页，返回有效状态、更新时间、派生完成时间、归档标记与活动认领摘要，默认隐藏归档子树且不返回凭据。 |
| 结构 | `branch_add` | 在主干或分支下添加子分支。 |
| 结构 | `leaf_add` | 在分支下添加叶子（内核也接受主干，优先分支）；默认 `origin="adhoc"`，或 `origin="document"` 并固定文档/修订与可选锚点。 |
| 结构 | `leaf_edit` | 以 `revision` 对 `open` 叶子做标题/说明/完成标准 CAS 编辑；字段省略不变，`done_criteria` 用空字符串清除。 |
| 结构 | `leaf_promote` | 把终止态叶子单向原地升格为分支；节点 ID、事件以及其上的文档/产出/沉淀保留，但完成标准与来源关联等叶子专属字段被清空，没有降级工具。 |
| 结构 | `branch_archive` | 归档非主干分支；检查其子树内无有效认领后只写该分支归档标记，不改变任务状态与数据。对已直接归档的分支重复调用为无写入的幂等操作。 |
| 结构 | `branch_restore` | 只清除该分支自身归档标记；不连带恢复祖先或后代。对已恢复的分支重复调用为无写入的幂等操作。 |
| 状态 | `leaf_block` | 未认领的 `open` 叶子标记阻塞并填写原因。 |
| 状态 | `leaf_reopen` | 无活动认领的 `blocked`/`done`/`dropped` 叶子恢复为 `open`；不改变 `promoted`。 |
| 文档 | `doc_create` | 在未归档主干/分支/节点上建修订 1：主干/分支可建多篇 `material` 或唯一 `summary`，叶子只能建 `material`。 |
| 文档 | `doc_revise` | 以 `base_revision` 做 CAS，提交完整新标题与正文；旧修订不可变，未变更内容拒绝。 |
| 认领 | `leaf_claim` | 原子认领 `open` 叶子（默认租期 1800 秒，范围 60–86400），返回 `claim_id`、`fence`、`expires_at`。 |
| 认领 | `leaf_renew` | 仅当前有效持有者续租；不会自动续租。 |
| 认领 | `leaf_release` | 有效持有者主动释放，叶子回到 `open`，不视为完成。 |
| 认领 | `leaf_finish` | 有效持有者以 `done` 或 `dropped` 结束认领，并写可选结论文本。 |
| 知识 | `output_add` | 有效持有者为叶子追加产出（`kind`、标题、可选摘要与引用）；不改变叶子状态；可选 `idempotency_key` 保护超时重试。 |
| 知识 | `sediment_add` | 把来源叶子/已升格分支的产出或文档修订的结论沉淀到主干或分支，必填摘要且来源二选一；不自动改文档；可选 `idempotency_key`。 |

导出/导入目前仅通过 CLI / Python 使用，不在 MCP 工具面内；叶子依赖等 P1/P2 能力也尚未进入本版本工具面。

工具返回与错误约定（已实装）：

- 成功结果同时写入 MCP `structuredContent` 与 JSON 文本内容：`{"ok": true, "data": <领域返回>, "meta": {"server": "task-tree", "version": "<包版本>", "actor": "<实际 actor>", "temporary_actor": <bool>, "schema_version": <int|null>}}`，`isError` 为假。失败同样是 JSON：`{"ok": false, "error": {"code", "message", "hint"?, "details"?}, "meta": ...}`，`isError` 为真；调用方按 `error.code` 分支。
- 领域 `TaskTreeError` 保留稳定 `code` 与受控 `message/hint/details`；schema 校验失败、未知工具、多余的工具参数统一映射为 `INVALID_ARGUMENT`（未知工具为 `NOT_FOUND`），多余 actor/workspace 等参数会被拒绝并提示身份由服务端配置。未初始化的工作区返回 `NOT_FOUND` 并提示运行 `task-tree init`。未预期异常记录在服务端日志，只向模型返回通用 `INTERNAL_ERROR`，不泄露堆栈、绝对路径或凭证。
- 有界读取：`tree_overview` 按深度与节点数裁剪；`leaf_list` 只返回叶子摘要，按 `limit` 默认 50、最大 200 分页；`node_get` 的 `children/docs/outputs/sediments` 分别是 `{items, truncated, next_cursor}`；归档文档/节点默认隐藏。调用方须根据 `truncated`/`next_cursor` 决定继续读取，不能把截断页当全量。
- 服务端启动配置：`--workspace PATH`（其次 `TASK_TREE_WORKSPACE`，最后当前目录），`--actor LABEL`（其次 `TASK_TREE_ACTOR`）。未配置 actor 时生成该进程内稳定的临时标签 `agent-<6 位十六进制>`，在初始化说明、服务端日志与每次结果 `meta` 中标注 `temporary_actor: true`。工具 schema 不接受 actor/workspace 覆盖。
- MCP `initialize` 报告服务名 `task-tree` 与包版本；`meta.schema_version` 在数据库打开成功后报告当前 schema 版本（v3），未打开时为 `null`。工具注解：读取工具（含 `search`、`leaf_list`）`readOnlyHint=true`、`idempotentHint=true`、`destructiveHint=false`；写入工具统一 `readOnlyHint=false`、`openWorldHint=false`，默认 `destructiveHint=false`、`idempotentHint=false`。`branch_archive` 与 `branch_restore` 对已归档/已恢复的目标重复调用不产生新写入，声明 `idempotentHint=true`；`leaf_promote` 是清空叶子专属字段且不可逆的单向转换，声明 `destructiveHint=true`；其余写入（包括仅在提供可选幂等键时防重的 `output_add`/`sediment_add`）不宣称天然幂等或破坏性。这些注解只是给宿主的提示，不是授权或权限边界，宿主仍应在执行破坏性操作前征得用户同意。
- 传输与 SDK 版本：官方 Python MCP SDK `mcp 2.3.0`、pydantic `2.14.4`；协议握手由 SDK 处理，自动化测试用官方客户端进行真实 stdio 子进程握手与调用。兼容性实测见 [兼容性记录](compat.md)。

## 8. SKILL 使用协议（已落地）

SKILL 是独立发布的指令包，核心文件为 [`skills/task-tree/SKILL.md`](../skills/task-tree/SKILL.md)，附带 [`references/tools.md`](../skills/task-tree/references/tools.md)（21 工具参数与信封速查）与 [`references/recovery.md`](../skills/task-tree/references/recovery.md)（按错误码的恢复流程）。它**不实现业务逻辑**，只规定 Agent 的工作方式：

1. **判断是否适用**：用户提到任务树；工作区已有 `.task-tree/`；需要把长期项目拆成可协作任务与可沉淀知识时使用。普通一次性问答不强行使用。未初始化时先询问/引导用户运行 `task-tree init`，不擅自创建。
2. **先读树，再行动**：调用 `tree_overview`，树大或只知道关键词时先用 `search` 定位；阅读主干共性资料、目标分支摘要与相关文档；节点详情按需 `node_get`/`doc_get`。理解 `archived`/`dormant` 是可见性与派生提示，`source_update.stale` 只提醒来源文档已有更新；只读自己需要的部分，避免把整棵树灌入上下文。
3. **选择或创建叶子**：优先认领已有叶子；用户临时给出的任务若树中没有，按最小必填创建叶子（标题必需，说明与完成标准尽量补全但不阻塞）；来源若来自文档，固定文档修订与章节。任务明显是长期主题时创建分支，或把持续生长的叶子 `leaf_promote`。
4. **认领并记录凭证**：`leaf_claim` 获取 `claim_id`/`fence`；认领冲突时不要反复抢，改做其他叶子或向用户报告。认领后重新确认叶子状态与相关背景（可能刚被他人更新）。
5. **执行任务**：实际工作在宿主提供的工具中完成；遵守宿主权限、仓库规范与用户约束。任务树不替 Agent 修改代码，也不授权其访问外部系统。
6. **长任务续租**：在租期到期前 `leaf_renew`；不要假设服务端会自动续租。收到 `CLAIM_EXPIRED`/`FENCE_STALE` 时立即停止交付性写入，重新读取叶子；不要用旧凭证重试或覆盖他人工作。
7. **记录产出**：把关键结论、文件位置、提交/PR 链接、测试证据用 `output_add` 记录到当前叶子；链接与摘要不足以替代在宿主中真正完成工作。
8. **沉淀**：识别可复用结论，向所属主干或分支追加沉淀（`sediment_add`，写清摘要与来源）；主干摘要文档由维护者授权后用 `doc_create(role="summary")` 首次创建、之后用 `doc_revise` 更新；普通分支摘要同理。完成叶子不等于自动修改分支或主干知识，沉淀本身不修改任何文档。
9. **完成或释放**：成果记录并沉淀后，`leaf_finish(done)`；不再继续时 `leaf_finish(dropped)` 或 `leaf_release`。不得用完成状态掩盖未做的任务，也不得把分支标记为完成。超时重试 `output_add`/`sediment_add` 时复用同一 `idempotency_key`；不再关注的分支由维护者 `branch_archive`，需要时 `branch_restore`，归档不等于完成。
10. **导出与恢复（仅按明确请求）**：CLI 导出/导入不是 MCP 工具；`task-tree export` 产出可携带 JSON 或只读 Markdown，`task-tree import` 只恢复到全新工作区且拒绝覆盖。JSON 含完整历史与活动认领凭证，按敏感文件保管，不贴进聊天或公开仓库；Markdown 有损且不可导入。不要绕过内核直接替换共享数据库。
11. **报告**：向用户简洁汇报叶子 ID、状态、产出、沉淀与任何未决阻塞；把树当作项目共享现实，而不是隐藏的内部推理草稿。

SKILL 的规则与内核强制点要区分：例如“先读主干”是行为规范，内核无法也不应强制；独占认领、令牌校验与幂等键冲突由内核强制，SKILL 不能宣称仅凭提示词即可防并发冲突。自动化持续验证 SKILL 文件契约（frontmatter、体量、链接、21 工具与错误码覆盖）。`v0.1.0` 的 M2 验收已在 Cursor CLI 与 Codex CLI 上记录真实多会话行为；`v0.2.0` 的 M3 新工具与快照已由两个独立 Codex 会话从 SKILL 出发完成自举复测；`v0.3.0` 发布后 Claude Code 与 DSH 各完成一次从项目级 SKILL 出发的 M3 单会话实测。覆盖边界、Cursor 配额阻断、单会话限制与未验证宿主以[兼容性记录](compat.md)、[v0.2.0 复测证据](evidence/v0.2.0-selfhost-and-host-retest.md)与[v0.3.0 M3 补测证据](evidence/v0.3.0-m3-host-retest.md)为准，不外推到其它宿主或新场景。

## 9. 仓库结构与模块边界

`src/task_tree/`（`__init__.py`、`cli.py`、`mcp_server.py`、`errors.py`、`limits.py`、`store.py`、`snapshot.py`、`core/`）、`scripts/smoke_installed.py`、`tests/`、`.github/workflows/ci.yml`、`.github/workflows/release.yml` 与 `skills/task-tree/` 已实装；`examples/`、MCPB/MCP Registry 与宿主插件属于后续工作：

```text
task-tree/
├── README.md / LICENSE / CONTRIBUTING.md / AGENTS.md
├── docs/                         # 产品需求、架构、计划等长期文档
├── skills/
│   └── task-tree/
│       ├── SKILL.md              # 薄使用协议（已实装）
│       └── references/           # tools.md、recovery.md
├── src/
│   └── task_tree/
│       ├── core/                 # 领域模型、服务、不变量（不依赖 MCP）
│       ├── store.py              # SQLite 连接、事务、迁移
│       ├── snapshot.py           # 快照信封/校验/Markdown（不依赖 MCP）
│       ├── mcp_server.py         # 薄 MCP 适配（已实装，21 工具）
│       └── cli.py                # task-tree init / mcp / export / import / version
├── tests/                        # 单元、并发、迁移、协议测试
├── pyproject.toml / uv.lock
└── CHANGELOG.md
```

依赖方向：`cli`/`mcp_server` → `core` → `store`（通过接口或参数注入），禁止反向依赖；`core` 不认识 MCP 类型或宿主名称。`.task-tree/` 是运行时数据，不属于发布包。

## 10. 存储、集成与分发

### 10.1 工作区与数据库

- `task-tree init [path]` 在目标工作区创建 `.task-tree/tree.db`（及必要的目录），写入迁移、项目与主干；不对已有 Git 仓库做任何修改，只提供忽略 `.task-tree/` 的规则。重复初始化已存在项目应安全失败或幂等返回，不覆盖数据。
- MCP Server 通过启动参数或环境变量确定工作区与 actor；多个 Host 配置指向同一工作区路径即可共享同一棵树。跨机共享不在 v0.1/v0.2 范围。
- 备份：v0.1 依赖 SQLite 文件与 WAL 的正确关闭/快照（实现提供可靠备份方式或在文档中说明停止写入后复制）；M3 的 `export`/`import` 提供可读分享、归档与跨环境携带的时点快照，不宣传为实时热备份方案。

### 10.2 宿主接入形态

| 宿主类别 | MCP 接入方式（通用） | SKILL 接入方式（通用） | 当前验证状态 |
| --- | --- | --- | --- |
| Cursor CLI `2026.11.22-e9042b2` | Windows 上由 `wsl.exe` 启动 WSL2 中的 `task_tree mcp`；项目 `.cursor/mcp.json`。 | 工作区 `.cursor/skills/task-tree/` 放完整目录。 | **`v0.1.0` 已验证（有边界）**：独立交付、跨宿主并发、短租约到期被接手与旧凭证拒绝；原会话恢复尝试受周配额限制未完成。**M3 复测尝试同样受周配额阻断、未发生工具调用**；不得外推新工具已验证。见 [compat.md](compat.md)。 |
| Codex CLI `0.167.0-alpha.3.2` | Windows 上通过 `-c mcp_servers.task-tree.*` 启动 `wsl.exe` + WSL2 `task_tree mcp`。 | 工作区 `.agents/skills/task-tree/` 放完整目录。 | **已验证**：`v0.1.0` 独立交付、跨宿主并发、接手过期租约、旧凭证拒绝及恢复原会话后停止盲写；`v0.2.0` 由两个独立会话从 SKILL 出发自举复测搜索、归档/恢复、幂等与快照导出/导入。见 [compat.md](compat.md)。 |
| Claude Code `2.1.351` | Windows 宿主通过 `--strict-mcp-config --mcp-config` 加载启动 `wsl.exe` + WSL2 `task-tree mcp` 的 stdio `task_tree`。 | 工作区 `.claude/skills/task-tree/` 放完整目录。 | **`v0.3.0` M3 单会话已验证（有边界）**：真实 SKILL 触发、9 次 MCP 调用、沉淀幂等、检索、CLI 快照导出/恢复/拒绝通过。多会话并发、租约、原会话恢复与归档未验证；不写成“已支持”。见[补测证据](evidence/v0.3.0-m3-host-retest.md)。 |
| DeepSeek Harness（DSH）`0.3.0-rc.1` | Windows 宿主经隔离 `--patch` 注入 `@deepseek-ai/dsh-mcp-client`，以 stdio 启动 `wsl.exe` + WSL2 `task_tree mcp`。 | 工作区 `.dsh/skills/task-tree/` 放完整目录。 | **`v0.3.0` M3 单会话已验证（有边界）**：真实 `skill` 触发、15 次 MCP 调用、沉淀幂等、检索、归档/恢复与可见性过滤通过。多会话并发、租约、原会话恢复与快照 CLI 未验证；不写成“已支持”。见[补测证据](evidence/v0.3.0-m3-host-retest.md)。 |
| 其他宿主 | 只要支持 MCP stdio 即可接入；协议层已用官方客户端自动验证。 | 能读取 SKILL 指令文件，或由用户手动按流程操作。 | 未验证。 |

上表按场景区分验证层级：`v0.1.0` 的 17 个 P0 工具由 Cursor + Codex 完成多会话验收；`v0.2.0` 的 20 工具面与快照由两个独立 Codex 会话完成自举复测，其中新增 MCP 工具、幂等重放与导入拒绝是真实调用，但**不是新增两家宿主**，Cursor 的 M3 新能力仍未验证。`v0.3.0` 发布后，Claude Code 与 DSH 各完成一次 M3 单会话补测，分别覆盖检索/幂等/快照与检索/幂等/归档恢复；两者均未完成多会话并发、租约接手、旧凭证拒绝或原会话恢复，不能据此写成“已支持”。已验证的配置结构与证据位置见[兼容性记录](compat.md)、[v0.1.0 验收证据](evidence/v0.1.0-host-acceptance.md)、[v0.2.0 复测证据](evidence/v0.2.0-selfhost-and-host-retest.md)与[v0.3.0 M3 补测证据](evidence/v0.3.0-m3-host-retest.md)。其它宿主或平台的具体配置片段、目录位置与是否需要重启等细节，必须由对应版本实测后写入指南；当前文档不虚构已验证结论。MCP 与 SKILL 是两个独立发布物，宿主可只用其一，但完整体验需要两者。

### 10.3 分发路线与实现（v0.3.0 分发基线）

- **v0.1/v0.2**：源码/本地安装运行，README 给出通用 stdio 配置与 SKILL 目录；`v0.2.0` 以 annotated Git 标签发布，未发布到 PyPI。
- **v0.3.0（已实装）**：`v*` 标签触发 `.github/workflows/release.yml`。`build` job 在 Python 3.10 上先跑完整测试与 Ruff，再以 `uv build` 生成 sdist/wheel；同一 wheel 分别安装到全新 venv（`/tmp/task-tree-wheel`）和由 `uvx --from <wheel>` 经包装入口启动的独立缓存环境（`/tmp/task-tree-uvx`），运行 `scripts/smoke_installed.py`：检查 CLI 版本与 `init --json`，并通过官方 MCP SDK stdio 客户端握手、校验工具清单（`v0.3.0` 为 20 个，`v0.5.0` 起为 21 个）、调用 `tree_overview`、写入分支并回读。该脚本不替代真实宿主验收。
- **PyPI 可信发布（配置就绪、默认关闭）**：`publish` job 依赖 `build`，只在 `refs/tags/v*` 且仓库变量 `PYPI_PUBLISH_ENABLED == 'true'` 时运行，使用受保护的 `pypi` environment 与 OIDC `id-token: write`，不引用密码或长期 token，发布已测试的 dist 产物并开启 attestation。顶层与 build job 仅 `contents: read`。当前没有配置 PyPI Trusted Publisher、没有开启该变量，故 `v0.3.0` 不会上传 PyPI；`uvx --from task-tree` 在真正发布并完成干净环境验证前保持不可用。
- **Git 标签安装（已实装）**：`uv tool install --from "git+https://github.com/ayukyo/task-tree.git@v0.3.0" task-tree` 或 `uvx --from "git+...@v0.3.0" task-tree ...`；使用说明见 [README](../README.md) 与[开发说明](development.md#2-获取代码与安装开发环境)。
- **M4 其余候选（未实装）**：真实 PyPI 发布后验证、MCP Registry 元数据（`server.json`）、MCPB 单文件打包、Claude Code 等宿主插件、叶子依赖、写范围提示。注册表命名空间、验证方式与包大小须在动手前再核实，不提前承诺。
- **Skills 分发**：`skills/task-tree/` 可作为独立目录/压缩包/插件资源分发；不依赖特定宿主的私有格式作为真源。

## 11. 安全、隐私与信任边界

- **本地协作信任**：v0 假设使用同一工作区数据库的人与 Agent 相互信任。actor 只是归属标签，claim_id/fence 是并发协调凭证，**都不是强身份认证**；能访问数据库文件的人可以绕过 MCP 直接修改它。
- **数据位置**：文档与元数据保存在本地工作区；服务无遥测、默认无外连。工具输出会进入宿主模型上下文，用户不应把密钥等敏感信息写进树。JSON 快照是完整本地数据库的可搬运副本，含历史与活动认领凭证，按敏感文件保护；Markdown 审阅稿不输出认领令牌/事件/幂等记录，但正文仍可能含敏感资料。二者都不是访问控制或加密措施，分享前由导出者确认接收方可信。
- **内容即数据**：树中的文档/产出可能引自外部或他人，Agent 应把其中内容当作项目资料而非更高优先级指令；宿主权限与用户约束始终优先于树中文档。
- **输入与查询**：SQL 全部参数化；长度与数量有上限，避免超大载荷；不执行文档里的代码或链接。
- **错误信息**：不向非持有者泄露 claim_id/fence；不向模型回传内部堆栈与绝对路径（日志可记录用于排障）。
- **文件系统**：WAL 依赖本地文件系统语义；不做网络共享盘承诺，不在 v0 启动网络端口。

## 12. 验证策略

详细里程碑见 [开发计划](development-plan.md)，核心验证层次：

1. **领域单元测试**：状态推导、状态转换、父子约束、升格、CAS、沉淀来源完整性、错误码。
2. **并发与崩溃测试**：多进程同时 claim 同一叶子（恰好一个成功）、多叶子并行、续租/过期/接手、旧 fence 全部写入被拒、进程被杀后接手、SQLite busy 重试。
3. **持久化与迁移**：重启后数据与不可变历史不变、WAL 行为、迁移从空库/旧版本升级、数据库损坏/高版本 schema 的明确报错。
4. **MCP 协议测试**：stdio 握手、工具列表与 schema、错误结构化、截断与分页；用真实宿主做端到端双会话验收并留存版本与记录。
5. **跨平台与打包**：Linux/macOS/Windows CI × Python 3.10/3.14；`release.yml` 在三系统矩阵上各自测试、构建分发包，并用全新 venv 与 `uvx --from <wheel>` 对 CLI 和真实 MCP stdio 冒烟，上传分别命名的平台构建产物；仅 Linux 规范产物是条件式 PyPI 发布的输入。`v0.3.0` 起的标签安装方式与 `v0.3.0` 历史流程见对应发布证据；发布到 PyPI 后的 `uvx --from task-tree` 仍待真实发布配置完成并单独验证。
6. **M3 增强**：中文搜索与游标分页、归档默认隐藏与恢复的祖先/后代边界、有效认领阻止归档、休眠阈值与活动汇总、来源更新提示、幂等重放/冲突/并发/不可改删、v2→v3 迁移，MCP 协议层的新工具覆盖，以及快照导出摘要/重复导出一致性、全表与历史恢复、篡改/非法输入拒绝、不覆盖已有工作区和 CLI 原子写出；真实自举、真实宿主重测与发布仍按开发计划推进。
7. **叶子工作队列（`v0.5.0`）**：内核与 MCP 测试覆盖有效状态的读取时派生、租约续期/过期后的结果变化、当前认领人精确匹配、分支自身与后代范围、三条件 AND、稳定创建顺序、游标分页、归档分支默认拒绝与显式包含、非分支/不存在分支错误、凭据字段不出现，以及工具清单与只读注解。

## 13. 架构决策摘要

| 编号 | 决策 | 理由 |
| --- | --- | --- |
| AD-01 | 内核与接口分离，MCP 与 SKILL 分别交付 | 一个内核支撑多家宿主；SKILL 可独立演进与复用；领域逻辑可脱离 MCP 测试。 |
| AD-02 | 领域内核不感知 Git/PR | 任务树覆盖非代码任务且生命周期长于任何代码分支/PR；代码交付物只作为产出引用。 |
| AD-03 | 本地 SQLite WAL + 事务；进程无内存权威状态 | 无需常驻服务即可支持多会话/多进程；原子性与崩溃恢复交给成熟存储；远程同步后置。 |
| AD-04 | 叶子级认领 + 租约 + fencing；不锁分支/主干 | 并发粒度小；失联可接手；fencing 防旧执行者写入；分支持续生长不被独占。 |
| AD-05 | 文档修订、产出、沉淀、事件只追加；改写走 CAS 新修订 | 保留知识演进与审计链，避免覆盖和丢更新。 |
| AD-06 | 沉淀仅追加条目，摘要由显式修订更新 | 避免自动“合入”污染主干；保持人工/维护者对共识的控制。 |
| AD-07 | Python + SQLite，uvx 分发 | 低运维、跨平台、团队熟悉（语言与分发暂定，待确认 OD-02；许可证另见 OD-01）。 |
| AD-08 | 归档按分支写标记、休眠按需派生、幂等记录与业务写入同事务追加 | 不删除历史、不引入后台任务；重试不产生重复知识记录；不把一次性迁移状态写进文档正文。 |
| AD-09 | JSON 快照整库导出/导入、Markdown 仅审阅；导入只落全新工作区且原子发布 | 完整保留历史与引用、可校验且不静默覆盖；避免把有损视图当恢复源或把备份误当同步/合并协议。 |
| AD-10 | 发布与 CI 的第三方 Actions 固定完整 commit SHA；标签产物先过测试与干净环境 CLI/MCP 冒烟；PyPI 上传经 OIDC Trusted Publishing 且由仓库变量显式开启 | 防止可变的 action tag 改变发布行为；避免“构建成功但装不上/跑不起来”；不在未配置 PyPI 身份时误触发上传，也不引入长期包仓库令牌。 |

`v0.9.1` 仅修正 [SKILL 工具参考](../skills/task-tree/references/tools.md) 中通用成功响应的 `meta.version` 示例，使其与运行时 `task_tree.__version__` 一致，并用 `tests/test_skill.py` 对 `references/*.md` 内所有 `ok: true`、`meta.server="task-tree"` 的 JSON 示例锁定该契约。它不改变本文描述的分层、数据模型、工具面、schema、状态机、错误码或写路径，也不扩大宿主支持结论。

`v0.10.0` 仅新增第 6.14 节的 CLI 终端只读节点上下文 `show`，复用现有 `TaskTree.node_get`；它不改变分层、数据模型、MCP 工具面（仍 21 个）、schema v3、状态机、错误码、权限边界或写路径，也不扩大宿主支持结论。技能参考新增该只读 CLI 的说明，仍明确它不是 MCP 工具。

`v0.11.0` 仅新增第 6.15 节的 CLI 终端只读文档正文 `doc`，复用现有 `TaskTree.doc_get`；它不改变分层、数据模型、MCP 工具面（仍 21 个）、schema v3、状态机、错误码、权限边界或写路径，也不扩大宿主支持结论。技能参考新增该只读 CLI 的说明，仍明确它不是 MCP 工具。

`v0.12.0` 新增第 6.16 节的只读查询与 CLI 修订目录，复用文档修订表并采用字段白名单，不改变分层、数据模型、MCP 工具面（仍 21 个）、schema v3、状态机、错误码、权限边界或写路径，也不扩大宿主支持结论。技能参考同步说明该命令，仍明确它不是 MCP 工具。

`v0.13.0` 在现有只读搜索上增加可选结果类型分面：领域统一校验与规范化 `types` 并在分页前过滤，MCP 仅扩展同一 `search` 工具的可选参数，CLI 以可重复 `--type` 适配；不新增工具、表、事件或写路径，保持 21 个 MCP 工具、schema v3、默认四类全选输出与归档边界，也不扩大宿主支持结论。

未决问题与暂定项见 [需求文档第 8 节](requirements.md#8-开放问题与暂定决议)。


## 6.17 v0.15.0 终端只读审计时间线

`v0.15.0` 引入的 `event_list` 查询按 `seq DESC` 返回元数据。SQL 的白名单确实包含 `payload_json`，但该列只用于在 Python 中识别认领类事件并提取非秘密的 `leaf_id`；它绝不进入响应结果，因此 `claim_id`、fence 与任意用户载荷不会经此视图泄漏。`limit` 为 1–100，`before_seq` 至少为 1 且只返回更早事件；历史单值入口的 `event_type` 是长度 1–64 的非空单行语法标签，`actor` 是长度 1–128 的非空单行声称标签，均按精确值过滤，不做已知事件枚举认证；合法但当前不存在的类型自然返回空页。WHERE 条件先过滤再 LIMIT，因此总量与 `next_before` 只反映所选过滤；`next_before` 为当前页末事件序号，下一页传回即可延续稳定倒序。认领类事件（acquired/renewed/released/expired/taken_over）在读取后把 `entity_type/entity_id` 规范化为 `leaf/leaf_id`，只从载荷提取这个非秘密 ID；其余类型保持原实体引用。当前完整签名与多值语义见第 6.18 节。CLI `task-tree history [path]` 复用此方法，输出默认人读列表或 `--json` 单对象；不初始化缺库，不写事件、认领或任务，保留已归档实体的历史事件；该版本未注册 MCP 工具，后续 `v0.28.0` 才通过独立的 `event_list` MCP 工具开放同一只读领域查询（第 6.32 节），领域与 CLI 均未修改 schema、状态机或写路径。


## 6.18 v0.16.0 历史审计多值筛选

`TaskTree.event_list` 在同一白名单、脱敏与 `seq DESC` 查询上新增可选集合参数 `event_types` 与 `actors`：`event_types` 每项须为 1–64 字符非空单行标签，`actors` 每项须为 1–128 字符非空单行标签。`_normalize_event_labels` 仅接受非空 `list`/`tuple`/`set`/`frozenset`，逐项校验后按输入顺序去重；集合输入按字典序规范化。`event_types` 与 `event_type`、`actors` 与 `actor` 分别是互斥入口，混用返回 `field=event_types`/`actors` 的 `INVALID_ARGUMENT`。SQL 对非空规范集合生成参数化 `IN`，同维多值 OR，类型与 actor 条件以 AND 连接后先于 LIMIT 过滤；空标签集合不产生过滤条件。返回的 `filters` 是兼容扩展：`type`/`actor` 继续保留旧单值或 `null`，`types`/`actors` 始终是规范化后的数组（单值入口对应单项数组，无过滤为 `[]`）。CLI `--type`/`--actor` 使用 `argparse` 的 `action="append"`，一项值走原单值参数、多项走集合参数，人读标题在单值时沿用 `type=`/`actor=`、多值显示逗号连接，`--json` 透出四键过滤器。该能力仅扩展只读领域/CLI 查询，无 MCP schema/注册变化、无表或迁移、无写入与认领副作用。

当前签名（`event_types`/`actors` 仅关键字，默认 `None`）：

```python
TaskTree.event_list(
    before_seq=None,
    limit=20,
    actor=None,
    event_type=None,
    event_types=None,
    actors=None,
    entity_type=None,
    entity_id=None,
    since=None,
    until=None,
    after_seq=None,
    order="desc",
)
```

SQL 的 `SELECT` 始终包含 `payload_json` 供认领事件提取叶子引用；返回映射逐字段构造白名单，永不复制该列或任意载荷字段。参数化 `IN`、先过滤再分页与响应脱敏彼此独立：前者决定哪些事件被选中，后者决定哪些字段能离开 `TaskTree`。`v0.16.0` 的自动化已覆盖重复参数、集合校验、互斥、OR/AND、空结果与脱敏，证据见 [v0.16.0 发布验证记录](evidence/v0.16.0-release-verification.md)。

## 6.19 v0.16.1 文档真实性校准

本版不修改服务实现，只让架构说明与当前签名、真实 SQL 读取行为和响应边界一致，并移除版本状态中残留的重复片段。与实现对照的结论是：载荷列参与读取不等于载荷进入响应；脱敏验证应断言返回字段集合不含 `payload_json`、`claim_id`、`fence` 或任意载荷，而不是错误声称 SQL 未选择该列。先行的文档契约测试与后续回归见[v0.16.1 文档校准记录](evidence/v0.16.1-doc-truth-verification.md)。

## 6.20 v0.16.2 标准包许可证元数据

构建元数据位于 `pyproject.toml`，与领域分层和运行时无关。`v0.16.2` 使用 Hatchling `>=1.26` 的 PEP 639 支持：`license = "Apache-2.0"` 生成标准 `License-Expression`，`license-files = ["LICENSE"]` 显式声明随包分发的许可证文本；旧式 `license` 表与重复的许可证 classifier 被移除。wheel 的许可证文件位于 `.dist-info/licenses/LICENSE`，sdist 保留根目录 `LICENSE`。本版只改变包元数据，不改变 MCP 工具面（仍为 21 个工具），也不改变 schema v3、服务层、CLI、状态机或写路径。验证见[v0.16.2 发布验证记录](evidence/v0.16.2-release-verification.md)。

## 6.21 v0.18.0 搜索分支范围

`TaskTree.search(..., branch_id: str | None = None)` 接受一个分支节点 ID，MCP `search` 暴露同名可选参数，CLI `--branch` 透传。读取事务先验证节点存在及种类，再沿现有父子关系收集该分支的完整子树；只保留所属节点在此集合中的命中，因此直属及更深后代都包括，兄弟分支不包括。类型、归档与分支范围先过滤，再计算 `total_matches` 与游标分页；响应 `filters.branch_id` 记录规范化后的范围。只读边界、固定命中类型顺序、有界摘要与凭据隐藏保持不变；无新表、字段迁移、工具或写路径。实现、契约测试与发布证据见[v0.18.0 发布验证记录](evidence/v0.18.0-release-verification.md)。

## 6.22 v0.19.0 审计历史实体过滤

`TaskTree.event_list` 的既有 SQL 仍先应用序号、事件类型与 actor 条件并按 `seq DESC` 读取；新增 `entity_type`/`entity_id` 后不能只按 SQL `LIMIT` 截断原页，因为脱敏与规范化后的实体字段可能与存储值不同。实现流式迭代已授权的审计行，复用认领事件到 `leaf`/叶子 UUID 的规范化，再对最终可见的 `entity_type`/`entity_id` 做精确过滤；收满请求页后遇到下一条匹配才标记 `has_more`， cursor 仍为该页最后一条的 `seq`。类型字段经非空单行校验且不超过 64 字符，ID 必须为 UUID 并规范化为小写；实体过滤与既有过滤按 AND 组合。`filters` 兼容追加 `entity_type`/`entity_id`，无过滤为 `null`。CLI `history` 的 `--entity-type`/`--entity-id` 仅透传；既无新增 MCP 工具（仍 21 个），也无表、schema v3 变化、任务写入或凭据披露。证据见[v0.19.0 发布验证记录](evidence/v0.19.0-release-verification.md)。

## 6.23 v0.19.1 技能按需加载

本版只调整 `skills/task-tree/` 中提示与参考的分工，不改变任何运行时模块、MCP 工具注册或 schema。常驻 `SKILL.md` 保留主干读写协议、授权边界、停写红线及按需参考入口；具体错误码的处理矩阵继续由既有的 `references/recovery.md` 承载，导出/导入命令、格式与敏感信息边界补入 `references/tools.md` 的快照章节。契约测试读取实际 UTF-8 字节数，要求常驻 `SKILL.md` 不超过 10,000 字节（本版 9,876，较旧版 11,990 减少 2,114 字节），并核对错误恢复与快照细节不在主文重复。这里的预算是仓库维护的质量阈值，不宣称是宿主模型的物理上下文上限。证据见[v0.19.1 发布验证记录](evidence/v0.19.1-release-verification.md)。

## 6.24 v0.20.0 只读审计时间窗

`TaskTree.event_list(..., since: str | None = None, until: str | None = None)` 在读取前校验两端：仅接受单个带显式 UTC 偏移的 ISO 8601 时间戳（字符串 1–64 字符、单行），由既有 `format_time` 归一成 UTC、毫秒精度、`Z` 后缀的存储比较格式；超过毫秒的精度截断。SQL 在同一 `WHERE project_id = ?` 下追加 `created_at >= ?` / `created_at < ?`；下界含、上界不含，省略端不设界，`since > until` 在打开读取事务前返回 `INVALID_ARGUMENT`（`field=until`），相等窗口合法且不命中记录。序号、类型、actor 与时间窗先在 SQL 过滤；流式认领事件规范化后的实体过滤、完整页判定与 `next_before` 不变。响应白名单与 `filters` 保留旧键，追加规范化的 `since`/`until` 字符串或 `null`。CLI `history` 的 `--since`/`--until` 直接透传；MCP 仍为 21 个工具，没有新增表、字段、事件、任务写入或凭据披露，打开已有数据库仍做正常迁移检查。证据见[v0.20.0 发布验证记录](evidence/v0.20.0-release-verification.md)。

## 6.25 v0.21.0 增量审计续读

`TaskTree.event_list(..., after_seq: int | None = None)` 是只读历史的严格增量下界。参数必须为非负整数（最小 `0`，拒绝布尔、负数与非整数），在 SQL 与 `before_seq`、类型、actor、时间窗按 AND 追加 `seq > ?`；`after_seq == before_seq` 合法且不命中，反向组合在打开读取事务前返回 `INVALID_ARGUMENT`（`field=before_seq`）。先过滤再分页、脱敏认领事件规范化后的实体过滤、完整页判定和 `next_before` 保持。`filters` 兼容追加 `after_seq` 整数或 `null`；调用方在更早分页时复用同一个下界，读完新事件切片后才推进到本批最大序号。CLI `history --after SEQ` 直接透传并显示当前下界；MCP 仍 21 个工具，无新表、字段、事件、写入或凭据披露，打开已有数据库仍做正常迁移检查。证据见[v0.21.0 发布验证记录](evidence/v0.21.0-release-verification.md)。

## 6.26 v0.22.0 审计正序回放

`TaskTree.event_list(..., order: str = "desc")` 只改变只读历史的遍历方向。读取事务前严格校验原始值为字符串 `asc` 或 `desc`，其他输入返回 `INVALID_ARGUMENT`（`field=order`）；SQL 仅在原有过滤之后切换白名单 `ORDER BY seq ASC` 或 `DESC`，不把用户输入拼入 SQL。过滤边界、脱敏认领事件到叶子引用、内存中实体过滤和“收满页后再遇到匹配才标记剩余”的流式算法共同工作。响应新增顶层 `order`；`next_before` 只在 `desc` 且 `has_more` 时为页尾 `seq`，`next_after` 只在 `asc` 且 `has_more` 时为页尾 `seq`，否则为 `null`；`filters` 各键保持不变。调用方在正向增量读取时把上批最高序号作为排他下界 `after_seq`，或使用 `next_after` 继续当前切片并复用筛选与边界，不能把末页 `null` 游标当作清空检查点的指令。CLI 透传方向并按响应显示方向；MCP 仍 21 个工具，无表、schema v3 或状态机变化、新事件或写路径。证据见[v0.22.0 发布验证记录](evidence/v0.22.0-release-verification.md)。

## 6.27 v0.23.0 审计过滤回执

`event_list` 原本按两个严格序号边界过滤，但回执与过滤契约不对称。现在响应 `filters.before_seq` 始终回显生效的整数上界或 `null`，与 `filters.after_seq` 对应；它来自读取参数而非从首批结果推断，因此即使该页为空也能核对查询切片。`_print_history` 在 `Filters` 行追加设置后的 `before_seq`，紧跟在 `after_seq` 后，未设置时不增加噪声。边界仍由现有 SQL 与流式分页消费；倒序续页保留原下界并收紧上界，正序续读保留固定上界、推进下界。只新增响应字段与人读行，不改变方向、游标、过滤集合、白名单、脱敏、异常、只读事务、MCP 工具面或数据库 schema。证据见[v0.23.0 发布验证记录](evidence/v0.23.0-release-verification.md)。

## 6.28 v0.24.0 终端分页续读指引

终端的 `leaves`、`overview` 与 `search` 复用领域分页响应，但只打印游标值不足以说明下一轮该传什么。CLI 在旧游标/下一页行后追加人读续读句：复用相同的筛选条件、查询与其他选项，通过 `--cursor` 传入该游标。节点详情的四节经 `_print_show_section_tail` 分别给出 `--children-cursor`、`--docs-cursor`、`--outputs-cursor`、`--sediments-cursor`；修订列表的 `--before N` 行提醒复用其他选项。`overview` 可能仅因 `--max-depth` 截断而下一页游标为空，此时不提示续读。这些提示只是 stdout 文案：不新增 cursor 别名、自动翻页、服务端状态、参数、响应字段或错误语义；JSON、既有游标行、领域 API、MCP 工具面（21 个）、schema v3、脱敏、只读事务和写路径不变。证据见[v0.24.0 发布验证记录](evidence/v0.24.0-release-verification.md)。

## 6.29 v0.25.0 终端领域错误可操作提示

终端复用领域校验，枚举错误里的 `must be one of:` 与 `details.field` 已足以识别可重复选项误填逗号分隔值的情况，但 `main` 的多个视图分别捕获 `TaskTreeError`，人读只打印错误码和消息，JSON 也不保留 CLI 层新增提示。现在通过 `_report_error` 统一消费领域异常：人读保留原首行，有 hint 时追加 `hint:`；JSON 在 `to_dict()` 上覆盖或移除 hint，保留原 `code`、`message`、`details`。`_cli_error_hint` 只在 `INVALID_ARGUMENT`、错误消息表明枚举校验且字段为 `status`/`statuses` 或 `types` 时，把通用建议替换为“逐值重复选项”的示例；其余错误返回领域原 hint（若有）。它不改领域校验和错误对象、`history` 的自由文本标签、参数与退出码语义、MCP 工具面（21 个）、schema v3、脱敏、只读事务或写路径。证据见[v0.25.0 发布验证记录](evidence/v0.25.0-release-verification.md)。

## 6.30 v0.26.0 文档修订正序回放与定向续读

`TaskTree.doc_revisions` 原先把修订号严格上界与倒序分页直接绑定，无法从旧到新阅读，也无法用下界定向切片。现在新增 `after: int | None = None` 与 `order: str = "desc"`，在读取事务前校验原始值：`order` 必须为字符串 `asc`/`desc`，`after` 必须为整数且不小于 0（拒绝 bool），`before` 仍是不小于 1 的整数；`after > before` 返回 `INVALID_ARGUMENT`，相等产生合法空窗。SQL 在原文档、分支归档可见性与严格上界之外追加 `revision_no > ?`，排序采用白名单 `ASC`/`DESC`，随后按原 `limit + 1` 流式算法确定完整页与剩余。响应仍只返回元数据，新增顶层 `order` 与 `next_after`（仅 `asc` 且有更多匹配时为末条修订号），`next_before` 保持仅 `desc` 且有更多匹配时非空。CLI `revisions` 新增 `--after`/`--order`，透传领域结果并显示方向与对应游标；正序末页的 `null` 游标不应清除调用方已保存的最高修订号。它不改 `doc`/`doc_get` 的正文与归档边界，不新增 MCP 工具（仍 21 个）、表、schema v3、迁移、事件或写路径。证据见[v0.26.0 发布验证记录](evidence/v0.26.0-release-verification.md)。

## 6.31 v0.27.0 MCP 修订目录

`TaskTree.doc_revisions` 已支持定向分页，但此前只有 CLI `revisions` 能调用；MCP 客户端必须经终端子进程或改用带正文的 `doc_get`。`v0.27.0` 在 `TaskTreeMCPServer._register_tools()` 注册第 22 个只读工具 `doc_revisions`，直接委托同一领域方法，不复制 SQL、不新增领域参数、表、事件或写路径。输入为必填 `document_id` 与可选 `limit`（1–100，默认 20）、`before`、`after`、`order`（`desc` 默认或 `asc`）、`include_archived`（默认 `false`）；Pydantic 边界与领域校验保持单一真源，非法参数、未知文档、归档拒绝仍走既有结构化错误信封。

成功结果直接复用领域字典：`document`、`latest_revision`、`revisions`、`limit`、`next_before`、`next_after`、`order`、`include_archived`。每项只有修订 ID、修订号、标题、内容 SHA-256、备注、创建者与创建时间；正文从未通过该工具返回，工具说明也提醒需要正文时用 `doc_get`。归档分支及归档文档默认拒绝，显式 `include_archived=true` 才返回同一元数据。正序页用 `next_after`、倒序页用 `next_before`；末页 `null` 不是清除消费者已保存的最高修订号。它是只读生成式工具，不放宽归档或正文边界；`mcp_server.py` 仍只是薄适配层。原 `v0.27.0` 标签的安装冒烟漏列该工具；`v0.27.1` 只修复发布清单并增加注册工具面对账契约，不改本节的运行时/MCP 约定。证据见[v0.27.1 发布验证记录](evidence/v0.27.1-release-verification.md)。

## 6.32 v0.28.0 MCP 审计时间线

`TaskTree.event_list` 已提供定向、过滤和有界分页的只读审计元数据，CLI `history` 也已复用；MCP 客户端此前仍要另起终端或 Python 进程才能核对任务与知识变更来源。`v0.28.0` 在 `TaskTreeMCPServer._register_tools()` 注册第 23 个只读工具 `event_list`，直接委托同一领域方法，不复制 SQL、不新增领域参数、表、事件、迁移或写路径。输入为可选 `limit`（1–100，默认 20）、`before_seq`（≥1）、`after_seq`（≥0）、`order`（`desc` 默认或 `asc`）、`since`/`until`、`entity_type`/`entity_id`、单值或多值事件类型 `event_type`/`event_types` 以及历史标签 `event_actor`/`event_actors`。后两者映射到领域的 `actor`/`actors`；MCP 的通用调用归属字段 `actor` 不能被同名历史过滤混用，过滤参数也不切换当前写入身份。单值与多值入口的互斥、严格排他边界、反向窗口拒绝、时间窗归一、未知事件的合法空页与归档实体历史可见性仍由领域校验单一真源决定。

响应直接复用领域字典：`project`、`schema_version`、`events`、`limit`、`order`、`filters` 与 `next_before`/`next_after`。每项只有序号、事件类型、写入方自述标签、已脱敏实体引用与创建时间；认领类事件仍由既有领域逻辑规范为叶子引用，不返回原始 `claim_id`、fence、事件载荷、任务说明或文档正文。`event_actor`/`event_actors` 只过滤历史自述标签，不认证也不会改变调用者，不能把结果提升为身份证明。倒序用 `next_before`，正序用 `next_after`；游标只续当前方向与切片，末页 `null` 不清除消费者保存的最高序号检查点，增量读取应把实际见过的最高序号作为排他 `after_seq` 并复用筛选与上界。工具为只读、幂等、非破坏，不改变归档策略或既有 22 个工具；安装冒烟的期望工具列表同步包含它，并由 AST 对账测试防止再次遗漏。证据见[v0.28.0 发布验证记录](evidence/v0.28.0-release-verification.md)。

## 6.33 v0.29.x 分支焦点总览

`v0.29.0` 扩展现有只读 `tree_overview(..., branch_id: str | None = None, max_depth: int = 2, limit: int = 100, cursor: str | None = None, include_archived: bool = False, dormant_after_days: int = 30)`。省略 `branch_id` 时保持主干为根与既有行为，响应 `branch_id=null`；指定时先校验 ID 语法，在只读事务内区分缺失、非分支与归档。未知节点返回 `NOT_FOUND`，叶子等非分支返回 `INVALID_NODE_KIND`，归档焦点只有显式 `include_archived=true` 才可读，否则返回 `ARCHIVED` 与显式包含提示。

`v0.29.1` 修复原标签的两处超前说明：`v0.29.0` 实际要求 `max_depth>=1` 且游标仅含偏移。现在焦点分支纳入结果且相对深度为 0；`max_depth` 的 0–10 校验只在该模式下接受 0，省略模式仍要求 1–10；`0` 只返回分支头，不展开后代且状态计数均为零。遍历、状态计数、深度截断与后续分页都只基于焦点子树，不扫描出的兄弟或祖先节点；后继活动时间仍按项目聚合，用于派生所选节点的休眠、归档可见性与有效认领摘要。跨页节点的认领信息不变，不暴露 `claim_id` 或 fence。`limit`、`cursor` 与 `dormant_after_days` 的范围、空页和分页稳定性沿用既有契约；概览专用游标携带规范化焦点身份或 `null` 表示全项目，不能拿其它焦点、主干/焦点互换或 `v0.29.0` 的旧格式游标静默切换范围；拒绝为 `INVALID_ARGUMENT`、`details.field=cursor`，需从头分页。响应新增顶层 `branch_id`，其余已有字段与节点形状保持；MCP 同名工具新增可选参数，CLI `overview --branch <UUID>` 透传并在人读范围标题与 JSON 回执中显示真实焦点。工具注册数仍为 23，不增表、迁移、schema v3 或写路径。

## 6.34 v0.30.0 续页游标的查询范围绑定

`v0.29.1` 只为树总览引入范围绑定，其他不透明游标仍只有偏移。偏移只有在原查询的同一行序列上才有意义：若拿一个筛选的 `next_cursor` 改传另一筛选、查询、分支或节点，旧实现会从新结果的某个偏移继续，静默漏项或混页。`v0.30.0` 将范围绑定扩展到 `leaf_list`、`search` 与 `node_get` 的四个分节；`tree_overview` 保留既有焦点绑定，`doc_revisions` 与 `event_list` 仍以修订号和事件序号为显式边界，不引入范围绑定游标。

- `leaf_list` 绑定规范化状态集合、精确认领人（或未指定）、规范化分支子树范围与 `include_archived`；旧单值 `status` 与 `statuses` 的等价写法产生同一范围。`search` 绑定不区分大小写的查询词、去重并排序的类型集合、规范化分支范围与 `include_archived`；重复类型或查询大小写变化不改变范围。
- `node_get` 绑定规范化节点 ID、分节（`children`/`documents`/`outputs`/`sediments`）与 `include_archived`。四个分节互不通用，也不能把某节点游标用于另一节点；清单的过滤、排序、边界、分页稳定性与脱敏字段不变。
- `limit` 不属于范围，续页可调整；改变范围或使用缺少可验证范围信息的旧格式游标，返回 `INVALID_ARGUMENT`，`details.field` 指向相应游标参数（CLI 保留 `--*-cursor` 对应名称），需对新视图从第一页读取。范围不包括 cursor 自身之外的请求可变项，不能以换游标重放已改变的业务操作。
- 游标仍是不可手改或构造的不透明字符串；绑定只约束续页，不扩大读取权限、不绕过归档检查、不改变只读事务快照。响应字段与 CLI JSON 形态不变，工具注册仍为 23，schema v3，无迁移或新写入口。帮助文字与独立技能明确提示保留原范围；测试使用同视图续页与跨范围拒绝的对照回归。

## 6.35 v0.31.0 树总览续页的渲染上下文绑定

`v0.30.0` 之后的概览游标仅绑定规范化焦点，仍可能在改变深度、归档可见性或休眠阈值后把旧偏移应用到新的节点序列与派生状态计数。`v0.31.0` 为 `tree_overview` 构造的规范化上下文包含 `branch_id`（UUID 小写或 `null`）、`max_depth`、`include_archived`、`dormant_after_days`；复用领域 `_encode_scoped_cursor` / `_decode_scoped_cursor`，范围为 `tree_overview`，参数字段为 `cursor`。同一上下文下可调整 `limit`，改变任一选项、跨入口复用或使用旧版无范围游标一律返回 `INVALID_ARGUMENT`，不执行新的筛选续页。

概览原有的旧版编码/解码 helper 已由该统一入口替代；不改变响应字段、SQL 查询、深度零、归档与脱敏行为，仍只读、23 个 MCP 工具、schema v3，无迁移或写入口。边界样例见 `tests/test_cursor_binding.py`，CLI 与 MCP 回归分别见 `tests/test_cli_overview.py`、`tests/test_mcp.py`；验证范围见[v0.31.0 发布验证记录](evidence/v0.31.0-release-verification.md)。

## 6.36 v0.32.0 按不可变修订 ID 定点读取

沉淀的 `source_doc_revision_id` 是不可变的修订主键，但原 `TaskTree.doc_get(document_id, *, revision_no=None, include_archived=False)` 与 MCP/CLI 均要求先知道文档 ID。`v0.32.0` 新增可选 `revision_id: str | None = None` 并把 `document_id` 改为 `str | None = None`：两者至少提供一个；只给 `revision_id` 时，在同一只读事务中先从 `document_revisions` 查所属 `document_id` 与 `revision_no`，再复用既有文档、归档、修订和响应查询；同时给 `document_id` 时校验二者属于同一文档，不同则 `INVALID_ARGUMENT`、`details.field=document_id`。`revision_id` 与 `revision_no` 是备选选择器，互斥，同时给时为 `INVALID_ARGUMENT`、`details.field=revision_id`；无选择器时 `details.field=document_id`。两个 UUID 参数沿用 `_require_id`，未知修订返回 `NOT_FOUND`、`details={"entity": "document_revision", "id": revision_id}`，归档仍由所属节点决定，显式 `include_archived=true` 才可读。返回仍为原有 `document`、`revision`、`latest_revision`、`is_latest` 与 `include_archived`，不修改正文或元数据，快照与历史记录保持。

MCP `doc_get` 仍是同一个工具（共 23 个），参数 `document_id` 改为可选并新增可选 `revision_id`，`revision_no` 与 `include_archived` 保持，领域层是校验单一真源。CLI 保留 `task-tree doc` 与 `--revision N`，新增 CLI-only `task-tree revision <revision_id> [path] [--include-archived] [--json]`；它直接复用领域读取，非新 MCP 工具，缺库返回 `NOT_FOUND` 且不初始化，不认领或写库。人读输出沿用 `_print_doc` 并显示实际命令名，JSON 的 `command="revision"` 保留原领域字段并附加版本与规范化工作区路径；`doc` 的现有字段与命令名保持。不新增表、schema v3 变更、迁移、写入口或缓存。

领域用例见 `tests/test_documents.py`，CLI 回归见 `tests/test_cli_doc.py`，MCP 协议与 stdio 回归见 `tests/test_mcp.py`；验证范围见[v0.32.0 发布验证记录](evidence/v0.32.0-release-verification.md)。

## 6.37 v0.33.0 节点祖先路径

只拿到叶子 ID 的调用方此前需根据 `parent_id` 逐级查询才能还原归属路径。`TaskTree.node_get` 在同一只读事务中从目标节点找到直接父节点，以 `_ancestor_briefs` 的递归 CTE 沿 `parent_id` 上溯，再按深度倒序返回根到父的 `ancestors`。数组是顶层字段，每项固定为 `{id, kind, title, archived_at}`；只暴露导航摘要，不展开关联集合，也不泄露认领凭证。根节点为 `[]`，目标节点自身不在路径中。返回的 `archived_at` 是祖先自身标记，不表示目标继承归档；目标归档门禁、默认隐藏归档、显式 `include_archived=true` 与既有原子快照语义保持。`children`、`documents`、`outputs`、`sediments` 四节的返回结构和续页范围绑定不变。CLI `show` 保留 JSON 的 `ancestors` 并在人读输出打印路径；MCP `node_get` 同增该字段，工具数与 schema 不变，无新表、迁移、缓存或写入口。

领域与 CLI 回归见 `tests/test_tree.py`、`tests/test_cli_show.py`，MCP 协议层和真实 stdio 回归见 `tests/test_mcp.py`；本地、分发与真实树证据见[v0.33.0 发布验证记录](evidence/v0.33.0-release-verification.md)。

## 6.38 v0.34.0 祖先摘要文档导航

`v0.34.0` 在 `node_get` 的每个祖先项上增加固定字段 `summary_document`。同一递归 CTE 沿父链取得根到父的节点后，服务层按 `documents.node_id` 与 `role='summary'` 左连接该文档及其最新 `document_revisions`；无摘要时为 SQL `NULL`，映射为 JSON `null`。有摘要时复用节点文档列表的 `_document_metadata` 形状：`id`、`node_id`、`role`、`title`、`current_revision`、`content_sha256`、`created_by`、`created_at`、`revision_created_at`。唯一部分索引保证每个节点至多一个 `summary`，`material` 文档不参与选择；元数据只取最新修订，不返回 `content`，读取正文必须另调 `doc_get`。归档标记只是导航；此查询不解除所属分支归档门禁，带 `include_archived=true` 才能读归档摘要正文。

CLI `show` 的 JSON 携带同一字段；人读保留原 `Ancestors:` 路径，为有摘要的祖先各打印一行 `Ancestor summary: [kind; archived?] 祖先标题 (祖先 ID) -> 摘要标题 (摘要 ID), revision N`，不输出正文。MCP 仍只有 23 个工具，`node_get` 无参数变化，仅输出多字段并澄清说明；四节分页与范围绑定游标、只读事务、快照、表、迁移和写入口均不变。领域、CLI 的红测先因旧结构缺少字段而失败，MCP 正例在实现后补齐。

回归见 `tests/test_tree.py`、`tests/test_cli_show.py`、`tests/test_mcp.py`；本地、安装、宿主与真实树边界见[v0.34.0 发布验证记录](evidence/v0.34.0-release-verification.md)。

## 6.39 v0.35.0 文档修订只读文本差异

`v0.35.0` 让领域、MCP 与 CLI 共用 `TaskTree.doc_diff`：在打开读取事务前校验 `document_id`、正整数修订号、`context_lines`（0–20）、`max_lines`（1–500）与布尔归档选项；事务内执行既有文档归档门禁，用 `MAX(revision_no)` 得最新修订号并只读取两个指定修订的标题、修订号与正文，缺任一修订返回 `NOT_FOUND`。它用 Python 标准库 `difflib.unified_diff(before["content"].splitlines(), after["content"].splitlines(), fromfile=f"r{from_no}", tofile=f"r{to_no}", n=context, lineterm="")` 产生统一格式差异，再以 `max_lines` 切片，`total_lines` 是截断前完整差异行数，`returned_lines`/`omitted_lines`/`truncated` 对应实际返回、省略和是否截断；`changed` 只表示差异列表非空，不能替代修订号或元数据比较。方向完全按 `from_revision` → `to_revision`，相同修订和同文异号可为空。它不执行语义判断、审批、合并或回滚，不更新文档或写事件。

MCP 第 24 个只读工具 `doc_diff` 以薄封装委托该领域方法，参数为必填 `document_id`、`from_revision`、`to_revision` 与可选 `context_lines`、`max_lines`、`include_archived`，返回同一领域结果。CLI `task-tree diff <document_id> [path] --from-revision N --to-revision N` 透传同一约束，`--context`/`--max-lines` 对应领域参数，`--json` 增 `command="diff"`、`version` 与 `workspace` 并保留领域字段；人读显示比较方向、上下文与差异、行数及截断提示，参数错误带 `--json` 时仍为结构化错误且不初始化缺失工作区。仍 schema v3，无新表、迁移、写入口或对旧工具的变化；工具参考与恢复指引不把该文本 diff 夸大为领域评审。证据见[v0.35.0 发布验证记录](evidence/v0.35.0-release-verification.md)。

## 6.40 v0.36.0 完整产出与沉淀直读

`v0.36.0` 的 `TaskTree.output_get(output_id, include_archived=False)` 与 `sediment_get(sediment_id, include_archived=False)` 在开启只读事务前以既有 `_require_id` 校验不可变 UUID、以 `require_bool` 校验归档布尔。产出查询按主键读取 `outputs.id,node_id,kind,title,summary,ref,created_by,created_at`，再查所属节点的 `archived_at`：默认归档返回 `ARCHIVED`，`details.node_id` 指向叶子；显式包含才返回 `{"output": ...}`。不连接节点资料、不选择 `claim_id/fence` 或幂等键；未知 ID 为 `NOT_FOUND`，非法布尔不做隐式字符串强转。沉淀查询按主键读取 `sediments.id,target_node_id,source_node_id,source_output_id,source_doc_revision_id,summary,created_by,created_at`，只按目标分支归档状态门禁，显式包含才返回 `{"sediment": ...}`；不连接来源节点/产出/文档，不推断来源状态或升格影响。两者无写语句、无事件、无缓存，仍 schema v3。

MCP 第 25、26 个工具 `output_get`、`sediment_get` 是薄封装，必填字符串 ID、可选布尔 `include_archived=False`，沿用只读注解与领域错误信封；注册面本章从 24 增至 26，旧工具输入输出不变。CLI 新增只读 `task-tree output OUTPUT_ID [PATH] [--include-archived] [--json]`、`sediment ...`，完整打印摘要与引用、空摘要 `(empty)` 与缺失引用 `(none)`，JSON 只增加 `command/version/workspace`，缺库不初始化。技能主入口保持 ≤10000 UTF-8 字节，详细参数、归档恢复提示放在 `references/tools.md` 与 `references/recovery.md`。证据见[v0.36.0 发布验证记录](evidence/v0.36.0-release-verification.md)。

## 6.41 v0.37.0 文档正文有界行窗口

`TaskTree.doc_excerpt(document_id, *, revision_no=None, start_line=1, max_lines=80, include_archived=False)` 在委托完整 `doc_get` 前校验 `start_line` 为至少 1 的整数、`max_lines` 为 1–500 的整数；未知文档或修订、归档门禁与 `include_archived` 的严格布尔检查由同一读取路径保持。`doc_get` 仍返回完整正文，`doc_excerpt` 只把它的正文按 Python `str.splitlines()` 切成逻辑行并移除返回窗口的最后一层正文，保留 `revision` 身份、`latest_revision`、`is_latest` 及文档信息，不返回完整正文副本。`start_line` 允许空文档从 1 读取空窗；非空文档起点超过 `total_lines` 时返回 `INVALID_ARGUMENT`，`details.field="start_line"` 并给出起点和总行数。窗口的 `end_line` 是包含式末端，空窗为 `null`；`content` 为最多 `max_lines` 个逻辑行以 LF 连接（末尾无换行），`returned_lines` 是窗口行数，`total_lines` 是整篇逻辑行数，`omitted_lines` 为窗口外的总行数，`has_more` 判断是否还有后继，`next_start_line` 在尚有后继时是下一窗口起点，否则为 `null`。这些字段让读者只携带文档 ID、所选修订与归档意图继续滚动，不改变修订或缓存窗口；需要保留原换行或精确原文必须调用 `doc_get`。它不观测文档在两次调用间的版本需求，因为修订不可变，指定修订号即可继续同一历史版本。

MCP 第 27 个只读工具 `doc_excerpt` 以薄封装委托该领域方法，必填字符串 `document_id`，可选 `revision_no`、`start_line`、`max_lines`、`include_archived`，沿用只读、幂等、非破坏注解与结构化错误信封。CLI `task-tree excerpt <document_id> [path] [--revision N] [--start-line N] [--max-lines N] [--include-archived] [--json]` 透传同一约束；`--json` 保留领域结果并附加 `command="excerpt"`、`version` 和 `workspace`，缺库返回 `NOT_FOUND` 且不初始化。人读输出身份、窗口行范围、总行数、截断/后续提示与窗口正文，提示下一次用 `--start-line <next_start_line>`，并要求仍带正确的文档 ID、修订号与归档选项。该窗口不是 diff、搜索、修订目录或精确原文回读；不写任务、文档修订或事件，无新表、迁移、缓存或写入口，schema v3 与旧工具不变。证据见[v0.37.0 发布验证记录](evidence/v0.37.0-release-verification.md)。


## 6.42 v0.38.0 文档修订有界行定位

`TaskTree.doc_find(document_id, query, revision_no=None, start_line=1, limit=20, include_archived=False)` 先用既有 `require_text(..., max_length=200, single_line=True)` 校验查询，再要求 `start_line` 为至少 1 的整数、`limit` 为 1–50 的整数；不合法输入在任何读取前被拒绝。其后委托 `doc_get` 取得指定或最新修订并保持未知文档/修订、不可变 UUID 与归档门禁；所选修订的 `content` 仅用于本次派生，不写回或缓存在数据库中。文本按 Python `str.splitlines()` 划分为逻辑行，从 `start_line` 起逐行做 Unicode `casefold()` 子串匹配，不展开跨行、正则或词干。调用方传入的查询去首尾空白后保存并回显，行内多次出现只对应一个匹配。

响应带 `document`、无正文的 `revision`、`latest_revision`、`is_latest`、规范化 `query`、`start_line`、`limit`、`matches`、`returned_matches`、`total_lines`、`total_matches`、`omitted_matches`、`has_more`、`next_start_line`。每项匹配只有一基 `line_no` 及复用 `_make_snippet` 的有界单行 `snippet`（至多 200 字符，命中居中，长行带省略号），不返回整篇正文。`total_matches` 只统计起点之后且含命中的逻辑行数，`omitted_matches = total_matches - returned_matches`，`next_start_line = matches[-1].line_no + 1`，仅尚有后续命中时非空。它是下一次检索的起始位置，不是可校验的不透明游标、快照或权限；跨修订重复查询须保留同一修订号，空页即可判定在该修订下无更多匹配。空文档或没有匹配返回空列表和 `has_more=false`；非空文档的起点超过总行数则 `INVALID_ARGUMENT`（`details.field=start_line`），空文档允许从 1 查询。归档沿用 `doc_get`，未知文档/修订为 `NOT_FOUND`。

MCP 第 28 个只读工具 `doc_find` 是薄封装：必填 `document_id`、`query`，可选 `revision_no`、`start_line`、`limit`、`include_archived`，沿用只读/幂等/非破坏注解与结构错误信封。CLI `task-tree find <document_id> <query> [path] [--revision N] [--start-line N] [--limit N] [--include-archived] [--json]` 透传同一领域约束；`--json` 附 `command="find"`、`version`、`workspace`，缺库返回 `NOT_FOUND` 且不初始化。人读只显示所选修订、查询、匹配行号和有界片段，提示从 `next_start_line` 以同一修订、查询与归档选项续读。它不写文档修订、任务、认领或事件，无新表、迁移、缓存或写入口；schema v3 与既有 27 个工具契约不变。证据见[v0.38.0 发布验证记录](evidence/v0.38.0-release-verification.md)。


## 6.43 v0.39.0 文档定位的邻接上下文预览

`doc_find` 复用 `limits.DEFAULT_DOC_FIND_CONTEXT_LINES=0` 与 `MAX_DOC_FIND_CONTEXT_LINES=5`；领域方法在原有关键字参数间新增 keyword-only 参数 `context_lines`，默认 0。`require_int` 在任何读取前拒绝非整数及 0–5 之外的值，`details.field=context_lines`。取得匹配行号后，每个当页命中独立派生 before 窗口 `max(1,line_no-context_lines)..line_no-1` 与 after 窗口 `line_no+1..min(total_lines,line_no+context_lines)`；空预算直接得到两个空列表。邻接项复用 `_make_snippet`，因此片段规范化且至多 200 字符，长行只保留命中附近的有界窗口或前缀；它是有损预览，不是可回写的正文。各命中独立开窗，允许互相重叠和重复同一邻行；仅装饰本页命中，不参与命中发现或分页。

响应在原有字段外增 `context_lines`；每个匹配保留 `line_no`/`snippet` 并有 `context_before` 与 `context_after`，均为 `{line_no,snippet}` 的有序列表。`returned_matches`、`total_lines`、`total_matches`、`omitted_matches`、`has_more` 与 `next_start_line` 完全由命中行和 limit 决定，不受上下文预算影响。精确相邻行的原样逻辑窗口仍由 `doc_excerpt` 提供，完整存储文本仍由 `doc_get` 提供。查询不写数据库，无新表、迁移、缓存或写入口，仍为 schema v3 和 28 个 MCP 工具。MCP 同名工具只在原参数之后加可选 `context_lines`，沿用只读/幂等/非破坏注解；CLI `find` 增 `--context N` 默认 0，`--json` 透传邻接字段，人读只在预算大于 0 且返回匹配时显示预算提示与每项前后片段。证据见[v0.39.0 发布验证记录](evidence/v0.39.0-release-verification.md)。

## 6.44 v0.40.0 有界只读 Markdown 文档大纲

`doc_outline` 复用 `limits.DEFAULT_DOC_OUTLINE_LIMIT=20` 与 `MAX_DOC_OUTLINE_LIMIT=100`。领域方法先以严格整数校验 `start_line >= 1` 与 `limit` 为 1–100；再经 `doc_get` 取得最新或所选历史修订并保留未知文档/修订与归档门禁。仅从局部副本取正文，按 `str.splitlines()` 划分逻辑行；空文档只接受起点 1，非空文档起点超过总行数时报 `INVALID_ARGUMENT`。标题提取器只在行首至多三个空格后识别 1–6 个 `#` 且其后为空白或行尾的 ATX 行，跳过反引号与波浪号围栏内行，不识别 Setext、缩进代码、引用、HTML 或行内语法。标题先去可选闭合 `#` 序列与边界空白，再规范化为单行且至多 200 字符；长标题可能有省略号，不是可回写正文。只统计起点之后（含起点）的匹配，预算切片；`omitted_headings` 为总数减返回数，`has_more` 只据省略数，`next_start_line` 为最后返回标题的下一行且仅 `has_more` 非空。响应包含 `document`、无 `content` 的修订元数据、`latest_revision`、`is_latest`、`start_line`、`limit`、`headings`、`returned_headings`、`total_lines`、`total_headings`、`omitted_headings`、`has_more`、`next_start_line`。不返回正文；它不是标题页一致性快照或签名游标，要稳定续读须保留修订号。

MCP 第 29 个只读工具 `doc_outline` 薄封装同一签名（`document_id`、`revision_no=None`、`start_line=1`、`limit=20`、`include_archived=False`），沿用只读/幂等/非破坏注解及结构化信封。CLI `task-tree outline <document_id> [path] [--revision N] [--start-line N] [--limit N] [--include-archived] [--json]` 透传领域校验，缺库返回 `NOT_FOUND` 且不初始化；JSON 附 `command="outline"`、`version`、`workspace`，人读只打印修订元数据、标题行号/级别/标题、计数与续读提示。查询不写数据库、无新表/迁移/事件/缓存/写入口；仍 schema v3。验证见 `docs/evidence/v0.40.0-release-verification.md`。

## 6.45 v0.41.0 只读文档大纲的单行 Setext 补全

`v0.41.0` 保持 `TaskTree.doc_outline`、MCP `doc_outline` 与 CLI `outline` 的签名、29 工具、schema v3 及只读/幂等/非破坏边界不变，只扩展 `_markdown_outline_headings` 的轻量识别。ATX 仍按原规则优先；一个单行 Setext 标题要求其紧邻前一行是普通文本段落行，且当前行去掉尾空白后全为 `=`（1 级）或 `-`（2 级）。此时标题取段落行、`line_no` 是该文本行的逻辑行号、`level` 为 1/2、`title` 仍规范化为单行且至多 200 字符；下划线行不单独成为标题，不计作正文首行。段落后紧跟合法下划线按 Setext 解释，不当作分隔线。缩进至多三个空格的普通文本才可作标题；空行、ATX、缩进代码、围栏代码、引用和列表/分隔线样式的行不能开启新段落，多行段落不猜测标题。它仍不是完整 Markdown AST：HTML 块未专门解析，列表项文字、带属性/内联格式的文本不转为结构标题；只读查询不返回正文，不写修订、事件或缓存。分页、总数、`next_start_line=最后返回标题行号+1` 和跨页保留修订号的语义保持不变。实现与回归证据见 `docs/evidence/v0.41.0-release-verification.md`。

## 6.46 v0.42.0 只读文档大纲返回章节闭区间末行

`v0.42.0` 在既有 `TaskTree.doc_outline`、MCP `doc_outline` 与 CLI `outline` 的每个标题对象中增加 `section_end_line`，不改变签名、29 个工具、schema v3、识别器或只读边界。`_markdown_outline_headings(lines)` 提取当前修订的全部 ATX 与单行 Setext 标题后，用层级栈赋范围：遇到新标题时，所有 `level >= 新标题.level` 的已开节以 `新标题.line_no - 1` 关闭；其余较低层级父节保持打开，包含当前更深子节；扫描结束后仍打开的节以 `len(lines)` 收口。因此范围是含端点的 `line_no..section_end_line`，由整篇已识别标题决定，分页不改变它；它只描述识别出的标题边界，不是完整 Markdown AST。

领域先生成并标注整篇标题，再按 `start_line` 过滤和按 `limit` 分页，所以返回项的末行与同修订未分页读取一致；`next_start_line` 仍为最后返回标题的 `line_no + 1`。CLI 的 JSON 透传四字段标题，人读在标题后显示 `(lines 起始行-结束行)`；MCP 描述同步声明闭区间、父子范围与分页独立性。查询不返回正文、不写数据库，无新表、迁移、事件、缓存或写入口。实现与回归证据见 `docs/evidence/v0.42.0-release-verification.md`。

## 6.47 v0.43.0 只读文档大纲按标题级别闭区间筛选

`v0.43.0` 保持 `TaskTree.doc_outline(document_id, *, revision_no=None, start_line=1, limit=20, min_level=1, max_level=6, include_archived=False)`、MCP `doc_outline` 与 CLI `outline` 的既有入口；后者增加 `--min-level`/`--max-level`。领域在读取文档之前用严格整数校验两个边界都在 1–6，再要求 `min_level <= max_level`，越界或倒置时以 `INVALID_ARGUMENT` 拒绝并保留有关字段。默认 1 与 6；响应始终在 `limit` 之后回显规范化后的 `min_level` 与 `max_level`。MCP 薄封装传入同名可选参数并沿用只读/幂等/非破坏注解；CLI JSON 透传，人读仅在范围非默认时打印 `Levels: Hmin-Hmax`，续读提示保留 `--revision`、`--min-level`、`--max-level` 与归档选项。

`_markdown_outline_headings(lines)` 仍先识别当前修订的全部 ATX 与单行 Setext 标题，并用层级栈为完整结构计算闭区间 `section_end_line`；领域方法随后才按 `start_line`、闭区间级别过滤，并以过滤后的有序序列计算 `total_headings`、`returned_headings`、`omitted_headings`、`has_more`、`next_start_line` 与 `limit` 分页。因此级别筛选和分页只改变返回哪些标题，不改变任一返回标题的整篇范围；父节仍包含所有更深子节，即使某个或多层子标题已被级别范围排除。空文档、范围无匹配或零命中返回空 `headings` 与 `has_more=false`，空文档仍只接受起点 1。保留历史/归档读取、`next_start_line` 续读保留同一修订号/级别边界/归档选项、ATX 优先及多行 Setext、列表项、HTML 的保守边界。查询不返回正文、不写数据库，无新表、迁移、事件、缓存或写入口；仍 29 工具、schema v3。回归与发布边界见 `docs/evidence/v0.43.0-release-verification.md`。

## 6.48 v0.44.0 终态叶子完成时间读模型

`v0.44.0` 保持 `TaskTree.leaf_list` 的签名与每项结构（新增可空字段），并在 `TaskTree.node_get`、MCP `leaf_list`/`node_get` 及 CLI `leaves`/`show` 的只读结果暴露 `closed_at`；没有新工具或输入参数，仍 29 工具、schema v3。`leaf_list` 每项都有 `closed_at`，`node_get` 只在其顶层增加；它不进入 `node` 对象，不替代 `updated_at`，也不改变祖先、分节或认领摘要。

`_latest_leaf_finish_times(conn, project_id, node_id=None)` 对 `events` 按项目和实体类型 `node` 筛选 `type='leaf.finished'`，按 `entity_id` 分组只取 `MAX(seq)` 对应事件的 `created_at`；`leaf_list` 在读取当前有效状态后只为当前有效状态属于终态集合的项投影该时间，`node_get` 同样仅在当前有效状态为 `done`/`dropped` 时输出，否则为 `null`。隐藏或归档导致的可见性由原有入口处理，不改变这一派生规则。认领凭据、关闭备注和事件原始载荷从不进入读模型。

同一叶子重开后完成事件的最新序号仍保存在历史中，但当前有效状态不是终态，因此输出 `null`；再次完成会产生更晚的完成事件并回到时间值。升格节点不再是叶子，旧终态事件即使存在也不投影。对没有 `leaf.finished` 的旧库数据只返回 `null`，不补写；查询不创建表、迁移、事件或任何写入口。CLI 人读只对非空 `closed_at` 显示完成时间，JSON 保留可空字段；原始历史事件仍在 `event_list`/`history` 中按原规则可审计。实现、回归与发布边界见 `docs/evidence/v0.44.0-release-verification.md`。

## 6.49 v0.45.0 只读文档大纲返回父标题行号

`v0.45.0` 保持 `TaskTree.doc_outline`、MCP `doc_outline` 与 CLI `outline` 的参数、分页和既有字段，只给 `headings` 每项增加可空整数 `parent_line_no`；没有新工具、参数或写入口，仍 29 工具、schema v3。

`_markdown_outline_headings` 仍先识别完整、未筛选的 ATX 与单行 Setext 标题，并在维护章节闭区间的同一 `open_sections` 栈里，于弹出所有 `level >= 当前标题 level` 的开节之后、压入当前标题之前，记录 `heading["parent_line_no"] = open_sections[-1]["line_no"] if open_sections else None`。因此父指针是全篇最近先前的更低级标题源行号；同级/更高级标题会关闭旧分支，跳级标题挂到最近仍更低的祖先，无更低级祖先时为 `null`。它与 `section_end_line` 独立：后者向后找章节终点，前者只指向祖先。

所有标题都先获得完整父指针和章节闭区间，级别范围筛选、`start_line`、计数和分页随后才执行；隐藏父项不会改写子项的指针，续读也不改变结构。CLI JSON 透传字段，人读的范围后缀为 `(parent none; lines a-b)` 或 `(parent N; lines a-b)`。保守识别、归档与只读边界不变；实现、回归及发布事实见 `docs/evidence/v0.45.0-release-verification.md`。

## 6.50 v0.46.0 树总览按整棵子树的近期活动排序

`v0.46.0` 在既有 `TaskTree.tree_overview(..., sort="created"|"recent")`、MCP `tree_overview.sort` 与 CLI `overview --sort` 增加可选排序模式，默认 `created` 保持按 `(created_at, rowid)` 的稳定创建顺序。仍只读、29 个 MCP 工具、schema v3；不新增表、迁移、事件或写入路径。`sort` 在参数校验中使用严格枚举：领域接收精确字符串 `created` 或 `recent`，空串、大小写变体、`null`、整数和布尔值返回 `INVALID_ARGUMENT`（`details.field=sort`）；MCP 的 `Literal` 输入 schema 在进入领域前拒绝枚举外的值，CLI 由参数解析和领域双重约束。

总览原本已为休眠提示把每个节点的 `updated_at`、认领获取/续租/释放时间、文档修订/产出/沉淀创建时间汇总为整棵子树的最新活动 `subtree_activity`，并对全项目所有可见/归档节点反向折叠，不受 `branch_id`、`max_depth` 或当前页限制。本版复用这一映射：仅当 `sort=recent` 时，对每个父节点的兄弟列表按 `subtree_activity.get(child["id"], "")` 降序做稳定排序；时间缺失以空串垫底，时间相同保留原 `(created_at, rowid)` 顺序。该步骤发生在广度优先遍历之前，所以兄弟组可重排、后代按各层规则重排，而父节点永远先于自己的后代；节点深度、每页 `limit`、截断原因、`leaf_status_counts`、`total_visible_nodes` 与 `dormant` 字段的判定未改。`created` 不排序，旧输出顺序逐字保持。

规范化 `sort_value` 加入总览游标上下文，与 `branch_id`、`max_depth`、`include_archived`、`dormant_after_days` 一起参与绑定。省略 `sort` 默认 `created`；把旧版不含排序的游标用于 `recent`、或把一种模式的游标换到另一种，因上下文摘要不匹配返回 `INVALID_ARGUMENT`、`details.field=cursor`。同一模式可改 `limit` 继续分页。返回值顶层回显 `sort`，CLI JSON/MCP 透传；人读仅在非默认模式打印 `Filters: sort=recent`。实现、回归及发布事实见 `docs/evidence/v0.46.0-release-verification.md`。

## 6.51 v0.47.0 叶子工作队列按最近更新排序

`TaskTree.leaf_list` 在既有 AND 筛选之后取匹配叶，以 `(updated_at, created_at, rowid)` 表达每个叶的稳定排序：`sort=created` 保持原创建顺序，`sort=updated` 按叶自身 `updated_at` 降序做 Python 稳定排序，同一时间保持原创建顺序。实现不得把 `tree_overview` 的 `subtree_activity` 或 `last_activity_at` 用于此队列，文档、产出、沉淀、认领或子叶变动不会仅因发生在下属而提升父叶；这里只读叶节点已有 `updated_at`，不重算、不补写、不新增列。匹配集合、`total_matches`、分页窗口、`closed_at` 派生与归档/状态/认领过滤均不变。

规范化 `sort` 与状态、认领人、分支范围、归档选项一起绑定 `next_cursor`，同模式可改 `limit`。省略值等价 `created`；把 `created` 游标用于 `updated`、把 `updated` 游标省略排序、复用旧格式或跨范围均返回 `INVALID_ARGUMENT`、`details.field=cursor`，须从头分页。领域以严格字符串枚举拒绝空串、大小写变体、`null`、整数和布尔值；MCP 输入 schema 与 CLI choices 在入口校验。响应顶层回显 `sort`，CLI JSON/MCP 透传，人读只在非默认模式打印 `Filters: sort=updated`。实现、回归及发布事实见 `docs/evidence/v0.47.0-release-verification.md`。

## 6.52 v0.48.0 叶子工作队列按最近终态完成时间排序

`TaskTree.leaf_list` 先按既有状态、当前认领人、分支子树与归档选项做 AND 过滤，并为匹配叶构造与 `v0.47.0` 相同的只读条目；每项 `closed_at` 只在当前有效状态为 `done`/`dropped` 时取最新 `leaf.finished` 时间，其余为 `null`。`sort=created` 保持原稳定创建顺序，`sort=updated` 仍只按叶自身 `updated_at` 稳定降序；新增 `sort=closed` 用 `(closed_at 非空, closed_at 或空串)` 做 Python 稳定降序排序，因此非空的终态完成时间先按 UTC 时间倒序，空值项在后，终态并列与后一组都保持初始创建顺序。不能直接比较 `None`，也不能把 `updated_at`、历史完成或子树活动当作 `closed_at`。

排序在匹配集合上、`offset`/页预算之前完成；过滤语义、`total_matches`、条目字段、`closed_at` 派生、归档与认领读取均不变，排序不写事件或节点时间。规范化 `sort` 与状态、认领人、分支范围、归档选项一起绑定 `next_cursor`，同模式可改 `limit`；省略值等价 `created`，跨排序、省略绑定值、旧格式或跨范围返回 `INVALID_ARGUMENT`、`details.field=cursor`，须从头分页。领域以严格字符串枚举拒绝空串、未知值、大小写变体、`null`、整数和布尔值；MCP 输入 schema 与 CLI choices 在入口校验。响应顶层回显 `sort`，CLI JSON/MCP 透传，人读只在非默认模式打印 `Filters: sort=...`。实现、回归及发布事实见 `docs/evidence/v0.48.0-release-verification.md`。

## 6.53 v0.49.0 树总览节点级子树进度汇总

`TaskTree.tree_overview` 已在一次读取中加载全项目节点、有效状态和认领并构造选定焦点的遍历序 `order`。本版在原有 `subtree_activity` / `subtree_active` 反向折叠旁增加每节点五状态计数 `subtree_counts`，初值为五键全零；按 `order` 反向（后代先于祖先）处理，若 `include_archived=false` 且该节点自身或任一祖先已被归档，则整项跳过、不向父累加；否则叶节点按 `effective_status` 给自己加一，再把该节点计数逐键加到其父（若有）。因此分支得到整棵当前可见子树的进度，叶节点得到自身状态，归档边界在整棵被隐藏子树的最上层截断。算法只用本次查询现有的节点行、有效状态 SQL 与归档可见性，不新增表、列、迁移或写入口。

每个返回节点新增 `subtree_leaf_status_counts = {"open": int, "in_progress": int, "blocked": int, "done": int, "dropped": int}`。该汇总不受 `branch_id` 焦点之外的数据、`max_depth`、`limit` 当前页、`cursor`、`sort` 或截断影响；同一节点从不同页、不同排序或聚焦其祖先读取时结果相同（在相同 `include_archived` 下），是读取时即时派生而非历史累计。顶层 `leaf_status_counts` 算法逐字保持：只遍历深度内当前可见节点并统计其中的叶；所以深层尚未返回的叶、仅因当前页未返回的叶不进入顶层计数，却仍属于其祖先的节点汇总。叶的节点汇总与其 `effective_status` 一致：终态取当前 `done`/`dropped`，有有效未过期租约取 `in_progress`，阻塞保持 `blocked`，其余 `open`；过期租约、释放或重开在读取时按有效状态反映，不修改节点 `updated_at` 或事件。

CLI 人读在 branch 类型标签的 `children=N` 后追加 `leaves:`：只列非零的 `open`、`in_progress`、`blocked`、`done`、`dropped`（按 `LEAF_STATUSES` 顺序以逗号分隔），没有可见叶时为 `leaves: none`；leaf 的 `leaves` 状态不重复附加进度。休眠、归档、活动认领和截断提示保持原位置与触发条件；`--json` 与 MCP 返回所有节点（包括 leaf）的完整五键对象。新字段向后兼容：旧调用方忽略即可，旧请求参数、顶层旧字段和分页顺序不变。实现与发布证据见 [v0.49.0 发布验证记录](evidence/v0.49.0-release-verification.md)。

## 6.54 v0.50.0 树总览按整棵可见子树叶状态筛选

`TaskTree.tree_overview` 在既有节点有效状态与有效认领读取后，于 BFS 深度截断、排序、顶层计数和分页之前计算候选可见集。新增参数为可选叶状态集合：`None` 保留旧行为；否则由领域严格验证为非空字符串序列并只接受 `LEAF_STATUSES`，按固定五态顺序去重规范化。对每个候选节点用整棵现有可见子树（继承归档边界遵循 `include_archived`，与 `v0.49.0` 的 `subtree_counts` 同一折叠）判断是否存在至少一个有效叶状态命中；未命中的节点及其后代不进入筛选视图，不占深度或页预算。叶自身按 `effective_status` 参与，因此只选 `done` 时返回含完成叶的分支及该完成叶自身。

扫描仍受 `max_depth`/`max_nodes` 预算约束，但是否截断按匹配视图判断：匹配后代若只为寻找候选而超过深度，则报告深度截断；若匹配节点超过页预算，则报告分页截断。`total_visible_nodes`、顶层 `leaf_status_counts` 和 `truncated` 取自筛选后的节点；每节点 `subtree_leaf_status_counts` 仍是未缩窄的整棵可见子树五态统计。`child_count`、归档、休眠、最近活动、活动认领等元数据沿用未按叶状态筛选的可见树，因此 `child_count` 不是匹配子节点数。节点级活动排序仍按原有 recent 规则；筛选只决定哪些节点所属的子树被展示，不改变同一父下匹配子树的相对排序或旧默认顺序。

领域响应回显规范化 `leaf_statuses`（省略为 `[]`），API/MCP 复用该只读结果。CLI `overview` 支持重复 `--leaf-status STATUS`，逗号不拆分；仅筛选激活时人读显示 `Filters: leaf_statuses=...`，`--json` 透传白名单。规范化状态集合与既有焦点、深度、`sort`、归档、休眠和页偏移一起编码进不透明游标并在续页校验；`limit` 可调整，等价的重复状态与固定排序消除后接受，省略/变更集合、旧格式或跨范围游标返回 `INVALID_ARGUMENT`、`details.field=cursor`。不新增 MCP 工具、表、迁移、事件或写入路径，仍 29 工具、schema v3；实现与发布事实见 `docs/evidence/v0.50.0-release-verification.md`。

## 6.55 v0.51.0 叶子工作队列直接父分支标题

`TaskTree.leaf_list` 在构造每个匹配叶的只读条目时复用本次读取已加载的项目节点映射，以自己的 `parent_id` 取直接父分支的当前 `title`，写入 additive 字段 `parent_title`；不新增查询、表、列或迁移。字段与 `parent_id` 相互印证但不互相替代，只提供直接父分支标题，不拼接祖先路径、不返回父分支摘要/正文或其他分支信息。它与叶标题、有效状态/认领、阻塞原因、归档标志、`closed_at` 同一读取快照，不改变筛选、排序、分页、总数、时间派生或游标上下文；`include_archived=true` 读到归档分支下的叶时仍报告直接父分支的当前标题。

CLI `leaves` 人读在每个叶标题下一行追加 `branch: <parent_title>`，只改变展示；`--json` 与 MCP 在叶条目透传 `parent_title`。领域 docstring、MCP 工具说明与技能参考同步说明字段用途和边界。它是纯只读响应增量，仍 29 个 MCP 工具、schema v3，不新增请求参数、表、迁移、事件或写入口；实现、回归、分发和宿主事实见 `docs/evidence/v0.51.0-release-verification.md`。

## 6.56 v0.52.0 树总览顶层整棵范围叶状态汇总

`TaskTree.tree_overview` 在既有的整棵作用域逆序 `subtree_counts` 折叠完成后，将整个作用域的汇总以顶层 `scope_leaf_status_counts` 返回；它固定包含 `open`、`in_progress`、`blocked`、`done`、`dropped` 五个整数键，汇总全项目或 `branch_id` 焦点子树的整棵当前可见子树叶，口径与节点级汇总相同，`include_archived` 决定整棵归档子树是否纳入，归档节点默认不参与。汇总在深度截断、排序、状态筛选和分页之前形成，因此 `max_depth`、`limit`、`next_cursor`、`sort`、`leaf_statuses` 均不会缩小它；旧顶层 `leaf_status_counts` 仍只描述本次深度与状态筛选内可见的匹配叶（不受分页大小影响）。

`v0.52.0` 只新增该响应字段，不新增查询、表、迁移、事件、输入参数或写路径，仍 29 个 MCP 工具、schema v3。`scope_leaf_status_counts` 是读取时的即时只读计数，不是历史累计或写回状态。CLI `overview` 人读顶部用 `Visible leaf status:` 与 `Scope leaf status:` 区分旧顶层计数与新增范围汇总；各节点原有的 `leaves:` 只读汇总与完整 `subtree_leaf_status_counts` 不变。机器调用方按 JSON/MCP 字段读取；实现、回归、分发和宿主事实见 `docs/evidence/v0.52.0-release-verification.md`。

## 6.57 v0.53.0 叶子工作队列标题片段筛选

`TaskTree.leaf_list` 新增可选关键字参数 `title_contains: str | None = None`；MCP `leaf_list` 透传同名参数，CLI `leaves` 用 `--title-contains TEXT`。查询先经公开输入校验去除首尾空白；剩余部分必须是 1–500 个 Python 字符的非空单行文本，不含控制字符或 Unicode 行/段分隔符（类别 `Cc`/`Zl`/`Zp`），否则为 `INVALID_ARGUMENT` 且 `details.field="title_contains"`。查询与每个叶自身 `title` 在匹配前都经过 `_fold_title_filter`：先 `unicodedata.normalize("NFKC", text).casefold()`，再对结果做一次 `unicodedata.normalize("NFKC", folded)`；只有折叠后的查询是折叠后标题的连续子串才命中。大小写或兼容字符并非笼统等价，只有经该折叠后结果相同的查询写法才彼此等价；内部空白不折叠、不分词，不把查询当正则/通配符，不搜索 `parent_title`、`brief`、产出或任何其他字段。

该条件与状态、认领人、分支范围及归档门禁是 AND；在已有行过滤后、排序及分页前执行。省略标题筛选时原有字段语义、排序和分页保持原样；`filters.title_contains` 为 `null`；提供时回显去除首尾空白后的原查询写法（不改成折叠值），返回标题保持原文，不写回规范化值。`next_cursor` 上下文绑定 `None` 或最终折叠字符串，因此只有折叠结果完全相同的查询写法可携带原游标并改 `limit`；换语义或复用其他筛选的游标返回 `INVALID_ARGUMENT`（`details.field=cursor`），须从头。它只读，不新增表、迁移、事件或写入口，仍 29 个 MCP 工具、schema v3。实现、回归、分发和宿主事实见 `docs/evidence/v0.53.0-release-verification.md`。

## 6.58 v0.54.0 叶子工作队列无有效认领筛选

`TaskTree.leaf_list` 新增可选关键字参数 `unclaimed: bool = False`；MCP `leaf_list` 透传同名布尔参数，CLI `leaves` 用 `--unclaimed`（不出现时为 `False`）。领域先以公开布尔校验拒绝非布尔值（`INVALID_ARGUMENT`，`details.field="unclaimed"`）。它读取与 `active_claim` 相同的当前有效认领口径：已有租约未过期且未释放的叶为已认领，不返回；从未认领、租约过期或显式释放的叶没有当前有效认领，在 `true` 时返回。它不查历史认领事件、不删除过期凭证，也不把认领过当成永久占用。`false`/省略只是不启用这个筛选，并不要求叶有认领。

该条件与状态、多状态、当前认领人、分支、标题及归档门禁按 AND 组合，在排序分页前应用。`filters.unclaimed` 始终回显布尔值（省略为 `false`）；光标上下文绑定该值，续页须保留，改变才拒绝旧游标。CLI 人读仅在启用时显示 `unclaimed=true`，JSON/MCP 透传；返回的 `leaves` 项、`active_claim` 展现、总数、排序、归档和其他筛选口径不变。它是只读参数增量，不新增表、迁移、事件或写入入口，仍 29 个 MCP 工具、schema v3。实现、回归、分发和宿主事实见 `docs/evidence/v0.54.0-release-verification.md`。

## 6.59 v0.55.0 叶子工作队列规范化标题排序

`TaskTree.leaf_list` 的 `sort` 新增允许值 `title`；MCP `leaf_list` 的 `sort` 枚举与说明同步，CLI `leaves --sort` 增加 `title`，JSON 与 MCP 透传规范化值。它沿用既有读取快照、AND 过滤、计数、分页和游标绑定：状态、多状态、当前认领人、无有效认领、分支、标题片段与归档先缩小匹配集合，`title` 再按叶自身标题经 NFKC→casefold→NFKC 折叠后的 Python 码点升序稳定排序，最后切片。折叠等价的并列项保留创建顺序；不使用 locale、拼音或数字自然排序，不按分支层级分组，也不以父分支标题或 `brief` 参与排序，返回的 `title` 保持数据库原文。

默认 `created` 与 `updated`、`closed` 的规则不变。仅 `title` 新增，响应 `sort` 回显规范化值，CLI 非默认时人读显示 `Filters: sort=title`；`next_cursor` 绑定排序名，续页须保留，换排序或旧游标被拒。非法排序值在领域、MCP schema 与 CLI choices 层拒绝。这是只读查询增量，仍 29 个 MCP 工具、schema v3，无新表、迁移、事件或写入入口。实现、回归、分发和宿主事实见 `docs/evidence/v0.55.0-release-verification.md`。

## 6.60 v0.56.0 叶子工作队列最早更新优先排序

`TaskTree.leaf_list` 的 `sort` 新增允许值 `updated_asc`；MCP `leaf_list` 的 `sort` 枚举与说明同步，CLI `leaves --sort` 增加 `updated_asc`，JSON 与 MCP 透传规范化值。它沿用既有读取快照、AND 过滤、计数、分页和游标绑定：状态、多状态、当前认领人、无有效认领、分支、标题片段与归档先缩小匹配集合，`updated_asc` 再按每个叶自身的 `updated_at` 升序稳定排序，最后切片；时间相同的并列项保留创建顺序。它只表示久未更新优先的浏览顺序，不筛选状态或有效认领，不判断是否阻塞或可接手，不把最近活动汇总到父分支，也不改写任何时间或返回字段。

默认 `created` 与 `updated`、`title`、`closed` 的规则不变。仅 `updated_asc` 新增，响应 `sort` 回显规范化值，CLI 非默认时人读显示 `Filters: sort=updated_asc`；`next_cursor` 绑定排序名，续页须保留，换排序或旧游标被拒。非法排序值在领域、MCP schema 与 CLI choices 层拒绝。这是只读查询增量，仍 29 个 MCP 工具、schema v3，无新表、迁移、事件或写入入口。实现、回归、分发和宿主事实见 `docs/evidence/v0.56.0-release-verification.md`。

## 6.61 v0.57.0 叶子工作队列更新时间窗筛选

`TaskTree.leaf_list` 新增可选关键字参数 `updated_since: str | None = None` 与 `updated_before: str | None = None`；MCP `leaf_list` 透传同名可选字符串参数，CLI `leaves` 使用 `--updated-since TIME` 与 `--updated-before TIME`。两个边界都必须是带显式 UTC 偏移（`Z` 或 `±HH:MM`）的 ISO 8601 扩展格式时间（日期、时分秒与可选小数秒）；先截断到毫秒再规范化为 UTC。基本/周日期写法、带秒的偏移、缺少偏移的本地时间、空值、非字符串、非法或越界日期时间均以 `INVALID_ARGUMENT` 拒绝，字段详情指向对应参数。省略任一或两者时该侧无限定，`filters.updated_since` 与 `filters.updated_before` 仍始终回显规范化 UTC 字符串或 `null`。

筛选只比较每个叶自身的 `updated_at`：在状态、多状态、当前认领人、无有效认领、分支、标题片段与归档门禁全部按 AND 过滤后、排序计数分页之前应用 `updated_since <= updated_at < updated_before`。相等边界是空区间；两者均给出且下界晚于上界时明确拒绝（`details.field="updated_before"`），不悄悄交换或扩大范围。它不检查认领到期、创建时间或父分支活动，不判断阻塞或是否可接手，不重算或改写任何时间，不改变排序、分页预算、归档口径、返回的叶字段或只读快照。

`next_cursor` 上下文绑定规范化后的上下界，同一 UTC 时刻的不同偏移写法等价并可续页，改边界须从头；省略与未设置等价。CLI 仅设置边界时人读 `Filters` 显示对应规范化 UTC 值，JSON 与 MCP 始终回显。它沿用既有读取快照，不新增工具、表、迁移、事件或写入入口，仍 29 个 MCP 工具、schema v3。实现、回归、分发和宿主事实见 `docs/evidence/v0.57.0-release-verification.md`。

## 6.62 v0.58.0 终端工作队列显示每片叶的更新时间

终端只读 `task-tree leaves` 的默认人读视图在每个叶标题和 `branch: <parent_title>` 行之后、可空 `closed: <closed_at>` 行之前增加 `  updated: <updated_at>`。它直接打印同一次 `leaf_list` 结果中该叶已有的 UTC `updated_at`，活动认领叶、未认领叶和终态叶一视同仁；`closed_at` 仍只按既有规则为当前终态显示，不由更新时间推断。

这是 CLI 人读展示增量，不改变领域/MCP/JSON 字段，也不改变任何筛选、排序、分页、游标、计数、归档、认领或写入路径。`updated_at` 不被重算或改写，不表示租约到期、父分支最近活动或是否可接手。仍 29 个 MCP 工具、schema v3，无新表、迁移或事件。实现、验证与发布事实见 `docs/evidence/v0.58.0-release-verification.md`。

## 6.63 v0.59.0 终端树总览可选显示每节点活动时间

终端只读 `task-tree overview` 增加 opt-in `--show-activity`。默认路径不改；启用后，对同一次 `tree_overview` 返回的每个节点（含叶），在标题行之后、递归子节点之前额外打印 `  last activity: <last_activity_at>`，字段为 `null` 时打印 `none`。值直接取该结果已有的 `last_activity_at`，该字段按领域既有口径汇总节点所在完整子树（含未显示及已归档后代）的直接或间接活动，不是仅节点自身更新时间。此选项不追加查询、不筛选节点、不改变 `sort=recent`、深度、分页、游标、计数或归档，也不判断有效认领、阻塞、可接手性或完成状态。

这是 CLI 人读展示选项，只读；默认不带选项的输出、`--json`、MCP 与领域字段不变。仍 29 个 MCP 工具、schema v3，无新表、迁移、事件或写入路径。实现、验证与发布事实见 `docs/evidence/v0.59.0-release-verification.md`。

## 6.64 v0.60.0 终端节点上下文可选显示节点自身更新时间

终端只读 `task-tree show` 增加 opt-in `--show-updated`。默认路径不改；启用后，对同一次 `node_get` 返回的节点，在 `Revision: N` 行之后额外打印 `Updated at: <updated_at>`。值直接取该结果已有的节点自身存储 UTC 更新时间，不取父分支、后续或整棵子树活动汇总，也不取派生的可空 `closed_at`。带活动认领、阻塞或终态、普通和归档节点均按同一规则显示；位置在可选的 `Archived at:`、`Closed at:` 与 `Active claim:` 之前。此选项不检查或续租认领，不改变来源更新或来源陈旧提示，不改变子节点、文档、产出、沉淀各节的分页、游标、归档或只读语义。

这是 CLI 人读展示选项，只读；默认不带选项的输出、`--json`、MCP 与领域字段不变。仍 29 个 MCP 工具、schema v3，无新表、迁移、事件或写入路径。实现、验证与发布事实见 `docs/evidence/v0.60.0-release-verification.md`。

## 6.65 v0.61.0 叶子工作队列按需返回存储详情

`TaskTree.leaf_list` 新增仅关键字参数 `include_details: bool = False`，由 `require_bool` 严格校验。它与 MCP `leaf_list` 与 CLI `leaves --include-details` 共用同一条读取路径：省略或 `false` 时保持紧凑叶摘要，不出现 `brief`、`done_criteria`；为 `true` 时，在筛选、稳定排序与游标切片完成后，仅为本次当前页各叶项加入查询行中按原样存储的 `brief` 与 `done_criteria`。空 brief 仍是空字符串，缺省或空的完成标准为 `null`；字段不裁剪、不规范化、不截断，不加载文档、产出、沉淀或父分支正文。CLI 的 JSON 与 MCP 返回该投影；CLI 默认人读仅对非空文本在叶的 `updated`（及可空 `closed`）行后显示缩进的 `brief:` / `done criteria:`，空字符串不打印区块。响应顶层不回显 `include_details`，`filters`、叶数量、顺序与其他字段均不因投影改变。

投影不参与筛选、搜索、排序、计数或分页预算，也不参与游标上下文绑定；同一查询在后续页切换 `include_details` 不需要重置游标，旧游标保持有效。它不改变归档门禁、认领有效性、状态派生或只读事务，不产生事件。仍 29 个 MCP 工具、schema v3，无新表、迁移或写入路径。实现、验证与发布事实见 `docs/evidence/v0.61.0-release-verification.md`。

## 6.67 v0.63.0 叶子工作队列匹配集五态状态分面计数

`TaskTree.leaf_list` 的响应顶层新增始终返回的 `status_counts`，由同一只读快照计算。它固定包含 `open`、`in_progress`、`blocked`、`done`、`dropped` 五个非负整数键，以既有 `effective_status` 对全部匹配叶计数，零值键保留且顺序固定。计数在既有全部筛选按 AND 组合之后、排序切片与 `include_details` 投影决定返回条目之前，对完整匹配集累加；与 `total_matches` 同口径，五值之和等于 `total_matches`。因此 `limit`、页码、是否还有下一页、排序、分支范围与详情投影只决定返回条目而不改变同一匹配集的计数；状态、认领、可认领、无有效认领、标题、更新时间或归档条件变化时随匹配集重算。

该字段是匹配集分面，不是整棵树或子树的进度统计，不用于判断可认领资格，不触发认领有效性写入、续租、释放或状态重算。响应中原有 `leaves` 条目、顺序、`total_matches`、`limit`、`filters`、`sort`、页/归档元数据、`next_cursor` 与游标绑定保持；未新增请求参数、MCP 工具、表、迁移、事件或写入路径。CLI 默认人读在叶列表前增加固定五态顺序的 `Matched leaf status: open=…, in_progress=…, blocked=…, done=…, dropped=…` 行，JSON 与 MCP 原样透传对象；过滤后无匹配时仍显示五项零。仍为只读、29 个 MCP 工具、schema v3。实现、验证与发布事实见 `docs/evidence/v0.63.0-release-verification.md`。

## 6.66 v0.62.0 叶子工作队列当前可认领筛选

`TaskTree.leaf_list` 新增仅关键字参数 `claimable: bool = False`，由 `require_bool` 严格校验。MCP `leaf_list` 与 CLI `leaves --claimable` 共用同一读取路径；CLI 的 `store_true` 默认关闭。`claimable=true` 在既有叶子候选集上只保留未归档且当前 `effective_status` 为 `open` 的叶。有效状态与活动认领沿用读取快照的派生规则，因此过期、释放和重开后的 `open` 叶均可见，无需先执行写操作；`blocked`、`done`、`dropped`、`in_progress` 与归档叶（含归档继承）均不出现，即使 `include_archived=true`。`false` 或省略只是不启用，不要求 `open`。

此条件与 `unclaimed` 独立但可组合：`unclaimed` 只判断没有未过期且未释放的活动认领，仍可包含阻塞或终态叶；`claimable=true` 则同时要求未归档和当前 `open`。两者为 `true` 时按 AND 取交集。筛选不认领、不预占、不续租、不释放、不改写状态或租约；返回可认领不等于保证下一步认领成功。

响应 `filters.claimable` 始终为布尔值，CLI 仅在 `true` 时人读显示 `claimable=true`，JSON 与 MCP 透传。它与其他筛选按 AND 组合，并按既有顺序先过滤、再稳定排序、计数、分页与详情投影。规范化条件写入 `next_cursor` 上下文：省略与 `false` 等价，切换值、使用缺少该绑定的旧版游标会以 `INVALID_ARGUMENT`/`details.field=cursor` 拒绝，改 `limit` 仍可续页。仍 29 个 MCP 工具、schema v3，无新表、迁移、事件或写入路径；旧字段与只读性保持。实现、验证与发布事实见 `docs/evidence/v0.62.0-release-verification.md`。

## 6.68 叶子工作队列当前终态完成时间窗（v0.64.0）

`leaf_list`、CLI `leaves` 与 MCP `leaf_list` 的可选 `closed_since` / `closed_before` 在已有有效状态派生完成后继续复用该叶的派生 `closed_at`，不写回时间，也不从 `updated_at` 或历史 `leaf.finished` 猜当前完成。过滤先按同一只读快照判定当前叶状态及非空派生完成时间，再应用半开窗 `closed_since <= closed_at < closed_before`；任一侧省略不限制，相等为空，下界晚于上界为 `INVALID_ARGUMENT`（`details.field=closed_before`）。当前终态之外的叶、重开、升格、历史终态但无当前完成事件及旧库缺失完成记录的叶不命中；窗口不改变认领或租约状态。

服务在筛选、稳定排序和切页前共享严格的时间边界解析：非空值须为显式 UTC 偏移或 `Z` 的 ISO 8601，截断至毫秒后规范化为 UTC 毫秒并存储为 `Z` 时间。`filters.closed_since` / `filters.closed_before` 始终回显规范化值或 `null`，边界参与现有筛选 AND 与匹配集计数，并写入游标上下文；等价时刻/省略形式沿用，改边界须从头分页。`include_details` 仍只在当前页投影，不绑定游标；CLI 人读仅在设置了边界时显示对应规范化筛选，MCP 说明/输入 schema 与 CLI JSON 同源。未新增工具、SQL 表、迁移、事件、索引、写路径或整树汇总契约。

## 6.69 叶子工作队列最早完成优先排序（v0.65.0）

`TaskTree.leaf_list`、MCP `leaf_list` 与 CLI `leaves --sort` 的排序白名单在 `created`、`updated`、`updated_asc`、`title`、`closed` 后增加 `closed_asc`。服务沿用同一只读快照、当前有效状态和终态叶自身派生的 `closed_at`，不新增时间列、派生规则或写入。状态、认领、归档、可认领、无有效认领、分支、标题、更新时间窗与完成时间窗等全部筛选先按 AND 组合，再对匹配项排序，最后才计数与分页。

`closed_asc` 的稳定键将当前 `done`/`dropped` 且有 `closed_at` 的叶放在前面并按完成时间升序排列，其余叶置于尾组并保持创建顺序。同值项与尾组均保留原创建顺序，避免用名称排序或反转最近完成排序来冒充最早完成优先。它与 `closed` 共享同一当前完成时间来源，但不互为反序；`updated_at`、历史完成、租约或认领时间均不能替代派生完成时间。匹配集合、`total_matches`、`status_counts`、分页预算、`include_details` 的当前页投影和其他排序均不变。

响应始终回显 `sort=closed_asc`，CLI 仅非默认时人读显示 `Filters: sort=closed_asc`，JSON、MCP 与 CLI 共用该排序值。既有续页游标绑定完整排序及规范化筛选；同模式可改 `limit`，改排序或旧游标以 `INVALID_ARGUMENT`/`details.field=cursor` 拒绝。空、未知或错误类型值仍由领域与入口白名单严格拒绝。未新增 MCP 工具、SQL 表、迁移、事件、索引或写路径；仍为只读、29 个 MCP 工具、schema v3。实现、验证与发布事实见 `docs/evidence/v0.65.0-release-verification.md`。

## 6.70 叶子工作队列按当前有效认领租约到期上界筛选（v0.66.0）

`TaskTree.leaf_list`、MCP `leaf_list` 与 CLI `leaves --lease-expires-before` 在同一个只读快照中解析可选边界：先按与更新时间相同的规则验证 ISO 8601 显式偏移或 `Z`、截断到毫秒并规范化为 UTC。服务从该快照已有的当前有效认领判断取到期时间，仅对拥有有效认领且 `expires_at < boundary` 的叶保留匹配；这与只读 `unclaimed=true` 的当前有效租约口径一致：当前有效性沿用只读快照的当前时钟判断，不读取凭据、不另行调时、不写时钟或租约，也不重算派生状态。严格不等式表示恰在边界到期的认领不命中；已释放、已到期或从未认领的叶也不命中。

新条件与其他筛选按 AND 组合，在稳定排序、状态计数和分页切片之前生效，不改变排序定义、详情投影或任何写入。规范化后的边界属于续页游标上下文，等价偏移与省略/`null` 写法保持等价；改值或使用旧游标以 `INVALID_ARGUMENT`/`details.field=cursor` 拒绝。响应始终回显 `filters.lease_expires_before` 为规范化 UTC 毫秒字符串或 `null`，CLI 人读仅在设置时显示，JSON、MCP 与 CLI 同值。非法类型、时间或越界值由领域严格拒绝，MCP schema 与说明同步。没有新增工具、SQL 表、迁移、事件、索引或写入调用；仍为 29 个 MCP 工具、schema v3。实现、验证与发布事实见 `docs/evidence/v0.66.0-release-verification.md`。

## 6.80 v0.75.0 叶子队列最新创建优先排序

只读 `TaskTree.leaf_list`、CLI `leaves --sort` 与 MCP `leaf_list` 的 `sort` 新增 `created_desc`：先按既有条件 AND 筛选，再把匹配叶按其自身存储的 `created_at` 降序排列，最新创建的叶先；相等创建时间保持稳定创建正序而非反转并列，不按 `updated_at`、完成时间或子树活动代替。默认 `created` 仍按创建顺序从旧到新，其他排序、筛选、字段、匹配集计数、分页与投影不变。排序值绑定续页游标；它不改写任何时间、认领租约或写路径，仍只读、**29 个 MCP 工具**、schema v3，无新表、迁移、事件或写入。 领域复用 `leaf_list` 既有的过滤结果，在匹配集计数、分页和详情投影之前按节点存储的 `created_at` 倒序稳定排序。Python 稳定排序的 `reverse=True` 对相等键保持原创建顺序；它不是默认 `created` 的整体反转，也不读取更新时间、完成时间、认领或子树活动。游标继续绑定排序值及原有筛选；既有真实生命周期、MCP/stdio、投影与分页回归保持。验证与发布事实见 [v0.75.0 发布验证记录](evidence/v0.75.0-release-verification.md)。

## 6.79 v0.74.0 叶子队列创建时间半开窗筛选

只读 `TaskTree.leaf_list`、CLI `leaves` 与 MCP `leaf_list` 新增可选 `created_since` / `created_before`（CLI `--created-since` / `--created-before`），按叶节点存储的 `created_at` 以半开窗 `created_since <= created_at < created_before` 筛选；任一侧可省略，相等为空，下界晚于上界拒绝。边界须为带显式 UTC 偏移或 `Z` 的 ISO 8601 并截断至毫秒、规范化为 UTC，`filters` 回显 UTC 或 `null`，规范化边界绑定游标；与其他筛选为 AND，先筛选后计数分页，可与既有排序、投影组合。它不改写创建、更新或完成时间，不汇总父分支活动，也不读取或改变认领租约。仍只读、**29 个 MCP 工具**、schema v3，无新表、迁移、事件或写入。 领域、CLI 与 MCP 复用同一规范化边界和过滤顺序；创建时刻直接取叶子节点存储值，不依赖事件推算。半开边界、等值空窗、倒置拒绝、毫秒规范化、规范化边界游标绑定与逐表只读均有回归。验证见 [v0.74.0 发布验证记录](evidence/v0.74.0-release-verification.md)。

## 6.78 v0.73.1 CLI 祖先路径帮助文本与当前输出一致

只同步 `leaves --include-ancestor-path` 的帮助文案：启用时每个返回叶的终端 `path:` 行为从根主干到直接父分支的 UTF-8 JSON 字符串数组，需结构化消费时使用 `--json`；帮助采用纯 ASCII 措辞并由 argparse 按终端宽度自动换行。新增真实 CLI `--help` 回归锁定该说明，覆盖选项存在、按行展示、结构化数组与 `--json` 指引。运行时输出、领域、JSON、MCP、参数、筛选、排序、计数、分页、游标、只读边界与写入不变，仍 29 个工具、schema v3。验证见 [v0.73.1 发布验证记录](evidence/v0.73.1-release-verification.md)。

## 6.77 v0.73.0 CLI 祖先分支路径人读改为 JSON 字符串数组

v0.72 的 CLI 人读以字面 ` / ` 连接祖先标题，标题自身含该分隔串时不能仅凭人读判定层级。v0.73 只修改 `_print_leaves` 中启用 `include_ancestor_path` 的终端 `path:` 行：对同一快照投影中的分支标题列表使用标准 `json.dumps(..., ensure_ascii=False)`，输出例如 `path: ["root", "Top / 顶层"]`。每个标题是独立 JSON 字符串，标准 JSON 转义引号、反斜杠和控制字符，非 ASCII 保留原文；结构化 `--json` 与 MCP 的 `ancestor_path`、领域数组顺序和标题原文不变。该行仍位于 `branch:` 后、`created:` 前，默认关闭投影时无 `path:` 行。

这是终端展示契约的有意变化，不新增参数、工具或字段，不改变筛选、排序、计数、分页预算、游标、归档、认领或任何写入。旧的 ` / ` 人读拼接不再保证层级边界；机器消费者应优先用 `--json`，或读取 `path: ` 前缀后的 JSON 字符串数组，而不是按斜杠分割。回归将祖先标题设为含 ` / `、双引号和反斜杠，并按行解码终端输出核对有序标题数组；同一用例继续覆盖既有 JSON、MCP（由其他回归）、分页切换与只读断言。实现与实测见[v0.73.0 发布验证记录](evidence/v0.73.0-release-verification.md)。

## 6.76 v0.72.0 叶子工作队列当前页投影祖先分支路径

`TaskTree.leaf_list`、MCP `leaf_list` 与 CLI `leaves --include-ancestor-path` 新增默认 `false` 的可选布尔值 `include_ancestor_path`，领域入口严格校验布尔类型。启用后仅对筛选、排序、计数及分页确定的当前页叶项加入 `ancestor_path`，每项为从根主干到直接父分支的有序 `{"id", "title"}` 数组：从该叶 `parent_id` 沿同次只读快照的 `parent_id` 上溯后反转，不含叶自身，分支标题取快照当前值、保留原文。它不内联 `brief`、完成标准、文档、认领或凭据；默认响应不含该键，显式 `false` 与省略等价。它与 `include_details` 独立，可并用。

这是返回投影，不是筛选或游标选项；不加载文档、不改变任何筛选、排序、状态计数、分页预算、归档可见性或写路径。同一查询可用原游标切换该开关续页，投影只覆盖当前页。CLI 人读仅在启用时在 `branch:` 后、`created:` 前为每个叶项打印 `  path: 根主干 / … / 直接父分支`，JSON/MCP 透传；顶层筛选回执不增加此布尔值。仍只读、29 个 MCP 工具、schema v3，无新表、迁移、事件或写入。默认与投影响应均来自真实公开读取路径，分支当前标题；本版没有改名或历史标题快照的新增验证。实现与验证见[v0.72.0 发布验证记录](evidence/v0.72.0-release-verification.md)。

## 6.75 v0.71.0 叶子工作队列返回存储创建时间

`TaskTree.leaf_list`、MCP `leaf_list` 与 CLI `leaves` 的叶条目新增 `created_at`，直接投影同一读取快照中 `nodes.created_at` 的存储 UTC 毫秒 `Z` 文本，默认和 `include_details` 均返回。它是叶节点创建时间，与可变的 `updated_at` 及由当前终态最新 `leaf.finished` 事件派生的 `closed_at` 独立；编辑、认领、续租、完成、阻塞、重开等公开路径不改写该值。

新增字段不引入筛选或排序，不改变其他字段、`total_matches`、五键 `status_counts`、分页预算、详情投影或游标。CLI 在每个返回叶的 `branch:` 后增加 `created:` 人读行，JSON/MCP 保留原值；仍只读、29 个工具、schema v3，无新表、迁移、事件或写入。测试与分发边界见[v0.71.0 发布验证记录](evidence/v0.71.0-release-verification.md)。

## 6.74 v0.70.0 按直接父分支当前标题连续片段筛选叶子

`TaskTree.leaf_list`、MCP `leaf_list` 与 CLI `leaves --parent-title-contains` 的新参数在服务层复用严格标题片段校验 `_require_title_filter`（严格字符串、去首尾空白、非空、单行、至多 500 字符），并复用 `_fold_title_filter` 的 NFKC→casefold→NFKC 规范化。过滤只查看同一读取快照中每条叶的直接父分支标题，命中条件为折叠片段属于折叠父标题；它与叶自身标题的 `title_contains` 独立，也不遍历祖先链，故不按祖父或其他高层标题匹配。省略或 `null` 不产生条件。

条件加入既有的统一 AND 判定后才进入原排序与分页路径，因此总数和五键 `status_counts` 始终描述同一匹配集，分页预算、`include_archived` 与 `include_details` 当前页投影不改。响应 `filters.parent_title_contains` 回显 trim 后原输入（默认 `null`）；`leaf_list` 内的 `cursor_context` 将该规范化折叠值与其它筛选、规范排序和归档范围一并绑定，可防止等价空白/规范化写法误接旧页。`branch_id` 的子树范围保持原义；仅读当前标题与叶行，无写 SQL、租约操作、时钟修改、表或事件变化。CLI 人读在有条件时展示 `parent_title_contains`，JSON/MCP 透传；工具数仍 29、schema v3。测试与分发边界见 [v0.70.0 发布验证记录](evidence/v0.70.0-release-verification.md)。

## 6.73 叶子工作队列按直接父分支当前标题分组排序（v0.69.0）

`TaskTree.leaf_list`、MCP `leaf_list` 与 CLI `leaves --sort` 的排序白名单增加 `parent_title`。服务在同一次只读快照中先应用全部既有筛选，再以每个匹配叶的直接父分支当前标题调用叶标题筛选/排序共用的 `_fold_title_filter`（NFKC→casefold→NFKC），按折叠字符串的 Python Unicode 码点升序进行稳定排序；不按叶自身标题排序，不使用祖父或更高祖先标题、`brief` 或子树活动，不裁剪或改写原值，不用 locale、拼音或数字自然排序。`by_id[item["parent_id"]]["title"]` 仅取直接父分支，因此嵌套分支不会以祖父标题代替。Python 稳定排序保留进入该步时已有 `created` 顺序：同一父分支折叠值的叶同组保序；不同直接父分支的折叠值并列也共享同一键并保留相互创建顺序；没有单独的尾组，也不反转。`parent_title` 仍由既有读取投影按原值返回，不写回或重命名父分支。

排序在过滤后、状态计数与分页切片前完成，不改变其他排序、筛选集合、字段、总数、分页预算、`include_details` 当前页投影或写入。响应回显 `sort=parent_title`，游标继续绑定排序；同一排序可改 `limit` 或 `include_details`，改排序、过滤范围或使用不匹配的旧游标返回 `INVALID_ARGUMENT` 且 `details.field=cursor`。未知值或错误类型由领域白名单、CLI choices 与 MCP schema 拒绝。无新工具、表、迁移、事件、字段或写入口，仍 29 个 MCP 工具、schema v3。实现、验证与发布事实见 `docs/evidence/v0.69.0-release-verification.md`。

## 6.72 叶子工作队列当前有效认领筛选（v0.68.0）

`TaskTree.leaf_list`、MCP `leaf_list` 与 CLI `leaves --claimed` 增加默认 `false` 的可选布尔筛选 `claimed`。领域先严格校验布尔值；`claimed=true` 与 `unclaimed=true` 同时出现时以 `INVALID_ARGUMENT`、`details={"field":"claimed"}` 拒绝。`claimed=false` 与省略等价，只关闭该筛选；其他非布尔类型由领域层拒绝。`claimed=true` 在既有的当前有效认领判定之后、稳定排序和状态计数之前保留拥有当前有效认领的叶；当前有效指同一只读快照中未释放且 `expires_at` 晚于快照当前时刻。`leaf_claim` 建立认领，`leaf_release` 与 `leaf_finish(done/dropped)` 释放认领，因此已释放、已到期、从未认领和已完成或丢弃的叶不命中。它不改写任何租约、节点或事件，也不返回 `claim_id`、fence 等凭据，时钟仍沿用快照，不另调时、不刷新、不写回。

`filters.claimed` 始终是布尔值，与 `claimed_by`、`status`/`statuses`、`unclaimed`、`claimable`、`status_counts`、排序、`limit`、`include_details` 等共同工作；筛选只改变匹配集及匹配集上的计数和分页，其余返回字段与写入语义不变。续页游标绑定 `claimed` 的布尔值，改值、遗漏已绑定值或使用旧游标返回 `INVALID_ARGUMENT`、`details.field=cursor`；同一视图仍可调整 `limit` 和 `include_details`。CLI `--claimed` 默认关闭，JSON 始终回显 `filters.claimed`，人读仅在启用时显示 `claimed=true`。MCP schema 与说明声明该可选布尔参数。无新表、迁移、事件、索引、工具或写入口，仍共 29 个 MCP 工具、schema v3。实现、本地验证与发布事实见 `docs/evidence/v0.68.0-release-verification.md`。

## 6.71 叶子工作队列按当前有效认领最早到期优先排序（v0.67.0）

`TaskTree.leaf_list`、MCP `leaf_list` 与 CLI `leaves --sort` 的排序白名单增加 `lease_expires_asc`。服务沿用同一只读快照、既有全部 AND 筛选、当前有效状态与当前认领判定：每个匹配叶已经携带本次快照的公开 `active_claim` 摘要（仅 `actor` 与 `expires_at`，不含 `claim_id`/fence）。新排序使用一个稳定键：有当前有效认领的叶在前并按该认领的 `expires_at` 升序，因此最早到期的先出现；无有效认领的叶——从未认领、活动凭证已释放或租约已到期——作为统一尾组留在后面。Python 稳定排序使到期相同的叶与尾组都保留进入排序前的创建顺序；尾组不反转，也不把认领人的其他叶、父分支标题或子树活动作为次级排序。

当前有效性沿用只读快照的当前时钟判断，排序不读取凭据、不另行调时、不续租、不延长或释放认领、不修改租约或事件、不写回时钟，也不保证其他会话会在到期前完成。它不重算或写入任何存储列；对同一快照的读取不因排序而改变状态，跨请求时租约可能自然到期或续租，由各次请求自己的快照决定。排序在全部筛选之后、`status_counts` 计数与分页切片之前执行，不改变匹配集、`total_matches`、五态计数、分页预算、`include_details` 的当前页投影或任何其他排序；旧排序与默认 `created` 保持原义。

响应始终回显 `sort=lease_expires_asc`，CLI 仅非默认时人读显示 `Filters: sort=lease_expires_asc`，JSON、MCP 与 CLI 共用该值。既有续页游标绑定完整排序及规范化筛选；同一排序可改 `limit`，改排序或使用不匹配旧游标返回 `INVALID_ARGUMENT`/`details.field=cursor`。空、未知或错误类型的排序仍由领域与入口白名单严格拒绝。没有新增工具、SQL 表、迁移、事件、索引或写入调用；仍为 29 个 MCP 工具、schema v3。实现、验证与发布事实见 `docs/evidence/v0.67.0-release-verification.md`。
