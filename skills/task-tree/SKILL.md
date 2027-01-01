---
name: task-tree
description: 在 task-tree 任务树上协作推进长期项目：先读主干与分支资料，认领一个叶子任务，执行并记录产出，把可复用结论沉淀回分支或主干，再完成或释放。用户提到“任务树”、长期项目资料、多 Agent/多会话分工、认领叶子或沉淀结论，工作区已有 .task-tree/tree.db，或当前任务来自 task-tree 时使用。Use for task-tree coordination, leaf claims, outputs, or sedimenting knowledge.
---

# task-tree 协作流程

## 何时使用

- 提到 task-tree、任务树，或工作区已有 `.task-tree/tree.db` 时使用。
- 普通问答，或用户未要求且工作区无任务树时，不强行使用。
- 独立的通用协作流程，不依赖 ICODE、工单、Git 或 PR。代码仓只是执行任务的地方，任务树不授权你访问其他系统。

## 树的含义

- **主干 trunk**：项目共性底座——背景、术语、规范、架构与共享资料，持续修订。
- **分支 branch**：持续存在的主题或职责域，可以继续分叉；分支没有“完成”状态，不代表 Git 分支。
- **叶子 leaf**：一个有边界、可认领、可完成或放弃的小任务。
- **沉淀 sediment**：把叶子产出或文档修订中的可复用结论，连同来源记录到分支或主干；它不是代码合并，也不等于修改文档。

## 1. 先读树，再行动

1. 先读 tree_overview；recent、scope/subtree_leaf_status_counts、leaf_statuses。leaf_list：按状态（可多选）、claimed/unclaimed（互斥）/claimable、sort=created|created_desc|updated|updated_asc|title|parent_title|closed|closed_asc|lease_expires_asc、title_contains、parent_title_contains、created/closed_since/before、updated_since/before、lease_expires_before、status_counts、include_details、include_ancestor_path。CLI：`task-tree overview`、`task-tree leaves`、`task-tree show --show-updated`、`task-tree doc`、`task-tree revisions`、`task-tree revision`、`task-tree history`。
2. 检索用 `search`（CLI `task-tree search`）查节点、文档、摘要；`types`/`branch_id`/subtree先过滤。完整产出或沉淀按 ID 用 `output_get`/`sediment_get`（CLI `output`/`sediment`），不加载来源；归档隐藏。续页保留筛选、分支、分节与归档选项；可改 `limit`，换范围须重读。
3. `node_get` 看 `ancestors`、`summary_document`。`doc_get` 读资料，`doc_excerpt` 按行读，`doc_find`（CLI `task-tree find`）定位；`context_lines`（0–5，默认0）加邻接预览。`doc_outline`（CLI `task-tree outline`）列 ATX/单行 Setext；级别先筛后分页；`section_end_line` 按全篇算，`parent_line_no` 为最近更低级父行；保守预览。`next_start_line` 续读同修订号，不替代正文；差异用 `doc_diff`。沉淀的 `source_doc_revision_id` 用 `doc_get(revision_id=...)`/`task-tree revision`。总览 `archived`/`dormant` 仅提示，后者可认领；`source_update.stale=true` 先重读。
4. 优先复用已有分支与仍未完成的叶子。确实没有承载位置时再创建：
   - 用 `branch_add` 在主干或分支下建立长期主题；一次只建必要的层级。
   - 用 `leaf_add` 在分支下建立有边界的任务，标题必填，尽量补全 `brief` 与可检验的 `done_criteria`。内核也允许在主干直接建叶子，但为保持主干是共性底座，默认先建或选择合适分支，不要把一次性任务直接堆在主干。
   - 叶子来自某篇文档时，设置 `origin="document"` 并带上真实的 `document_id` 或 `doc_revision_id`，以及有则 `anchor`。不要编造来源。
5. 如果工具返回“未初始化/工作区不存在”，不要直接改数据库，也不要擅自初始化。请用户在工作区执行 `task-tree init <目录> --actor <标签>`，或明确请你初始化后再试。

## 2. 认领并保管凭证

1. `leaf_claim` 是开始执行的边界；认领前先确认目标是那个叶子，而不是整个分支。
2. 成功结果在 `data` 中给出 `claim_id`、`fence`、`expires_at`。记下这三个值，后续 `leaf_renew`、`output_add`、`leaf_release`、`leaf_finish` 必须带同一组 `claim_id` 与 `fence`。
3. 看 `meta.actor` 与 `meta.temporary_actor`；`temporary_actor=true` 表示本进程临时标签：需要人类辨认执行者时先告诉用户，不要说成持久身份。
4. `claim_id` 是协调凭证。不要发给其他 Agent 或会话，不写进文档、产出摘要、沉淀或最终汇报；只在自己的工作记忆或宿主私有草稿中保存。
5. 默认租期 1800 秒，可选范围 60–86400 秒。服务端**不会自动续租**；任务可能超租期时，到期前调用 `leaf_renew`。长命令前先评估租期。

## 3. 执行并记录产出

1. 用宿主自己的工具完成实际工作，遵守仓库规范、用户约束与权限边界。
2. 关键结论、文件位置、提交、测试证据或外部链接，用 `output_add` 记到当前叶子；`ref` 只写真实、可再次定位的引用，不写密钥或凭证。
3. 阶段成果一到就记录，不要只留到最后。`output_add` 不改变叶子状态；做完实际工作和验证前，不声称完成。
4. 其他会话可能正在改其他叶子或文档。做关键决定前重新读取相关节点；不要假定开工时看到的摘要仍然最新。
5. 写入超时后重试 `output_add` 或 `sediment_add`，使用同一个 `idempotency_key`：参数完全相同返回首次结果，不重复追加；参数不同得到 `IDEMPOTENCY_CONFLICT`，先查现有记录，别换键重写。

## 4. 把可复用结论沉淀回去

1. 能帮助后续任务的结论，用 `sediment_add` 记录到所属分支，必要时记录到主干。`target_node_id` 必须是未归档的分支或主干；`source_node_id` 是来源叶子或已升格的分支。
2. `source_output_id` 与 `source_doc_revision_id` 二选一，指向真实来源；`summary` 写边界清楚、可复用的结论，不复制整篇聊天记录。
3. 完成叶子不会自动更新分支摘要或主干文档。若需要改摘要/共性资料，先用 `doc_get` 读最新修订，再在获得用户授权后用 `doc_revise` 基于 `base_revision` 提交完整新修订；保留旧修订，不覆盖历史。
4. `role="summary"` 可以建在主干或分支上，每个节点只有一个摘要文档，后续用新修订更新；叶子不能创建摘要文档，只能使用 `role="material"`。
5. 未获授权时，只用 `sediment_add` 留下结论并告诉用户需要谁来决定摘要或主干是否更新。

## 5. 完成、升格或释放

- 满足完成标准且产出已记录后，用 `leaf_finish(outcome="done", closing_note=...)`。确实不做时用 `outcome="dropped"` 并说明原因。`closed_at` 取最新 `leaf.finished` 事件，重开或升格后为空；它是派生值，非永久关闭日。
- 暂时不继续但仍是未完成任务时用 `leaf_release`，叶子回到可认领的 `open` 状态；不要用 `done` 或 `dropped` 掩盖未完成工作。
- 未认领的叶子确有具体阻碍时可用 `leaf_block(reason=...)`；阻碍解除后若仍适合做，用 `leaf_reopen`。`leaf_reopen` 也可以把误标为完成/放弃且无有效认领的叶子重新打开。
- 持续主题在终态且无有效认领后用 `leaf_promote` 原地升格为分支；**单向不可逆**，叶子专属字段会被清空，需要时先另存。不要升格普通一次性任务。
- 长期主题用 `branch_archive` 隐藏整棵子树，`branch_restore` 恢复；不删除或改叶子状态。归档前确认子树内没有自己仍持有的有效认领；恢复只解除该分支自身，其余归档边界见 `references/recovery.md`。
- 向用户简洁汇报：叶子标题与 ID、最终状态、关键产出引用、已沉淀的结论、尚未解决的阻塞。不要声称分支“完成”。

## 6. 导出、审阅与恢复（仅按明确请求）

只经已安装的 `task-tree` CLI 或 Python 门面执行，**不是 MCP 工具**；仅在明确请求时操作，不擅自导出或外发。**JSON 是唯一可导入格式且含完整历史与活动认领凭证**，按敏感文件保管；Markdown 仅审阅、不能恢复且含内部资料。导入只接受全新/空工作区，不覆盖或合并；禁删协作者工作区或改库绕过。快照不是实时热备、同步或认证；限制见 `references/tools.md`。

## 7. 冲突与异常时先停写

MCP 结果以 `ok` 区分成功/失败，失败时看稳定的 `error.code`；`message`/`hint` 仅辅助，不解析文案，也不在未判断前重试写入。逐错误码动作与分页/截断恢复按需读 `references/recovery.md`；参数与返回结构见 [references/tools.md](references/tools.md)，恢复速查见 [references/recovery.md](references/recovery.md)。

- `CLAIM_EXPIRED`、`FENCE_STALE`、`INVALID_CLAIM`：**立即停止所有交付性写入**。不要用旧 `fence` 重试；重新读叶子，确认仍可认领且确实要继续时才重新 `leaf_claim` 获取新凭证。若已被接手，停止并如实报告。
- `REVISION_CONFLICT`、`NODE_REVISION_CONFLICT`：并发修改或版本过期。重新用 `doc_get` / `node_get` 读取最新文档或节点，审阅后用新的 `base_revision` / `revision` 提交，不盲重发旧内容。
- 其他错误（认领占用、状态不允许、幂等冲突、归档、存储忙碌、schema 过新等）先按 `references/recovery.md` 的对应决策处理；不要盲重试、直接改库或猜测写入成功。

## 边界

- 不直接写 `.task-tree/tree.db`，不伪造工具结果，不把 `claim_id` 当密码到处传播，也不声称提示词可替代内核的独占认领与 fencing。
- 不因为拿到叶子凭证就获得额外权限：用户与宿主没有授权的部署、推送、外部写入仍然不能做。
- 多个会话可以并行做不同叶子；不要悄悄改别人正在做的叶子来“帮忙”。
