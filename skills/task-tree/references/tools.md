# task-tree 工具速查

当前共 28 个工具：v0.1 的 17 个 P0 工具，加上 v0.2 的 `search`、`branch_archive`、`branch_restore`，v0.5 的只读工作队列 `leaf_list`，v0.27 的只读修订目录 `doc_revisions`，v0.28 的只读脱敏审计时间线 `event_list`，v0.35 的只读修订差异 `doc_diff`，v0.36 的完整记录读取 `output_get`、`sediment_get`，v0.37 的有界正文窗口 `doc_excerpt`，v0.38 的修订有界行定位 `doc_find`，以及 v0.39 为 `doc_find` 增加的邻接上下文预览（工具数不变）。MCP 宿主可能给工具名加前缀（如 `mcp__task-tree__leaf_claim`）；按末尾的任务树工具名识别即可。`actor` 与 `workspace` 由 MCP Server 启动配置决定，**不是工具参数**；`event_actor`/`event_actors` 只筛选历史记录中的标签。

## 返回约定

成功：

```json
{"ok": true, "data": {}, "meta": {"server": "task-tree", "version": "0.39.0", "actor": "alice", "temporary_actor": false, "schema_version": 3}}
```

失败（MCP 结果为 `isError: true`，仍带同样的 JSON 结构）：

```json
{"ok": false, "error": {"code": "CLAIM_HELD", "message": "...", "hint": "...", "details": {}}, "meta": {"schema_version": 3}}
```

- 先看 `error.code`，再看 `hint`/`details` 决定下一步；不要匹配英文报错句子。
- `meta.actor` 是服务端实际写入的归属标签；`meta.temporary_actor=true` 表示本次进程没有持久身份。
- `meta.schema_version` 在尚未成功打开数据库时可能为 `null`；能打开数据库后的领域错误会带真实版本。
- `tree_overview` 的 `data` 顶层含 `project`、`schema_version`、`branch_id`、`nodes`、`leaf_status_counts`、`total_visible_nodes`、`truncated`、`truncated_reasons`、`next_cursor`、`limit`、`max_depth`、`include_archived`、`dormant_after_days`。`branch_id` 回显分支焦点，项目根总览为 `null`。焦点模式下相对深度、计数与分页仅覆盖该分支子树，活动认领仍向焦点传播；根节点缩进为零。`truncated_reasons` 可能含 `max_depth` 或 `max_nodes`。每个节点条目另有 `archived`、`dormant`、`last_activity_at`、`active_claim`；`active_claim` 只显示 `actor` 与 `expires_at`，没有有效认领时为 `null`。`dormant` 只根据所选子树的活动判断，是展示提示，不是状态，也不会阻止认领。概览游标绑定规范化分支焦点或全项目模式，以及 `max_depth`、`include_archived`、`dormant_after_days` 的完整渲染上下文；在同一上下文可调整 `limit`，等价分支 UUID 拼写不改变范围。改变焦点、深度、归档或休眠选项，主干/焦点互换，或使用旧版游标返回 `INVALID_ARGUMENT`、`details.field=cursor`，须从头分页。
- `leaf_list` 的 `data` 顶层含 `project`、`schema_version`、`leaves`、`total_matches`、`limit`、`filters`、`truncated`、`next_cursor`。每项含 `id`、`parent_id`、`title`、`effective_status`、`blocked_reason`、`revision`、`archived`、`active_claim`、`updated_at`。`total_matches` 是过滤后的总数（分页前），不是全树叶子总数；`active_claim` 只显示 `actor` 与 `expires_at`，不返回 `claim_id`、fence 或释放时间。 `filters.statuses` 始终是去重并规范化的状态数组；旧单 `status` 请求映射为其单项数组，筛选 `statuses` 与 `claimed_by`/`branch_id` 为 AND。它不带完成标准与休眠提示，也不替代 `node_get`。`next_cursor` 绑定规范化后的状态、认领人、分支范围与归档选项；可调整 `limit`，等价的状态单值/多值写法属于同一范围；改变范围或复用旧游标返回 `INVALID_ARGUMENT`，`details.field=cursor`，须从头分页。
- `node_get` 顶层 `ancestors` 是从根到直接父节点的有序数组，每项有 `id`、`kind`、`title`、`archived_at` 与 `summary_document`；根节点返回 `[]`，节点自身不在其中，也不展开祖先的关联记录。`summary_document` 是该祖先当前 `role="summary"` 文档最新修订的元数据（与节点 `documents.items` 同形：id、node_id、role、title、current_revision、content_sha256、创建者与时间），没有摘要时为 `null`；只选摘要、不因 `material` 文档改变，不包含正文，可将 `id` 传给 `doc_get`。`archived_at` 是该祖先自身的归档标记，不等于继承可见性；归档祖先仍可报告摘要元数据，但正文仍受所属分支归档门禁保护。`children`、`documents`、`outputs`、`sediments` 各自是 `{items, truncated, next_cursor}`。`node.documents` 仅有元数据，读正文必须用 `doc_get`。`active_claim` 只显示 `actor` 与 `expires_at`，不会向其他会话泄露 `claim_id`。对从托管文档创建的叶子，`source_update` 给出原文档已锚定版本与最新版本；`stale=true` 表示来源有更新，需重新阅读后判断是否调整任务。各分节 `next_cursor` 绑定节点、分节与归档选项；换节点、跨分节或使用旧版游标返回 `INVALID_ARGUMENT`、`details.field` 为对应 `*_cursor`，须从头分页。同一节点的各节可分别调整 `limit`。
- `doc_diff` 返回 `document`、`latest_revision`、`from_revision`、`to_revision`、`context_lines`、`max_lines`、`changed`、`diff`、`total_lines`、`returned_lines`、`omitted_lines`、`truncated`。`diff` 是 `difflib.unified_diff` 生成的文本行列表，头部为 `--- rN` / `+++ rM`，增删行带前后缀，`@@` 为变更区间；它是逐行文本差异，不是语义比较、审批或合并。`changed=false` 只表示没有文本差异（同文异号也会如此），不要用它判断修订号或元数据是否相同。`max_lines` 只截断 `diff`，`total_lines` 保留完整差异行数；须同时检查 `truncated` 与 `omitted_lines`，不把截断页当作完整差异。
- `doc_excerpt` 返回 `document`、`revision`、`latest_revision`、`is_latest`、`start_line`、`end_line`、`max_lines`、`content`、`returned_lines`、`total_lines`、`omitted_lines`、`has_more`、`next_start_line`。`revision` 是所选修订元数据但不含完整正文；`content` 最多 `max_lines` 个逻辑行，行尾统一为 LF 且不含文档末尾换行，所以它不是可回写的精确原文。`start_line` 从 1 开始；有下一页就传 `next_start_line` 并自行保存文档 ID、修订号与归档选项，`has_more=false` 时为 `null`。空文档返回空内容、`end_line=null`、`has_more=false`；空文档的 `start_line=1` 合法，非空文档的 `start_line` 不得超过 `total_lines`。`omitted_lines` 是窗口外的总行数，不等于仅剩后面未读的行数；是否还有后续看 `has_more`。要保留文档末尾换行或精确存储文本，用 `doc_get`。归档默认拒绝，未知修订/文档为 `NOT_FOUND`；越界 `start_line` 为 `INVALID_ARGUMENT`（`details.field=start_line`）；无写入。
- `doc_find` 返回 `document`、`revision`（无正文）、`latest_revision`、`is_latest`、`query`、`start_line`、`limit`、`context_lines`、`matches`、`returned_matches`、`total_lines`、`total_matches`、`omitted_matches`、`has_more`、`next_start_line`。每个匹配项为 `line_no`、单行 `snippet`、`context_before` 与 `context_after`；后两项是至多 `context_lines` 项、每项仅 `{line_no,snippet}` 的有序列表，分别只取命中之前的逻辑行与命中之后的逻辑行，窗口受文档首尾限制且各命中独立（不同匹配可重复同一邻行）。`context_lines` 为 0–5 的严格整数，默认 0；默认 0 时两列表为空。命中与邻接 `snippet` 都经规范化且至多 200 字符，长行可带省略号，匹配不区分大小写；`query` 去首尾空白但保留原大小写。邻接预览只装饰当页已返回的匹配，不增加匹配、不改变匹配计数或分页：`total_matches` 只统计 `start_line` 起的匹配行，一行内多次命中只计一行，`omitted_matches` 是本次起点之后未返回的匹配行数，`has_more` 与 `next_start_line` 只由命中行和 `limit` 决定。`next_start_line` 是下一检索起点，仅 `has_more=true` 时为整数；它不是签名游标，下一次可带新词但跨修订稳定遍历须保留同一修订号。空文档或不存在的匹配返回空 `matches`、`has_more=false`、`next_start_line=null`；空文档仍可请求邻接但无命中可装饰。非空文档起点超过总行数为 `INVALID_ARGUMENT`（`details.field=start_line`）；`query` 去首尾空白后须为 1–200 字符的单行文本，`start_line` 至少 1，`limit` 为 1–50；非法 `context_lines`（如负数、6、布尔、浮点或字符串）为 `INVALID_ARGUMENT`（`details.field=context_lines`），并在读取前拒绝。结果只含命中与可选有界邻行，不取回整篇正文，不能替代 `doc_excerpt` 的精确相邻行窗或 `doc_get` 的精确原文；归档默认拒绝，未知文档/修订为 `NOT_FOUND`，只读且无写入。
- `output_get` 返回 `{"output": {...}}`，字段为 `id`、`node_id`、`kind`、`title`、`summary`、`ref`、`created_by`、`created_at`；`summary` 和 `ref` 完整返回，不受搜索或 `node_get` 列表限制。它不加载父节点，也不返回 `claim_id`、fence 等认领凭据。归档叶子上的产出默认返回 `ARCHIVED`（`details.node_id` 为该叶子 ID），显式 `include_archived=true` 才返回；该开关不改变其他工具的门禁。
- `sediment_get` 返回 `{"sediment": {...}}`，字段为 `id`、`target_node_id`、`source_node_id`、`source_output_id`、`source_doc_revision_id`、`summary`、`created_by`、`created_at`；`summary` 完整返回，来源引用可为 `null`，不加载来源节点、产出或文档正文。可见性只按目标分支：目标归档时默认 `ARCHIVED`（`details.node_id` 为该分支 ID），显式 `include_archived=true` 才返回；来源归档或之后的升格不隐藏已沉淀结论。
- 列表的 `next_cursor` 是不透明的下一页游标；`truncated=true` 表示只读到了部分结果。不要把空页或截断页当成全量。续页时保留原查询范围并只传对应入口的游标；游标绑定的是规范化范围，不是 `limit`。不要解码、修改或跨筛选、节点、分节复用游标。`doc_revisions` 与 `event_list` 不使用这种不透明游标，而使用显式修订号/序号边界与方向。

## 读取

| 工具 | 参数（* 必填） | 说明 |
| --- | --- | --- |
| `tree_overview` | `branch_id`（可选分支焦点）、`max_depth` 默认 2（焦点可选 0–10，省略时 1–10，根总览 1–10），`limit` 默认 100（1–500），`cursor`、`include_archived`（false）、`dormant_after_days` 默认 30（1–3650） | 读项目信息、可见节点骨架、叶子状态计数与节点活动认领人；省略 `branch_id` 从主干开始，指定后只读取该分支子树且深度相对焦点计；焦点深度 0 只返回分支头且计数为零。不存在/非分支/归档焦点分别有明确领域错误；归档需显式包含。分页须重复焦点和深度、归档、休眠选项；概览游标绑定完整渲染上下文，可改 `limit`，跨范围、跨视图与旧格式拒绝，须从头分页。`dormant` 只作提示。 |
| `leaf_list` | `status` 或 `statuses`（互斥；状态值 `open`/`in_progress`/`blocked`/`done`/`dropped`，`statuses` 是非空数组并去重按固定顺序规范化）、`claimed_by`（精确 actor，仅未过期活动认领）、`branch_id`（分支及其后代分支）、`limit` 默认 50（1–200）、`cursor`、`include_archived`（false） | 轻量叶子工作队列：按一个或多个有效状态、当前认领人或分支范围过滤，条件是 AND，先过滤再分页；按创建顺序稳定分页，返回阻塞原因与认领摘要。`status` 与 `statuses` 并用、空/未知列表返回 `INVALID_ARGUMENT`。`in_progress` 是当前有效租约的派生状态。默认隐藏自身或祖先归档的叶子；`branch_id` 必须是分支，归档时默认返回 `ARCHIVED`，传 `include_archived=true` 可读该子树。`next_cursor` 绑定规范化状态、认领人、分支与归档选项；可改 `limit`，改变范围或传旧游标返回 `INVALID_ARGUMENT`（`details.field=cursor`），需从头分页。 |
| `node_get` | `node_id`*；`children_limit`（50）、`children_cursor`、`docs_limit`（50）、`docs_cursor`、`outputs_limit`（20）、`outputs_cursor`、`sediments_limit`（20）、`sediments_cursor`、`include_archived`（false） | 读单节点元数据、根到父的 `ancestors` 路径及其可选 `summary_document` 元数据、有效状态、活动认领摘要与分页列表。默认不返回已归档节点。每个分节的 `next_cursor` 只适用于同一节点、该分节与归档选项；换节点、跨分节、改变归档选项或使用旧游标返回 `INVALID_ARGUMENT`（对应 `details.field`），须从头分页；可调整该节 `limit`。 |
| `output_get` | `output_id`*、`include_archived`（false） | 按 ID 读一条产出的完整摘要、标题、类型、引用、归属叶子与创建者/时间；不截断摘要、不加载父节点、不返回认领凭据。归档叶子上的产出默认拒绝，显式包含才可读；未知 ID 为 `NOT_FOUND`，非法 ID 为 `INVALID_ARGUMENT`。只读、无事件或写入。 |
| `sediment_get` | `sediment_id`*、`include_archived`（false） | 按 ID 读一条沉淀的完整摘要、目标、两个来源节点 ID、可选来源产出/文档修订 ID 与创建者/时间；不加载来源正文。仅按目标分支决定可见性，来源归档或升格不影响；归档目标需显式包含。未知/非法 ID 分别为 `NOT_FOUND`/`INVALID_ARGUMENT`；只读、无写入。 |
| `doc_get` | `document_id` 或 `revision_id`（至少一个）、`revision_no`、`include_archived`（false） | 读指定修订或最新修订的标题、正文、哈希与元数据。`revision_id` 是不可变修订 UUID，可单独定位所属文档；与 `document_id` 同用时必须一致，`revision_no` 与 `revision_id` 互斥。归档仍按所属文档，历史修订不可修改。 |
| `doc_diff` | `document_id`*、`from_revision`*、`to_revision`*、`context_lines` 默认 3（0–20）、`max_lines` 默认 80（1–500）、`include_archived`（false） | 只读比较同一文档的指定两个修订，返回有界统一格式文本差异；不要求 `from_revision < to_revision`，方向按实参显示，相同修订可为空差异。参数越界返回 `INVALID_ARGUMENT`；未知文档或修订返回 `NOT_FOUND`；归档默认返回 `ARCHIVED`，显式包含才可比较。不写文档、修订、任务或事件；要读完整正文仍用 `doc_get`，要列举修订用 `doc_revisions`。 |
| `doc_excerpt` | `document_id`*、`revision_no`（省略读最新）、`start_line` 默认 1（至少 1）、`max_lines` 默认 80（1–500）、`include_archived`（false） | 按逻辑行读取一个修订的有界正文窗口，返回修订元数据、起止行、窗口外总行数及 `has_more`/`next_start_line`；不从 0 开始、不返回文档末尾换行、不改变修订；用于看大段正文或沿 `next_start_line` 续读，不是 diff、搜索或修订列表。整篇仍需完整原文时用 `doc_get`；归档默认拒绝、显式包含才可读；未知修订/文档为 `NOT_FOUND`，越界起始行或非法预算为 `INVALID_ARGUMENT`。只读、无写入，`start_line` 是否越界由文档总行数判断（空文档从 1 可读空窗）。 |
| `doc_find` | `document_id`*、`query`*（去首尾空白后 1–200 字符的单行文本）、`revision_no`（省略读最新）、`start_line` 默认 1（至少 1）、`limit` 默认 20（1–50）、`context_lines` 默认 0（0–5 的严格整数）、`include_archived`（false） | 在一个文档修订的逻辑行中不区分大小写地定位文本，返回匹配行号、有界单行片段与各自独立的有限邻接预览。`context_before`/`context_after` 各为至多 N 项 `{line_no,snippet}`，只含命中前/后的文档逻辑行，窗口受边界限制、可重复，片段规范化且至多 200 字符；默认 0 返回空列表且不改变旧调用。预览不增加匹配，不改变 `total_matches`/`omitted_matches`（从所给起点按匹配行统计、行内多次命中只计一行）、`has_more` 或 `next_start_line`；后者供相同修订、查询与归档选项下续读。不返回整篇正文、不做正则或跨行匹配；非法参数（含 `context_lines` 非整数、小于 0 或大于 5）为 `INVALID_ARGUMENT`，精确相邻行用 `doc_excerpt`、完整原文用 `doc_get`；归档默认拒绝，未知文档/修订为 `NOT_FOUND`，空文档从 1 返回空结果，非空文档越界起点为 `INVALID_ARGUMENT`。只读、无事件或写入。 |
| `doc_revisions` | `document_id`*、`limit` 默认 20（1–100）、`before`、`after`、`order`（`desc` 默认或 `asc`）、`include_archived`（false） | 只读一页修订元数据，不返回正文。`before`（至少 1）与 `after`（至少 0）是严格排他的修订号上下界；可组合成有界切片或合法空窗，反向边界与非法方向返回 `INVALID_ARGUMENT`。默认最新优先，倒序有更多匹配时 `next_before` 是下一页上界；正序有更多匹配时 `next_after` 是下一页下界。续页复用 `order`、其他边界及归档选项；末页游标为 `null`，调用方仍保存已读到的最高修订号。归档分支默认拒绝，显式 `include_archived=true` 才返回；不写修订、任务、认领或事件，需读正文时用 `doc_get`。 |
| `event_list` | `limit` 默认 20（1–100）、`before_seq`、`after_seq`、`event_type` 或 `event_types`（互斥）、`event_actor` 或 `event_actors`（互斥）、`entity_type`、`entity_id`、`since`、`until`、`order`（`desc` 默认或 `asc`） | 只读一页脱敏审计时间线，不返回事件载荷。`before_seq`/`after_seq` 是严格排他的事件序号上下界，可与时间、类型、actor、实体过滤按 AND 组合；同维多值按 OR 去重，过滤先于分页。`event_actor(s)` 只匹配已记录的自述标签，不改调用者身份，也不认证在线状态。时间戳须带 UTC 偏移；反向边界、反向时间窗、非法方向、互斥参数并用或未知值返回 `INVALID_ARGUMENT`。认领事件只映射到叶子 ID，不返回原始认领 ID 或 fence。倒序续页用 `next_before`→`before_seq`；正序用 `next_after`→`after_seq` 并保留 `order="asc"`。末页游标为 `null`，正序检查点应保存已返回的最大序号；无需为读取而更新事件或任务。 |
| `search` | `query`*（非空，最多 200 字符）、`limit` 默认 20（1–50）、`cursor`、`include_archived`（false）、`types`（可选非空数组）、`branch_id`（可选分支节点 ID） | 不区分大小写地搜索节点标题/说明、当前文档修订、产出与沉淀摘要，可同时按结果类型与分支范围过滤。`types` 可含 `node`、`document`、`output`、`sediment`，去重后按此固定顺序规范化；`branch_id` 必须是分支节点（项目主干根也接受），范围包含该分支及其全部后代，叶子的文档/产出/沉淀随所属节点归属。**范围与类型先过滤再分页**，`total_matches` 与 `next_cursor` 只针对过滤后的命中；`next_cursor` 绑定不区分大小写的查询词、规范化类型、分支范围与归档选项；可改 `limit`，同一查询的大小写差异、重复类型或等价顺序仍属同范围，改变范围或传旧游标返回 `INVALID_ARGUMENT`（`details.field=cursor`），须从头分页；任一过滤省略或 `null` 保持全量，空类型数组或未知值返回 `INVALID_ARGUMENT`，非分支返回 `INVALID_NODE_KIND`，未知或非法 ID 返回 `NOT_FOUND`/`INVALID_ARGUMENT`，归档分支默认返回 `ARCHIVED`，需同时 `include_archived=true`。返回有界片段、类型、所属节点及规范化 `types`/`branch_id`。 |

## 终端只读概览、节点、工作队列、检索与文档（CLI，不是 MCP 工具）

终端没有 MCP 宿主时，运行 `task-tree overview [path]` 从主干查看可见树；`--branch <分支ID>` 聚焦单个分支，深度相对焦点且只统计该子树。它复用 `tree_overview` 的归档过滤、休眠提示、活动认领摘要（仅 `actor`/`expires_at`，不含凭据）、稳定分页与截断原因，只是查看，不初始化、不认领、不写任务或事件。省略路径时读 `TASK_TREE_WORKSPACE` 或当前目录；缺库返回 `NOT_FOUND`。可选参数：`--branch`、`--max-depth`（默认 2；焦点可选 0–10，根总览 1–10）、`--limit`（默认 100，1–500）、`--cursor`、`--include-archived`、`--dormant-after-days`（默认 30，1–3650）、`--json`。默认输出按实际父子关系缩进的人读树与状态/认领/休眠/分页摘要，焦点结果标出 `branch_id`；`--json` 返回单对象，含 `command`、`version`、`workspace` 与 `tree_overview` 的领域结果字段。截断页只包含部分节点，按 `next_cursor` 翻页；只有下一页游标存在时，人读输出还会提示保留原筛选与选项，并把该游标传给 `--cursor`，仅因 `--max-depth` 截断时不会误报下一页。概览游标绑定规范化焦点或全项目模式及 `max_depth`、归档与休眠选项；同一上下文可改 `--limit`，改变焦点、深度、归档或休眠选项、主干/焦点互换、跨入口或传旧格式游标返回 `INVALID_ARGUMENT`（`details.field=cursor`），须从头分页。同普通命令一样，打开已有数据库时执行迁移检查，并非 `doctor` 式只读连接。

终端没有 MCP 宿主时，运行 `task-tree leaves [path]` 查看当前叶子队列。它复用 `leaf_list` 的有效状态、当前认领人、分支子树与归档过滤（条件按 AND 组合），只查询，不认领、不续租、不写任务或事件；输出不含 `claim_id`/fence。省略路径时读 `TASK_TREE_WORKSPACE` 或当前目录；缺库返回 `NOT_FOUND` 且不初始化。

可选参数：`--status STATUS`（可重复；`open`/`in_progress`/`blocked`/`done`/`dropped`，去重按固定顺序，多值在同一页结果中过滤并分页）、`--claimed-by ACTOR`（仅未过期活动认领）、`--branch ID`（分支及后代分支）、`--limit LIMIT`（默认 50，1–200）、`--cursor CURSOR`、`--include-archived`、`--json`。默认输出有限行的人读视图；还有下一页时提示保留原筛选与选项，并把游标传给 `--cursor`；`--json` 返回单对象，包含筛选条件、叶子摘要、匹配总数、分页与截断信息。只传一个 `--status` 时旧参数与 JSON 兼容；传多个时人读 `Filters` 显示 `statuses=...`，JSON `filters.statuses` 为有序数组。`--cursor` 绑定规范化筛选、分支与 `--include-archived`；可改 `--limit` 或等价状态写法，改变范围或使用旧游标返回 `INVALID_ARGUMENT`（`details.field=cursor`），须从头分页。完成或释放认领仍用上表的 MCP 写工具。

终端没有 MCP 宿主时，运行 `task-tree search "<query>" [path]` 在节点标题/说明、当前文档修订、产出与沉淀摘要中检索。它复用 `TaskTree.search` 的非空 Unicode 查询、不区分大小写匹配、有界摘要与稳定游标分页；只查询，不认领、不写任务或事件，缺库返回 `NOT_FOUND` 且不初始化。省略路径时读 `TASK_TREE_WORKSPACE` 或当前目录。可选参数：`--limit LIMIT`（默认 20，1–50）、`--cursor CURSOR`、`--include-archived`（默认隐藏归档节点及其文档）、`--type TYPE`（可重复，值 `node`/`document`/`output`/`sediment`）、`--branch ID`（可选分支子树范围，包含分支自身；主干根覆盖全项目，叶子或未知 ID 报错，归档分支需配合 `--include-archived`）、`--json`。类型与分支范围先过滤再分页，默认全选且不限分支；未知类型或非法 ID 返回 `INVALID_ARGUMENT` 错误信封。默认输出 Query、结果类型/标题/ID、文档修订与所属节点、摘要片段和分页信息；还有下一页时提示保留原查询、筛选与选项，并把游标传给 `--cursor`；有过滤时多一行 `Filters`，分支范围显示 `branch_id`。`--json` 返回领域结果字段（含规范化后的 `types` 与 `branch_id`）。`--cursor` 绑定查询词（不区分大小写）、规范化类型、分支范围与 `--include-archived`；可改 `--limit`，改变范围或使用旧游标返回 `INVALID_ARGUMENT`（`details.field=cursor`），须从头分页。它不返回认领凭据，也不替代 `doc_get` 阅读全文。

终端需要查看单个分支或叶子的上下文时，运行 `task-tree show <node_id> [path]`。它复用 `node_get`，显示根到父的祖先路径、节点字段、有效状态、活动认领摘要（仅 `actor`/`expires_at`，不含凭据）、来源更新、子节点、文档元数据、产出与沉淀，不返回文档正文。人读 `Ancestors:` 用 `>` 串联祖先，自身归档的祖先标为 `[branch; archived]`，根节点为 `(none)`；有摘要的祖先另起一行 `Ancestor summary: ... -> 标题 (文档 ID), revision N`（只打元数据，不打正文）；JSON 含带 `summary_document` 的 `ancestors` 数组。子节点/文档/产出/沉淀分别支持 `--children-limit`（默认 50，1–100）、`--docs-limit`（默认 50，1–100）、`--outputs-limit`（默认 20，1–100）、`--sediments-limit`（默认 20，1–100）及对应的 `--children-cursor`、`--docs-cursor`、`--outputs-cursor`、`--sediments-cursor`；默认忽略归档内容，显式传 `--include-archived` 才可读取归档节点。人读输出逐节报告是否还有下一页；某节有下一页时，指明节名与对应游标选项（`children`/`--children-cursor`、`documents`/`--docs-cursor`、`outputs`/`--outputs-cursor`、`sediments`/`--sediments-cursor`），并提示重复传入其他选项，避免只翻一个列表时丢掉其他节的限制。它还支持 `--json`、在省略路径时读 `TASK_TREE_WORKSPACE` 或当前目录；缺库返回 `NOT_FOUND` 且不初始化，不认领、不写任务或事件。各节的 `--*-cursor` 只适用于同一节点、该分节与 `--include-archived`，可调整该节 `--*-limit`；换节点、跨分节、改变归档选项或使用旧游标以 `INVALID_ARGUMENT`（对应 `details.field`）拒绝，须从头分页。它是 CLI 适配层，不是 MCP 工具；`--json` 在领域结果上增加 `command`、`version`、`workspace`。

要读一条产出或沉淀的完整记录，分别运行 `task-tree output <output_id> [path]` 或 `task-tree sediment <sediment_id> [path]`。它们复用 `output_get`/`sediment_get`：摘要完整打印（不截断），空摘要显示 `(empty)`，`ref`/来源引用缺失显示 `(none)`；不加载父节点、来源正文，也不打印认领凭据。默认隐藏目标归档的产出或沉淀，显式 `--include-archived` 才可读；沉淀只看目标分支，来源归档或升格不隐藏它。非法 ID 为 `INVALID_ARGUMENT`，未知 ID 为 `NOT_FOUND`，缺库不初始化；`--json` 在领域结果上增加 `command`、`version`、`workspace`。它们是只读 CLI 适配层，不是额外 MCP 工具，不写任务或事件。

从 `show` 的文档元数据取得文档 ID 后，运行 `task-tree doc <document_id> [path]` 读取一个修订的完整正文与元数据。它复用 `doc_get`：默认取最新修订，`--revision N` 取指定历史修订；默认拒绝归档分支里的文档，显式传 `--include-archived` 才可读取。省略路径时读 `TASK_TREE_WORKSPACE` 或当前目录；缺库返回 `NOT_FOUND` 且不初始化，不认领、不写任务或事件。默认输出文档/节点/角色、修订号与是否最新、Revision ID、标题、创建者/时间、正文 SHA-256、可选 Note 与正文；`--json` 在领域结果上增加 `command`、`version`、`workspace`，保留 `doc_get` 的 `document`、`revision`、`latest_revision`、`is_latest`。它是 CLI 适配层，不是 MCP 工具；只读取一个已存在修订，不创建或改写文档，也不列出其他文档。

已有来源修订 UUID（如沉淀的 `source_doc_revision_id`）时，运行 `task-tree revision <revision_id> [path]` 直接读取该历史修订，无需先定位文档。它复用 `doc_get(revision_id=...)`，归档分支中的修订仍默认拒绝、显式 `--include-archived` 才可读取；未知或非法 ID 返回 `NOT_FOUND`/`INVALID_ARGUMENT`，省略路径时读 `TASK_TREE_WORKSPACE` 或当前目录，缺库返回 `NOT_FOUND` 且不初始化。默认输出与 `task-tree doc` 相同；`--json` 增 `command="revision"`、`version`、`workspace`，保留相同领域字段。它是 CLI 适配层，不是 MCP 工具；只读一个已存在修订，不认领、不创建或改写文档，也不写任务或事件。

要比较同一文档的两个修订而不读取两份全文，运行 `task-tree diff <document_id> [path] --from-revision N --to-revision N`，或使用上表的 `doc_diff`。两者返回同样的领域结果：`document`、`latest_revision`、`from_revision`、`to_revision`、`context_lines`、`max_lines`、`changed`、`diff`、`total_lines`、`returned_lines`、`omitted_lines`、`truncated`。`--from-revision` 与 `--to-revision` 必填且各至少 1；`--context` 为 0–20 的上下文行数（默认 3），`--max-lines` 为 1–500 的输出上限（默认 80）。`--from-revision` 与 `--to-revision` 的比较方向由实参决定，不要求旧到新；不等修订可能没有文本差异，`changed=false` 不代表修订元数据相同。`--max-lines` 只限制 `diff` 行数，`total_lines`、`returned_lines`、`omitted_lines` 与 `truncated` 用来识别截断；它是逐行文本 diff，不是语义判断或合并，不回退或修改修订。未知文档/修订沿用 `NOT_FOUND`，非法参数或未知选项返回结构化 `INVALID_ARGUMENT`（CLI 参数错误含 `--json` 时也不初始化缺失工作区）。默认拒绝归档文档，显式 `--include-archived` 才可比较；省略路径时读 `TASK_TREE_WORKSPACE` 或当前目录，缺库返回 `NOT_FOUND` 且不初始化。人读显示比较的修订号、上下文与差异、行数及截断提示；`--json` 在领域结果上增加 `command="diff"`、`version`、`workspace`。它是只读 CLI 适配层，也不写任务或事件。

要读一篇大文档的某一段而不打印整篇正文，用上表的 `doc_excerpt`，或运行 `task-tree excerpt <document_id> [path] [--revision N] [--start-line N] [--max-lines N] [--include-archived] [--json]`。`--start-line` 从 1 开始（默认 1），`--max-lines` 为 1–500（默认 80）；`--revision` 省略读最新，指定则读同文档的该修订。结果含 `document`、`revision`（无正文）、`latest_revision`、`is_latest`、`start_line`、`end_line`、`max_lines`、`content`、`returned_lines`、`total_lines`、`omitted_lines`、`has_more`、`next_start_line`；这些正文行经过换行归一化且省去文档末尾换行，需要精确存储文本或整篇正文时用 `task-tree doc`/`doc_get`。窗口有后继时人读提示 `--start-line <next_start_line>`，下一次仍须带正确的文档 ID、修订号与归档选项；`start_line` 越界或参数非法为 `INVALID_ARGUMENT`；空文档可从 1 读空窗且 `has_more=false`。未知或归档默认门禁同其他读入口，缺库不初始化；`--json` 在领域结果上加 `command="excerpt"`、`version`、`workspace`。它只读一个窗口，不写任务、修订或事件。

要在大文档中定位词句而不取回整篇正文，用上表的 `doc_find`，或运行 `task-tree find <document_id> <query> [path] [--revision N] [--start-line N] [--limit N] [--context N] [--include-archived] [--json]`。`--context N` 可为 0–5 的整数（默认 0），只装饰本次 `matches` 中每个命中：`context_before` 与 `context_after` 各为至多 N 项规范化、至多 200 字符的 `{line_no,snippet}`，分别取命中前/后的逻辑行，窗口受边界限制且跨命中可重叠重复。它不改变 `returned_matches`、`total_lines`、`total_matches`、`omitted_matches`、`has_more` 或 `next_start_line`，不返回整篇正文。匹配不区分大小写且仅限单个逻辑行内；位置参数查询去首尾空白后须为 1–200 字符的单行文本，`--start-line` 从 1 开始（默认 1），`--limit` 为 1–50（默认 20），`--revision` 省略读最新。结果含 `document`、`revision`（无正文）、`latest_revision`、`is_latest`、`query`、`start_line`、`limit`、`context_lines`、`matches`、`returned_matches`、`total_lines`、`total_matches`、`omitted_matches`、`has_more`、`next_start_line`。`--json` 在领域结果上加 `command="find"`、`version`、`workspace`；人读默认只显示匹配行，`--context` 大于 0 且有命中时标明前后预览，并分别显示 `before`、命中与 `after` 片段，不将其冒充精确正文。有后继时人读提示下次 `--start-line <next_start_line>`，下一次仍须保留同一修订号（同一个 `--revision`）、查询与归档选项；它是新一次查询，不是签名游标。空文档/无匹配的 `has_more=false`；非空文档越界起点、非法参数（含 `--context` 越界或非整数）为 `INVALID_ARGUMENT`（后者指向 `context_lines`）；未知文档/修订和归档默认门禁沿用其他读入口，缺库不初始化。它只读，不写任务、修订或事件。需要精确相邻行用 `excerpt`，需要完整原文用 `doc`。


要发现一篇文档有哪些修订而不读取整篇正文，MCP 宿主可调用上表的只读工具 `doc_revisions`；没有 MCP 宿主时运行 `task-tree revisions <document_id> [path]`。两者返回文档身份与最新修订号，以及一页修订元数据（Revision ID、修订号、标题、创建者/时间、正文 SHA-256 与可选 Note）；不返回正文，需后用 `doc --revision N` 阅读。默认按修订号从新到旧排列；可传 `--order asc` 从旧到新追溯，并组合严格排他的修订号边界 `--after N`（N 至少为 0）与 `--before N`（N 至少为 1）。`--order` 只接受 `desc`/`asc`，其他输入返回 `INVALID_ARGUMENT`（字段 `order`）；`after > before` 拒绝，相等为合法空窗。默认拒绝归档分支里的文档，显式传 `--include-archived` 才可读取；省略路径时读 `TASK_TREE_WORKSPACE` 或当前目录，缺库返回 `NOT_FOUND` 且不初始化。其他选项为 `--limit LIMIT`（默认 20，1–100）、`--include-archived`、`--json`。响应顶层 `order` 回显方向；倒序且有下一页时给 `next_before`，传给下一次 `--before`；正序且有下一页时给 `next_after`，以 `--after` 继续并保留原 `--order asc` 与其他边界。末页游标为 `null`；正序增量读取应保存已返回的最高修订号作为检查点，不因末页清空它。人读输出显示 `newest first`/`oldest first` 并提示对应的 `--before` 或 `--after --order asc` 续读方式。它不修改或创建修订、不认领、不写任务或事件。CLI `--json` 增加 `command`、`version`、`workspace`，保留领域/MCP 结果的 `document`、`latest_revision`、`revisions`、`limit`、`order`、`next_before`、`next_after`；两边都不替代 `doc_get` 阅读正文。


要审计工作区何时由谁留下过事件，MCP 宿主可调用上表的只读工具 `event_list`，终端运行 `task-tree history [path]`。两者复用只读领域查询 `event_list`，按所选方向列出 `seq`、事件类型、`actor`（声称的操作者标签）、实体类型/ID 与创建时间，不返回事件载荷或任务正文。MCP 用 `before_seq`/`after_seq`、`event_type(s)`、`event_actor(s)` 等参数，续读时相应传 `before_seq` 或 `after_seq` 与 `order`；它不改调用身份。CLI 可选参数：`--order {desc,asc}`（默认 `desc` 从新到旧，`asc` 从旧到新）、`--limit LIMIT`（默认 20，1–100）、`--before SEQ`（只取序号严格更小的事件）、`--after SEQ`（只取序号严格更大的事件；从 `0` 开始可覆盖全部，正序增量读取时保存并复用这个下界）、`--type TYPE`（可重复，按精确事件名过滤，如 `leaf.claimed`、`output.created`；类型须为非空单行且≤64字符）、`--actor ACTOR`（精确匹配事件标签，可重复；非空单行且≤128字符）、`--entity-type TYPE`（实体类型，非空单行且≤64字符）、`--entity-id UUID`（实体 ID，必须为合法 UUID，规范化为小写；可单独使用）、`--since TIMESTAMP`（含起始时刻）、`--until TIMESTAMP`（不含结束时刻），以及 `--json`。时间窗两端必须是带显式 UTC 偏移的 ISO 8601 时间戳（如 `2026-03-01T18:02:00+08:00` 或 `2026-03-01T10:02:00Z`），不支持无时区的本地/日期字符串；响应的 `filters.since`/`filters.until` 给出规范化后的 UTC 毫秒精度 ISO 8601 字符串（`Z` 后缀），未指定为 `null`；输入中超出毫秒的精度会被截断到毫秒。`since > until`、负的 `--after`、`after > before`、非字符串或 `asc`/`desc` 之外的 `order` 返回 `INVALID_ARGUMENT`（方向错误的 `details.field` 为 `order`）；时间窗或序号窗口两端相等为合法空窗。`filters.after_seq` 与 `filters.before_seq` 分别回显生效的整数下界/上界或 `null`；人读 `Filters` 设置上界时也显示 `before_seq`；所有条件在分页前按 AND 组合，所选方向决定先返回哪一端。同一选项的多个值按 OR 匹配（如两个 `--type` 命中任一类型），类型、actor 与实体维度按 AND 组合；多个值先去重，过滤先于分页。实体过滤匹配输出中已脱敏的类型与 UUID；认领事件规范化为 `leaf`/叶子 UUID，不能用原始 `claim_id` 匹配。旧单值参数与 JSON 的 `filters.type`/`filters.actor` 保持兼容，`filters.types`/`filters.actors` 始终为规范化数组（重复值只保留一次；领域 `event_types`/`actors` 集合输入按字典序规范化，CLI 保留传入顺序）；`filters.entity_type`/`filters.entity_id` 无过滤时为 `null`。不校验类型是否当前已知，合法但不存在的事件名或实体返回空页；单值与多值并用、空集合、非列表或非字符串、空/超长/多行标签、非法 UUID、非法时间窗或序号返回 `INVALID_ARGUMENT`。为减少凭据披露，认领类事件只把实体规范化为对应叶子引用（`entity_type=leaf`、叶子的 `entity_id`），可用 `show <leaf_id>` 查看当前状态；输出白名单不包含 `claim_id`、fence 或 `payload_json` 原文。它不认证 actor、不证明实时在线，不认领、不写事件或任务；已归档实体的历史事件仍可见，缺库返回 `NOT_FOUND` 且不初始化。打开已有数据库时仍执行正常迁移检查，不是 `doctor` 式只读连接。响应顶层 `order` 回显方向；仅正序且还有匹配事件时 `next_after` 非空，续读时重复其他筛选与边界并传 `--order asc --after <next_after>`；仅倒序且还有匹配事件时 `next_before` 非空，传 `--before <next_before>`（或保留默认倒序）。最后一页游标为 `null`；调用方应保存已返回的最大序号作为检查点，不要用游标清空检查点。`--json` 单对象含 `command`、`version`、`workspace` 与 `events`、`limit`、`order`、`next_before`、`next_after`；后两字段不适用于当前方向时为 `null`，`filters` 不新增方向键。它是 CLI 适配层，不是 MCP 工具，也不替代 `tree_overview` 的当前状态或 `show` 的当前认领摘要。

## 建树与编辑

| 工具 | 参数（* 必填） | 说明 |
| --- | --- | --- |
| `branch_add` | `parent_id`*、`title`*、`brief` 默认 `""` | 在主干或分支下加长期主题分支。 |
| `leaf_add` | `parent_id`*、`title`*、`brief` 默认 `""`、`done_criteria`、`origin` 默认 `"adhoc"`、`document_id`、`doc_revision_id`、`anchor` | 在分支下加叶子（内核也接受主干，但优先归类到分支）。来自文档时 `origin="document"`，来源固定到真实修订 ID 或文档 ID，可带锚点。新叶子初始为 `open`。 |
| `leaf_edit` | `leaf_id`*、`revision`*、`title`、`brief`、`done_criteria` | 编辑 `open` 叶子，`revision` 来自最近一次 `node_get`/`tree_overview`；省略字段不变。`done_criteria` 用空字符串清除。 |
| `leaf_promote` | `leaf_id`* | 把 `done`/`dropped` 且无有效认领的叶子单向原地升格为分支。节点 ID、历史事件以及文档/产出/沉淀保留，但完成标准与来源关联等叶子专属字段被清空，且没有降级工具；需要时先另存这些信息。 |
| `branch_archive` | `branch_id`*（非主干分支） | 只给该分支写归档标记并隐藏其整棵子树，不删除数据、不改变叶子工作状态。子树中任一叶子有未过期认领时返回 `HAS_ACTIVE_CLAIM`；主干不可归档。对已直接归档的分支重复调用是幂等的。 |
| `branch_restore` | `branch_id`* | 只清除该分支自身的归档标记；不会连带修改祖先或后代的标记。对已恢复的分支重复调用是无写入的幂等操作。 |
| `leaf_block` | `leaf_id`*、`reason`* | 把未认领的 `open` 叶子标为阻塞，写明具体原因。 |
| `leaf_reopen` | `leaf_id`* | 把无有效认领的 `blocked`/`done`/`dropped` 叶子恢复为 `open`；不能恢复 `promoted`，有活动认领时先释放或完成。 |

## 文档

| 工具 | 参数（* 必填） | 说明 |
| --- | --- | --- |
| `doc_create` | `node_id`*、`title`*、`content`*、`role` 默认 `"material"`、`note` | 在未归档的主干/分支/叶子上建修订 1。`material` 可多篇；`summary` 仅主干或分支可用，每个节点仅一篇，之后用 `doc_revise` 更新；叶子只能用 `material`。返回修订元数据，不含正文。 |
| `doc_revise` | `document_id`*、`base_revision`*、`title`*、`content`*、`note` | 基于读到的 `base_revision` 提交完整新标题与正文；旧修订保留。正文或标题没变也会被拒绝。返回修订元数据，不含正文。 |

## 认领、交付与完成

| 工具 | 参数（* 必填） | 说明 |
| --- | --- | --- |
| `leaf_claim` | `leaf_id`*、`lease_seconds` 默认 1800（60–86400） | 原子认领 `open` 叶子。成功 `data` 带 `claim_id`、`leaf_id`、`actor`、`fence`、`lease_seconds`、`acquired_at`、`last_renewed_at`、`expires_at`、`effective_status="in_progress"`。 |
| `leaf_renew` | `leaf_id`*、`claim_id`*、`fence`*、`lease_seconds` | 仅当前有效持有者续租；省略租期沿用旧值。返回更新后的到期时间。不会自动续租。 |
| `leaf_release` | `leaf_id`*、`claim_id`*、`fence`* | 有效持有者主动释放，叶子回到 `open`，不记为完成。 |
| `leaf_finish` | `leaf_id`*、`claim_id`*、`fence`*、`outcome`*、`closing_note` | `outcome` 为 `"done"` 或 `"dropped"`；用当前凭证结束认领并写结论/原因。 |
| `output_add` | `leaf_id`*、`claim_id`*、`fence`*、`kind`*、`title`*、`summary`、`ref`、`idempotency_key` | 当前持有者追加产出记录；`kind` 例如 `artifact`、`commit`、`finding`、`test`。不改变叶子状态。传 `idempotency_key` 后，同 actor、同工具、同键且参数相同会直接返回首次结果，不重复写入；参数不同返回 `IDEMPOTENCY_CONFLICT`。 |
| `sediment_add` | `target_node_id`*、`source_node_id`*、`summary`*、`source_output_id`、`source_doc_revision_id`、`idempotency_key` | 把来源结论沉淀到未归档分支或主干。`source_output_id` 与 `source_doc_revision_id` 必须且只能给一个；来源必须确实属于 `source_node_id`。不需要 claim 凭证，也不自动修改任何文档。`idempotency_key` 语义同 `output_add`。 |

## 快照导出、导入与恢复（CLI/Python，不是 MCP 工具）

仅在用户明确要求分享、归档或恢复时操作，不要因“备份习惯”擅自导出到仓库或外发。

1. 导出/导入只通过已安装的 `task-tree` CLI 或 Python 门面执行，**不是 MCP 工具**。
2. `task-tree export <workspace> -o tree.json` 生成可携带 JSON；`--format markdown` 只生成供人阅读的审阅稿。JSON 才是唯一可导入格式，Markdown 不能恢复。
3. `task-tree import <snapshot.json> <new-workspace> --actor <标签>` 只能恢复到尚无任务树的全新/空目标；内核拒绝覆盖已有工作区，也不做局部合并。不要先删掉协作者的工作区再“恢复”，也不要直接改数据库来绕过。
4. **JSON 快照含完整历史与活动认领凭证**（包括 `claim_id`、fence、幂等记录）。把它当敏感文件保管，不贴进聊天、日志、文档或公开仓库；Markdown 已省略这些凭证，但内容仍可能含项目内部资料。
5. 导出是某个时点的一致性快照，不是实时热备份、跨机同步或身份认证。恢复后原租约时间戳与证书仍按原值保留，只有仍有效且属于你的认领才能继续使用；接手他人叶子前仍按正常流程重新读树和认领。

## 最小协作闭环

```text
tree_overview / leaf_list / search
  → node_get / doc_get（相关背景）
  → leaf_claim（保存 claim_id + fence + expires_at）
  → 执行 → output_add
  → sediment_add（有可复用结论时）
  → leaf_finish(done|dropped) 或 leaf_release
```

需要提前结束时用 `leaf_release`，不要把未完成写成 `done`。租期快到用 `leaf_renew`。
