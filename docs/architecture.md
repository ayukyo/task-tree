# task-tree 架构设计草案

| 项目 | 内容 |
| --- | --- |
| 文档状态 | 草案 v0.1；M1 数据模型、事件与错误码、M2 的 17 个 MCP 工具与 SKILL 文件已同步实装并随 `0.1.0` 发布 |
| 更新日期 | 2026-12-17 |
| 适用范围 | v0.x 的组件边界、数据模型、并发协议、接口与分发方案 |
| 相关文档 | [需求文档](requirements.md) · [开发计划](development-plan.md) |

本文档描述系统的目标架构与已落地的实现边界。M1 的表结构、触发器、事件类型与错误码已按第 5、6 节实装；MCP 工具面（第 7 节）与 SKILL 文件（第 8 节）已按当前版本落地，精确参数 schema 以运行中的 `tools/list` 与 [SKILL 工具参考](../skills/task-tree/references/tools.md) 为准。`v0.1.0` 的真实宿主验收状态、已验证边界与未验证项见[兼容性记录](compat.md)。当前可运行的安装、测试与 Python 用法见[开发与测试说明](development.md)。

## 1. 设计原则

1. **一个内核，两种接口，多家宿主。** 领域规则只实现一次；MCP 暴露可执行能力，SKILL 教 Agent 何时以及按什么顺序使用这些能力。
2. **内核强制，SKILL 引导。** 独占认领、fencing、修订冲突、不可变历史必须由内核与存储保证；SKILL 不承担安全职责，只负责行为流程。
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
| 打包与分发 | `pyproject.toml` + `uv`/`uvx`；PyPI 发布放 M4 | 发布后可用 `uvx --from task-tree task-tree mcp` 启动。 |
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

id 统一为不透明 UUID 字符串；时间统一为 UTC ISO-8601（毫秒精度，字典序可比较），由注入的 `Clock` 产生（测试用假时钟）。M1 已按以下表名与字段实装（`schema_version=2`）；后续字段变更通过新迁移完成，不改写既有迁移。

### 5.2 表设计与完整性约束（schema v2）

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
| `archived_at` | 仅分支使用；归档不改变子树数据。 |
| `promoted_at` | 叶子升格为分支的时间，保留历史。 |
| `created_by`, `created_at`, `updated_at` | 归属与时间。 |

约束与说明：

- 子节点父级必须是 `branch`；叶子的 `status`、`done_criteria`、`origin` 等字段仅按叶子语义校验。`parent_id` 不能指向自身；跨行约束（父节点存在、未归档且为分支）在事务中校验。
- 主干是 `kind='branch'` 且 `parent_id IS NULL` 的特殊节点，不可归档、不可删除。
- 升格在同一事务中完成：清理过期未关闭的 claim、确认无未过期认领，`kind: leaf → branch`，叶子专用字段清空，`promoted_at` 记录，ID、文档、产出、沉淀与外键不变；旧任务状态留在事件历史中。
- 归档分支时写入 `archived_at`；节点是否“已归档”看自身或任意祖先是否归档。归档与恢复为 P1。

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

**`events`**

`seq`（自增主键）、`project_id`、`type`、`actor`、`entity_type`、`entity_id`、`payload_json`、`created_at`。M1 事件类型为：`project.initialized`、`branch.created`、`leaf.created`、`leaf.edited`、`leaf.blocked`、`leaf.reopened`、`leaf.promoted`、`document.created`、`document.revised`、`leaf.claimed`、`leaf.renewed`、`leaf.released`、`leaf.finished`、`output.created`、`sediment.created`。只追加；`payload_json` 保存变更要点与前后状态，不重复保存整篇文档正文。用于审计、历史展示与后续排障，不要求仅靠事件重建整个数据库（修订表本身已保存全部历史正文）。

**完整性守卫**：迁移 1 建立基表、外键、部分唯一索引与 CHECK；迁移 2 增加 SQLite 触发器作为内核校验之外的第二道防线。项目不可改删、节点不可物理删除且身份列（`id`/`project_id`/`parent_id`/创建信息）不可变、分支不可降级为叶子、`documents`/`document_revisions`/`outputs`/`sediments`/`events` 不可更新或删除、认领历史不可删除且关闭后不可重开。触发器还校验新建子节点的父级必须是同项目未归档分支、`summary` 文档只能挂在分支、修订号连续递增、新叶子从 `fence_seq=0` 开始、认领的叶子与 fence 匹配、升格时叶子专用字段已清空，以及产出/沉淀的来源确实属于声明节点。内核同时执行面向调用方的业务校验并返回稳定错误码；触发器错误只作为存储层兜底。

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
- **`output_add`**：校验凭证；插入产出与事件。凭证无效时不写入任何数据。
- **`leaf_block` / `leaf_reopen`**：`leaf_block` 仅允许作用于基态为 `open` 且无未过期有效认领的叶子，写入 `blocked` 与必填原因；存在有效认领时返回 `HAS_ACTIVE_CLAIM`。`leaf_reopen` 把阻塞叶子解除为 `open`，或把 `done`/`dropped` 叶子显式重新打开为 `open`；回到 `open` 时清空 `blocked_reason`，但不改写历史，也不重置 `fence_seq`，后续执行仍需重新 `leaf_claim`。两类操作不需要现有认领凭证，但都记录 actor 与事件。
- **`sediment_add`**：不要求有效认领（历史成果在认领结束后仍可沉淀）；校验来源属于指定叶子、目标为未归档的分支/主干，写沉淀与事件。归属记录为当前 actor，不修改目标节点正文。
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
- **归档**（P1）：仅分支且非主干；查询该分支子树内是否存在未过期的有效认领，有则 `HAS_ACTIVE_CLAIM`；否则写入 `archived_at` 并写事件。默认读取隐藏已归档子树；恢复只清除该分支自身 `archived_at`，后代的归档状态各自保留。

### 6.6 稳定错误码（M1 已实装）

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
| `HAS_ACTIVE_CLAIM` | 升格或归档时仍有有效认领。 | 先完成或释放相关认领。 |
| `ARCHIVED` | 目标节点或祖先已归档。 | 恢复分支后再操作。 |
| `CYCLE_DETECTED` | 依赖关系成环（P1 预留，M1 尚未提供依赖功能）。 | 调整依赖。 |
| `SCHEMA_TOO_NEW` | 数据库结构版本高于当前服务端支持版本。 | 升级 task-tree；不要用旧版本写入或尝试降级数据库。 |
| `STORE_BUSY` | 数据库写锁等待超时。 | 短暂退避后重试同一操作；交付写入仍需重新校验凭证。 |
| `STORAGE_ERROR` | 未预期的本地存储/SQLite 故障。 | 保留现场并查看服务端日志；不要假定操作成功，先重新读取再决定。 |

MCP 层把领域错误映射为工具调用的结构化错误结果（如 `isError: true` 的 JSON 内容），不通过解析人类可读文案判断错误类型；未知内部错误返回通用错误并记录日志，不泄露文件路径或堆栈给模型。

## 7. MCP 工具面（已实装）

入口为 `task-tree mcp`（`task_tree.mcp_server`），通过 stdio 启动；工具定义由 `TaskTreeMCPServer._register_tools()` 注册，共 17 个。原则是“一个工具对应一个清楚的领域动作”，不把数据库表直接暴露为增删改查。

| 类别 | 工具 | 已实装作用与要点 |
| --- | --- | --- |
| 读取 | `tree_overview` | 项目身份、schema 版本、骨架与叶子状态计数；`max_depth` 1–10（默认 2）、`limit` 1–500（默认 100）、`cursor`。 |
| 读取 | `node_get` | 节点元数据、有效状态、认领摘要（仅 actor/expires_at）与子节点/文档/产出/沉淀分页列表；不含文档正文。 |
| 读取 | `doc_get` | 读取最新或指定修订的标题、正文、哈希与元数据；归档节点文档默认拒绝，可显式 `include_archived`。 |
| 结构 | `branch_add` | 在主干或分支下添加子分支。 |
| 结构 | `leaf_add` | 在分支下添加叶子（内核也接受主干，优先分支）；默认 `origin="adhoc"`，或 `origin="document"` 并固定文档/修订与可选锚点。 |
| 结构 | `leaf_edit` | 以 `revision` 对 `open` 叶子做标题/说明/完成标准 CAS 编辑；字段省略不变，`done_criteria` 用空字符串清除。 |
| 结构 | `leaf_promote` | 把终止态叶子原地升格为分支；保留历史与文档/产出/沉淀来源。 |
| 状态 | `leaf_block` | 未认领的 `open` 叶子标记阻塞并填写原因。 |
| 状态 | `leaf_reopen` | 无活动认领的 `blocked`/`done`/`dropped` 叶子恢复为 `open`；不改变 `promoted`。 |
| 文档 | `doc_create` | 在未归档主干/分支/节点上建修订 1：主干/分支可建多篇 `material` 或唯一 `summary`，叶子只能建 `material`。 |
| 文档 | `doc_revise` | 以 `base_revision` 做 CAS，提交完整新标题与正文；旧修订不可变，未变更内容拒绝。 |
| 认领 | `leaf_claim` | 原子认领 `open` 叶子（默认租期 1800 秒，范围 60–86400），返回 `claim_id`、`fence`、`expires_at`。 |
| 认领 | `leaf_renew` | 仅当前有效持有者续租；不会自动续租。 |
| 认领 | `leaf_release` | 有效持有者主动释放，叶子回到 `open`，不视为完成。 |
| 认领 | `leaf_finish` | 有效持有者以 `done` 或 `dropped` 结束认领，并写可选结论文本。 |
| 知识 | `output_add` | 有效持有者为叶子追加产出（`kind`、标题、可选摘要与引用）；不改变叶子状态。 |
| 知识 | `sediment_add` | 把来源叶子/已升格分支的产出或文档修订的结论沉淀到主干或分支，必填摘要且来源二选一；不自动改文档。 |

后续 P1 能力（搜索、归档/恢复、导出）不在本版本工具面内。

工具返回与错误约定（已实装）：

- 成功结果同时写入 MCP `structuredContent` 与 JSON 文本内容：`{"ok": true, "data": <领域返回>, "meta": {"server": "task-tree", "version": "<包版本>", "actor": "<实际 actor>", "temporary_actor": <bool>, "schema_version": <int|null>}}`，`isError` 为假。失败同样是 JSON：`{"ok": false, "error": {"code", "message", "hint"?, "details"?}, "meta": ...}`，`isError` 为真；调用方按 `error.code` 分支。
- 领域 `TaskTreeError` 保留稳定 `code` 与受控 `message/hint/details`；schema 校验失败、未知工具、多余的工具参数统一映射为 `INVALID_ARGUMENT`（未知工具为 `NOT_FOUND`），多余 actor/workspace 等参数会被拒绝并提示身份由服务端配置。未初始化的工作区返回 `NOT_FOUND` 并提示运行 `task-tree init`。未预期异常记录在服务端日志，只向模型返回通用 `INTERNAL_ERROR`，不泄露堆栈、绝对路径或凭证。
- 有界读取：`tree_overview` 按深度与节点数裁剪；`node_get` 的 `children/docs/outputs/sediments` 分别是 `{items, truncated, next_cursor}`；归档文档/节点默认隐藏。调用方须根据 `truncated`/`next_cursor` 决定继续读取，不能把截断页当全量。
- 服务端启动配置：`--workspace PATH`（其次 `TASK_TREE_WORKSPACE`，最后当前目录），`--actor LABEL`（其次 `TASK_TREE_ACTOR`）。未配置 actor 时生成该进程内稳定的临时标签 `agent-<6 位十六进制>`，在初始化说明、服务端日志与每次结果 `meta` 中标注 `temporary_actor: true`。工具 schema 不接受 actor/workspace 覆盖。
- MCP `initialize` 报告服务名 `task-tree` 与包版本；`meta.schema_version` 在数据库打开成功后报告当前 schema 版本（v2），未打开时为 `null`。工具注解：读取工具 `readOnlyHint=true`、`idempotentHint=true`；写入工具 `readOnlyHint=false`、`destructiveHint=false`、`idempotentHint=false`、`openWorldHint=false`。
- 传输与 SDK 版本：官方 Python MCP SDK `mcp 2.3.0`、pydantic `2.14.4`；协议握手由 SDK 处理，自动化测试用官方客户端进行真实 stdio 子进程握手与调用。兼容性实测见 [兼容性记录](compat.md)。

## 8. SKILL 使用协议（已落地）

SKILL 是独立发布的指令包，核心文件为 [`skills/task-tree/SKILL.md`](../skills/task-tree/SKILL.md)，附带 [`references/tools.md`](../skills/task-tree/references/tools.md)（17 工具参数与信封速查）与 [`references/recovery.md`](../skills/task-tree/references/recovery.md)（按错误码的恢复流程）。它**不实现业务逻辑**，只规定 Agent 的工作方式：

1. **判断是否适用**：用户提到任务树；工作区已有 `.task-tree/`；需要把长期项目拆成可协作任务与可沉淀知识时使用。普通一次性问答不强行使用。未初始化时先询问/引导用户运行 `task-tree init`，不擅自创建。
2. **先读树，再行动**：调用 `tree_overview`，阅读主干共性资料、目标分支摘要与相关文档；节点详情按需 `node_get`/`doc_get`。只读自己需要的部分，避免把整棵树灌入上下文。
3. **选择或创建叶子**：优先认领已有叶子；用户临时给出的任务若树中没有，按最小必填创建叶子（标题必需，说明与完成标准尽量补全但不阻塞）；来源若来自文档，固定文档修订与章节。任务明显是长期主题时创建分支，或把持续生长的叶子 `leaf_promote`。
4. **认领并记录凭证**：`leaf_claim` 获取 `claim_id`/`fence`；认领冲突时不要反复抢，改做其他叶子或向用户报告。认领后重新确认叶子状态与相关背景（可能刚被他人更新）。
5. **执行任务**：实际工作在宿主提供的工具中完成；遵守宿主权限、仓库规范与用户约束。任务树不替 Agent 修改代码，也不授权其访问外部系统。
6. **长任务续租**：在租期到期前 `leaf_renew`；不要假设服务端会自动续租。收到 `CLAIM_EXPIRED`/`FENCE_STALE` 时立即停止交付性写入，重新读取叶子；不要用旧凭证重试或覆盖他人工作。
7. **记录产出**：把关键结论、文件位置、提交/PR 链接、测试证据用 `output_add` 记录到当前叶子；链接与摘要不足以替代在宿主中真正完成工作。
8. **沉淀**：识别可复用结论，向所属主干或分支追加沉淀（`sediment_add`，写清摘要与来源）；主干摘要文档由维护者授权后用 `doc_create(role="summary")` 首次创建、之后用 `doc_revise` 更新；普通分支摘要同理。完成叶子不等于自动修改分支或主干知识，沉淀本身不修改任何文档。
9. **完成或释放**：成果记录并沉淀后，`leaf_finish(done)`；不再继续时 `leaf_finish(dropped)` 或 `leaf_release`。不得用完成状态掩盖未做的任务，也不得把分支标记为完成。
10. **报告**：向用户简洁汇报叶子 ID、状态、产出、沉淀与任何未决阻塞；把树当作项目共享现实，而不是隐藏的内部推理草稿。

SKILL 的规则与内核强制点要区分：例如“先读主干”是行为规范，内核无法也不应强制；独占认领与令牌校验由内核强制，SKILL 不能宣称仅凭提示词即可防并发冲突。自动化持续验证 SKILL 文件契约（frontmatter、体量、链接、17 工具与错误码覆盖）。`v0.1.0` 的 M2 验收已在 Cursor CLI 与 Codex CLI 上记录真实多会话行为；覆盖范围与 Cursor 上受配额限制而未验证的原会话恢复子场景以[兼容性记录](compat.md)为准，不外推到其它宿主。

## 9. 仓库结构与模块边界

`src/task_tree/`（`__init__.py`、`cli.py`、`mcp_server.py`、`errors.py`、`limits.py`、`store.py`、`core/`）、`tests/` 与 `skills/task-tree/` 已实装；`examples/` 与宿主插件/一键分发属于后续工作：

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
│       ├── mcp_server.py         # 薄 MCP 适配（已实装，17 工具）
│       └── cli.py                # task-tree init / mcp / version
├── tests/                        # 单元、并发、迁移、协议测试
├── pyproject.toml / uv.lock
└── CHANGELOG.md
```

依赖方向：`cli`/`mcp_server` → `core` → `store`（通过接口或参数注入），禁止反向依赖；`core` 不认识 MCP 类型或宿主名称。`.task-tree/` 是运行时数据，不属于发布包。

## 10. 存储、集成与分发

### 10.1 工作区与数据库

- `task-tree init [path]` 在目标工作区创建 `.task-tree/tree.db`（及必要的目录），写入迁移、项目与主干；不对已有 Git 仓库做任何修改，只提供忽略 `.task-tree/` 的规则。重复初始化已存在项目应安全失败或幂等返回，不覆盖数据。
- MCP Server 通过启动参数或环境变量确定工作区与 actor；多个 Host 配置指向同一工作区路径即可共享同一棵树。跨机共享不在 v0.1 范围。
- 备份：v0.1 依赖 SQLite 文件与 WAL 的正确关闭/快照（实现提供可靠备份方式或在文档中说明停止写入后复制）；P1 的 `export_tree` 面向可读分享，不宣传为实时热备份方案。

### 10.2 宿主接入形态

| 宿主类别 | MCP 接入方式（通用） | SKILL 接入方式（通用） | 当前验证状态 |
| --- | --- | --- | --- |
| Cursor CLI `2026.11.22-e9042b2` | Windows 上由 `wsl.exe` 启动 WSL2 中的 `task_tree mcp`；项目 `.cursor/mcp.json`。 | 工作区 `.cursor/skills/task-tree/` 放完整目录。 | **已验证（有边界）**：独立交付、跨宿主并发、短租约到期被接手与旧凭证拒绝；原会话恢复尝试受周配额限制未完成。见 [compat.md](compat.md)。 |
| Codex CLI `0.167.0-alpha.3.2` | Windows 上通过 `-c mcp_servers.task-tree.*` 启动 `wsl.exe` + WSL2 `task_tree mcp`。 | 工作区 `.agents/skills/task-tree/` 放完整目录。 | **已验证**：独立交付、跨宿主并发、接手过期租约、旧凭证拒绝，以及恢复原会话后停止盲写。见 [compat.md](compat.md)。 |
| Claude Code | 将其配置为启动 `task-tree mcp` 的 stdio server。 | 放入其技能/项目指令发现位置，或让 Agent 直接读取 SKILL。 | 未验证；见 [compat.md](compat.md)。 |
| DSH | 通过配置式插件/bundle 接入 MCP stdio。 | 按 DSH 技能机制提供 SKILL。 | 未验证。 |
| 其他宿主 | 只要支持 MCP stdio 即可接入；协议层已用官方客户端自动验证。 | 能读取 SKILL 指令文件，或由用户手动按流程操作。 | 未验证。 |

已验证的配置结构与证据位置见[兼容性记录](compat.md)与[验收证据](evidence/v0.1.0-host-acceptance.md)。其它宿主或平台的具体配置片段、目录位置与是否需要重启等细节，必须由对应版本实测后写入指南；当前文档不虚构已验证结论。MCP 与 SKILL 是两个独立发布物，宿主可只用其一，但完整体验需要两者。

### 10.3 分发路线

- **v0.1**：源码/本地安装运行，README 给出通用 stdio 配置与 SKILL 目录。尚未发布到 PyPI；`uvx --from task-tree task-tree mcp` 是发布后的目标启动方式，当前不可用。
- **M4**：PyPI 可信发布、版本标签与变更日志；评估 MCP Registry（发布 `server.json` 元数据，实际运行仍由宿主拉取包）、MCPB 单文件打包（含 Node 启动器）以及 pip/npm 替代分发。注册表命名空间、验证方式与包大小在动手前再核实，避免提前承诺。
- **Skills 分发**：`skills/task-tree/` 可作为独立目录/压缩包/插件资源分发；不依赖特定宿主的私有格式作为真源。

## 11. 安全、隐私与信任边界

- **本地协作信任**：v0 假设使用同一工作区数据库的人与 Agent 相互信任。actor 只是归属标签，claim_id/fence 是并发协调凭证，**都不是强身份认证**；能访问数据库文件的人可以绕过 MCP 直接修改它。
- **数据位置**：文档与元数据保存在本地工作区；服务无遥测、默认无外连。工具输出会进入宿主模型上下文，用户不应把密钥等敏感信息写进树；未来若加导出/远程传输必须重新评估脱敏与权限。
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
5. **跨平台与打包**：Windows/Linux CI；发布后在干净环境用 `uvx` 启动，核对 README 命令确实是可运行命令。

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

未决问题与暂定项见 [需求文档第 8 节](requirements.md#8-开放问题与暂定决议)。
