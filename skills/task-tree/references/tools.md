# task-tree 工具速查

这 17 个是 P0 工具面。MCP 宿主可能给工具名加前缀（如 `mcp__task-tree__leaf_claim`）；按末尾的任务树工具名识别即可。`actor` 与 `workspace` 由 MCP Server 启动配置决定，**不是工具参数**。

## 返回约定

成功：

```json
{"ok": true, "data": {}, "meta": {"server": "task-tree", "version": "0.1.0rc1", "actor": "alice", "temporary_actor": false, "schema_version": 2}}
```

失败（MCP 结果为 `isError: true`，仍带同样的 JSON 结构）：

```json
{"ok": false, "error": {"code": "CLAIM_HELD", "message": "...", "hint": "...", "details": {}}, "meta": {"schema_version": 2}}
```

- 先看 `error.code`，再看 `hint`/`details` 决定下一步；不要匹配英文报错句子。
- `meta.actor` 是服务端实际写入的归属标签；`meta.temporary_actor=true` 表示本次进程没有持久身份。
- `meta.schema_version` 在尚未成功打开数据库时可能为 `null`；能打开数据库后的领域错误会带真实版本。
- `tree_overview` 的 `data` 顶层含 `project`、`schema_version`、`nodes`、`leaf_status_counts`、`total_visible_nodes`、`truncated`、`truncated_reasons`、`next_cursor`、`limit`、`max_depth`。`truncated_reasons` 可能含 `max_depth` 或 `max_nodes`。
- `node_get` 的 `children`、`documents`、`outputs`、`sediments` 各自是 `{items, truncated, next_cursor}`。`node.documents` 仅有元数据，读正文必须用 `doc_get`。`active_claim` 只显示 `actor` 与 `expires_at`，不会向其他会话泄露 `claim_id`。
- 列表的 `next_cursor` 是下一页游标；`truncated=true` 表示只读到了部分结果。不要把空页或截断页当成全量。

## 读取

| 工具 | 参数（* 必填） | 说明 |
| --- | --- | --- |
| `tree_overview` | `max_depth` 默认 2（1–10），`limit` 默认 100（1–500），`cursor` | 读项目信息、可见节点骨架与叶子状态计数；从主干开始。 |
| `node_get` | `node_id`*；`children_limit`（50）、`children_cursor`、`docs_limit`（50）、`docs_cursor`、`outputs_limit`（20）、`outputs_cursor`、`sediments_limit`（20）、`sediments_cursor`、`include_archived`（false） | 读单节点元数据、有效状态、活动认领摘要与分页列表。默认不返回已归档节点。 |
| `doc_get` | `document_id`*、`revision_no`（省略取最新）、`include_archived`（false） | 读指定修订或最新修订的标题、正文、哈希与元数据。历史修订不可修改。 |

## 建树与编辑

| 工具 | 参数（* 必填） | 说明 |
| --- | --- | --- |
| `branch_add` | `parent_id`*、`title`*、`brief` 默认 `""` | 在主干或分支下加长期主题分支。 |
| `leaf_add` | `parent_id`*、`title`*、`brief` 默认 `""`、`done_criteria`、`origin` 默认 `"adhoc"`、`document_id`、`doc_revision_id`、`anchor` | 在分支下加叶子（内核也接受主干，但优先归类到分支）。来自文档时 `origin="document"`，来源固定到真实修订 ID 或文档 ID，可带锚点。新叶子初始为 `open`。 |
| `leaf_edit` | `leaf_id`*、`revision`*、`title`、`brief`、`done_criteria` | 编辑 `open` 叶子，`revision` 来自最近一次 `node_get`/`tree_overview`；省略字段不变。`done_criteria` 用空字符串清除。 |
| `leaf_promote` | `leaf_id`* | 把 `done`/`dropped` 且无有效认领的叶子原地升格为分支，保留其历史与来源。 |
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
| `output_add` | `leaf_id`*、`claim_id`*、`fence`*、`kind`*、`title`*、`summary`、`ref` | 当前持有者追加产出记录；`kind` 例如 `artifact`、`commit`、`finding`、`test`。不改变叶子状态。 |
| `sediment_add` | `target_node_id`*、`source_node_id`*、`summary`*、`source_output_id`、`source_doc_revision_id` | 把来源结论沉淀到未归档分支或主干。`source_output_id` 与 `source_doc_revision_id` 必须且只能给一个；来源必须确实属于 `source_node_id`。不需要 claim 凭证，也不自动修改任何文档。 |

## 最小协作闭环

```text
tree_overview
  → node_get / doc_get（相关背景）
  → leaf_claim（保存 claim_id + fence + expires_at）
  → 执行 → output_add
  → sediment_add（有可复用结论时）
  → leaf_finish(done|dropped) 或 leaf_release
```

需要提前结束时用 `leaf_release`，不要把未完成写成 `done`。租期快到用 `leaf_renew`。
