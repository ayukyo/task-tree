---
name: task-tree
description: 在 task-tree 任务树上协作推进长期项目：先读主干与分支资料，认领一个叶子任务，执行并记录产出，把可复用结论沉淀回分支或主干，再完成或释放。用户提到“任务树”、长期项目资料、多 Agent/多会话分工、认领叶子或沉淀结论，工作区已有 .task-tree/tree.db，或当前任务来自 task-tree 时使用。Use when coordinating project work on a task tree, claiming leaves, recording outputs, or sedimenting knowledge across agents or sessions.
---

# task-tree 协作流程

## 何时使用

- 用户明确要求用 task-tree、任务树，或当前工作区已有 `.task-tree/tree.db`，或任务要求在多个会话间分工与沉淀知识时使用。
- 只是普通一次性问答，或用户没有要求、工作区也没有任务树时，不强行使用。
- 这是独立的通用协作流程，不依赖 ICODE、工单、Git 或 PR。代码仓只是执行任务的地方，任务树不授权你访问其他系统。

## 树的含义

- **主干 trunk**：项目共性底座——背景、术语、规范、架构与共享资料，持续修订。
- **分支 branch**：持续存在的主题或职责域，可以继续分叉；分支没有“完成”状态，也不代表 Git 分支。
- **叶子 leaf**：一个有边界、可认领、可完成或放弃的小任务。
- **沉淀 sediment**：把叶子产出或文档修订中的可复用结论，连同来源记录到分支或主干；它不是代码合并，也不等于修改文档。

## 1. 先读树，再行动

1. 先读 `tree_overview` 骨架；更多节点传 `next_cursor`，截断页不是全树。用 `active_claim`（仅 `actor`/`expires_at`）看占用。按状态（可多选）、认领人或分支筛叶子用 `leaf_list`（默认略归档、不含凭据），不要逐叶读取；认领前用 `node_get` 核对目标。无 MCP 时用 `task-tree overview`、`task-tree leaves`、`task-tree show`、`task-tree doc`、`task-tree revisions` 与 `task-tree history` 只读查看（见 `references/tools.md`）。
2. 检索用 `search`（CLI `task-tree search`）查节点、文档、产出、沉淀摘要；分页用 `next_cursor`。默认隐藏归档，历史设 `include_archived=true`；`types`/`--type` 与 `branch_id`/`--branch`（subtree；归档分支需显式包含）先过滤再分页。
3. 用 `node_get` 阅读相关分支与叶子的元数据，再按需用 `doc_get` 读取主干资料、分支资料或摘要全文。`node_get` 不含文档正文。总览中的 `archived` 与 `dormant` 仅是提示：`dormant` 表示子树长期没有活动，不是禁止认领的状态。文档来源叶子的 `source_update.stale=true` 表示来源已有更新，重新阅读原文档后再判断任务是否需要调整；不要自动改叶子来源。
4. 优先复用已有分支与仍未完成的叶子。确实没有承载位置时再创建：
   - 用 `branch_add` 在主干或分支下建立长期主题；一次只建必要的层级。
   - 用 `leaf_add` 在分支下建立有边界的任务，标题必填，尽量补全 `brief` 与可检验的 `done_criteria`。内核也允许在主干直接建叶子，但为保持主干是共性底座，默认先建或选择合适分支，不要把一次性任务直接堆在主干。
   - 叶子来自某篇文档时，设置 `origin="document"` 并带上真实的 `document_id` 或 `doc_revision_id`，以及有则 `anchor`。不要编造来源。
5. 如果工具返回“未初始化/工作区不存在”，不要直接改数据库，也不要擅自初始化。请用户在工作区执行 `task-tree init <目录> --actor <标签>`，或明确请你初始化后再试。

## 2. 认领并保管凭证

1. `leaf_claim` 是开始执行的边界；认领前先确认目标是那个叶子，而不是整个分支。
2. 成功结果在 `data` 中给出 `claim_id`、`fence`、`expires_at`。记下这三个值，后续 `leaf_renew`、`output_add`、`leaf_release`、`leaf_finish` 必须带同一组 `claim_id` 与 `fence`。
3. 看 `meta.actor` 与 `meta.temporary_actor`。若 `temporary_actor` 为 `true`，这是本进程的临时标签：需要人类辨认执行者时先告诉用户，不要把它说成持久身份。
4. `claim_id` 是协调凭证。不要发给其他 Agent 或会话，不写进文档、产出摘要、沉淀或最终汇报；只在自己的工作记忆或宿主私有草稿中保存。
5. 默认租期 1800 秒，可在 60–86400 范围内选择。服务端**不会自动续租**；任务可能超过租期时，在到期前调用 `leaf_renew`。长命令执行前先评估剩余租期。

## 3. 执行并记录产出

1. 用宿主自己的工具完成实际工作，遵守仓库规范、用户约束与权限边界。
2. 关键结论、文件位置、提交、测试证据或外部链接，用 `output_add` 记到当前叶子；`ref` 只写真实、可再次定位的引用，不写密钥或凭证。
3. 阶段成果一到就记录，不要只留到最后。`output_add` 不改变叶子状态；做完实际工作和验证前，不声称完成。
4. 其他会话可能正在改其他叶子或文档。做关键决定前重新读取相关节点；不要假定开工时看到的摘要仍然最新。
5. 写入超时后重试 `output_add` 或 `sediment_add` 时使用同一个 `idempotency_key`：参数完全相同会返回首次结果，不重复追加；参数不同会得到 `IDEMPOTENCY_CONFLICT`，先查现有记录，不要换键盲目重写。

## 4. 把可复用结论沉淀回去

1. 能帮助后续任务的结论，用 `sediment_add` 记录到所属分支，必要时记录到主干。`target_node_id` 必须是未归档的分支或主干；`source_node_id` 是来源叶子或已升格的分支。
2. `source_output_id` 与 `source_doc_revision_id` 二选一，指向真实来源；`summary` 写边界清楚、可复用的结论，不复制整篇聊天记录。
3. 完成叶子不会自动更新分支摘要或主干文档。若需要改摘要/共性资料，先用 `doc_get` 读最新修订，再在获得用户或资料维护者授权后用 `doc_revise` 基于 `base_revision` 提交完整新修订；保留旧修订，不覆盖历史。
4. `role="summary"` 可以建在主干或分支上，每个节点只有一个摘要文档，后续用新修订更新；叶子不能创建摘要文档，只能使用 `role="material"`。
5. 未获授权时，只用 `sediment_add` 留下结论并告诉用户需要谁来决定摘要或主干是否更新。

## 5. 完成、升格或释放

- 满足完成标准且产出已记录后，用 `leaf_finish(outcome="done", closing_note=...)`。确实不做时用 `outcome="dropped"` 并说明原因。
- 暂时不继续但仍是未完成任务时用 `leaf_release`，叶子回到可认领的 `open` 状态；不要用 `done` 或 `dropped` 掩盖未完成工作。
- 未认领的叶子确有具体阻碍时可用 `leaf_block(reason=...)`；阻碍解除后若仍适合做，用 `leaf_reopen`。`leaf_reopen` 也可以把误标为完成/放弃且无有效认领的叶子重新打开。
- 叶子工作变成持续主题时，在终态且无有效认领后用 `leaf_promote` 原地升格为分支。升格**单向不可逆**：无降级工具；历史事件及文档/产出/沉淀保留，但完成标准与来源关联等叶子专属字段被清空，需要时先另存。不要升格普通一次性任务。
- 不再关注的长期主题用 `branch_archive` 隐藏整棵子树，不删除也不改变叶子状态；恢复用 `branch_restore`。归档前确认子树内没有自己仍持有的有效认领。恢复只解除该分支自身的归档，不自动恢复祖先或后代；附属子树仍被归档时按 `ARCHIVED` 处理。对已归档或已恢复的目标重复调用不会产生新写入。
- 向用户简洁汇报：叶子标题与 ID、最终状态、关键产出引用、已沉淀的结论、尚未解决的阻塞。不要声称分支“完成”。

## 6. 导出、审阅与恢复（仅按明确请求）

1. 导出/导入只通过已安装的 `task-tree` CLI 或 Python 门面执行，**不是 MCP 工具**。仅在明确要求分享/归档/恢复时操作；别因“备份习惯”擅自导出到仓库或外发。
2. `task-tree export <workspace> -o tree.json` 生成可携带 JSON；`--format markdown` 只生成供人阅读的审阅稿。JSON 才是唯一可导入格式，Markdown 不能恢复。
3. `task-tree import <snapshot.json> <new-workspace> --actor <标签>` 只能恢复到尚无任务树的全新/空目标；内核拒绝覆盖已有工作区，也不做局部合并。不要先删掉协作者的工作区再“恢复”，也不要直接改数据库来绕过。
4. **JSON 快照含完整历史与活动认领凭证**（包括 `claim_id`、fence、幂等记录）。把它当敏感文件保管，不贴进聊天、日志、文档或公开仓库；Markdown 已省略这些凭证，但内容仍可能含项目内部资料。
5. 导出是某个时点的一致性快照，不是实时热备份、跨机同步或身份认证。恢复后原租约时间戳与证书仍按原值保留，只有仍有效且属于你的认领才能继续使用；接手他人叶子前仍按正常流程重新读树和认领。

## 7. 冲突与异常时先停写

MCP 成功返回 `{"ok": true, "data": ..., "meta": ...}`；失败返回 `{"ok": false, "error": {"code": ..., "message": ..., "hint": ..., "details": ...}, "meta": ...}`，并根据错误码决策，不要解析报错文案。

- `CLAIM_HELD`：别人正在做。不要抢；改做另一个叶子，或稍后重新读树再决定。
- `NOT_CLAIMABLE` / `INVALID_STATE`：重新 `node_get` 看状态；需要重新打开时只按规定操作，不要绕过。
- `CLAIM_EXPIRED`、`FENCE_STALE`、`INVALID_CLAIM`：**立即停止所有交付性写入**。不要用旧 `fence` 重试 `output_add`、`renew` 或 `finish`。重新读叶子；只有确认它仍可认领且你确实要继续时才重新 `leaf_claim`，拿到新凭证。若已被接手，停止并如实报告。
- `REVISION_CONFLICT`：文档被并发修改。重新 `doc_get` 最新修订，审阅差异后生成基于新 `base_revision` 的新修订，不盲目重试旧内容。
- `NODE_REVISION_CONFLICT`：重新 `node_get` 读取节点的 `revision` 与当前值，再决定是否重新 `leaf_edit`。
- `STORE_BUSY`：数据库短暂忙碌，可有限退避重试同一操作；仍失败就报告，不循环轰炸。
- `IDEMPOTENCY_CONFLICT`：同一 actor 用同一个幂等键提交了不同请求（例如不同产出内容、叶子或来源）。重新读取已有产出/沉淀确认结果，不要覆盖历史。
- `ARCHIVED`：读写目标位于已归档子树。只读检查可按工具支持传 `include_archived=true`；写操作需由维护者先恢复相应分支；旧版服务没有归档恢复工具时提示升级，不要直接改数据库。
- `SCHEMA_TOO_NEW`：工作区数据库比当前服务新。不要降级或编辑数据库；请用户使用匹配的新版 task-tree。
- `INVALID_ARGUMENT`：修正参数后重试；不要在工具参数里传 `actor`，身份由服务端配置。
- `INTERNAL_ERROR`：最多重试一次；仍失败则停止并报告服务日志。不要猜测写入成功。
- 返回中出现 `truncated: true` 或 `next_cursor`：只根据已读页做判断；需要完整集合时继续翻页，不能默认还有更多或没有更多。

更完整的参数表见 [references/tools.md](references/tools.md)，逐步恢复决策见 [references/recovery.md](references/recovery.md)。

## 边界

- 不直接写 `.task-tree/tree.db`，不伪造工具结果，不把 `claim_id` 当密码到处传播，也不声称提示词能替代内核的独占认领与 fencing。
- 不因为拿到叶子凭证就获得额外权限：用户与宿主没有授权的部署、推送、外部写入仍然不能做。
- 多个会话可以并行做不同叶子；不要悄悄改别人正在做的叶子来“帮忙”。
