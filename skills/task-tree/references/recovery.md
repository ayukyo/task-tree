# 冲突与恢复速查

原则：**先停写、重读事实、再决定是否重试。** 工具返回的 `error.code` 是稳定契约；`message` 与 `hint` 只是辅助。不要盲目用同一组参数重放写操作。

## 认领类

| 错误码 | 含义 | 正确动作 |
| --- | --- | --- |
| `CLAIM_HELD` | 叶子已有未过期的有效认领，`details` 可能含 `held_by`、`expires_at`。 | 不抢、不循环重试。改认领其他叶子或做不冲突的只读工作；需要接手时先与当前持有者/用户确认。 |
| `NOT_CLAIMABLE` | 目标不是可认领的 `open` 叶子：可能已阻塞、进行中、完成、放弃、升格或归档。 | `node_get` 重读状态；只有确实应重开时才按状态机处理，不要绕过。 |
| `CLAIM_EXPIRED` | 租约到期，尚未被其他人重新认领。`renew` 也会返回此错误。 | 停止交付性写入。若仍要继续，重新 `leaf_claim` 取得新的 `claim_id` 与新 `fence`；旧凭证作废。 |
| `FENCE_STALE` | 凭证已被更新的认领或生命周期变化取代。 | 立即停止写；重新 `node_get` 与 `tree_overview`。若叶子已被他人持有或已终态，不重试旧操作。 |
| `INVALID_CLAIM` | 凭证不匹配：可能是 `claim_id` 抄错、`fence` 不是当前值，或别的 actor 的凭证。 | 不要猜测或共享凭证；核对本地保存的是否属于当前 `leaf_id` 与当前会话。无法确认时视为失去认领并重读。 |
| `HAS_ACTIVE_CLAIM` | 对仍被有效认领的叶子执行 `leaf_promote`、`leaf_block`，或对子树内仍有有效认领的分支执行 `branch_archive`。 | 先由当前持有者释放或完成；不要替别人释放，也不要绕过归档检查。 |

有效凭证只在一次认领期间使用。换新认领后，`fence` 会变化，旧值不可再用于任何写入。

## 租约与长任务

- `leaf_claim`/`leaf_renew` 返回的 `expires_at` 是 UTC 时间；不要假设服务器会自动替你续租。
- 为长任务设置合适租期，并在剩余时间不足前 `leaf_renew`。续租成功会更新到期时间；失败按上表处理。
- 超过租期后，其他人可以合法接手。你必须停止交付性写入，不能用旧的 `claim_id`/`fence` 继续“补写”。
- 接手方拿到的是新的 `fence`。旧执行者的任何延迟写入都必须失败；不要把这种失败当作暂时网络抖动重试。

## 文档与节点并发

| 错误码 | 含义 | 正确动作 |
| --- | --- | --- |
| `REVISION_CONFLICT` | `doc_revise` 的 `base_revision` 不是最新，或新标题/正文与当前修订完全相同，或在不允许的情况下重复创建摘要文档。 | 用 `doc_get` 读最新修订，人工/语义审阅差异后生成完整新标题与正文，带最新 `base_revision` 重新提交；不要盲目重发旧内容。若只是无变化，无需修订。 |
| `NODE_REVISION_CONFLICT` | `leaf_edit` 的 `revision` 已过期。 | 用 `node_get` 重读节点及 `revision`，确认要保留的当前字段和你的修改不冲突，再重新编辑。 |
| `REVISION_CONFLICT`（`doc_create` summary） | 该主干/分支已有摘要文档。 | 找到已有摘要的 `document_id`，`doc_get` 读它的最新修订，再用 `doc_revise`；不要另建第二个摘要。 |
| `IDEMPOTENCY_CONFLICT` | 同一 actor 在 `output_add`/`sediment_add` 中用同一幂等键提交了不同请求（不同叶子、内容或来源），或同一次重试的参数已经变化。 | 读取已有产出/沉淀确认首次结果；不要更改记录或换键重复制造同一份数据。确需新增不同结果时使用新键并说明区别。 |

并发原则：追加子节点、产出、沉淀通常不冲突；不要删除或覆盖他人的历史。修改文档与叶子元数据时只提交你真正读过并审阅过的最新版本。

## 状态与参数

- `INVALID_STATE`：当前状态不允许此动作。`node_get` 重读；例如只有未认领的 `open` 叶子能阻塞，活动认领必须先释放或完成。
- `INVALID_NODE_KIND`：节点类型不对。例如认领只能用于叶子，摘要文档只能用于主干或分支，沉淀只能落到主干或分支。
- `INVALID_ARGUMENT`：修参数，不要靠重试解决。常见原因：缺少必填字段、超过长度、游标损坏、给了 `actor` 之类的未声明参数、`sediment_add` 没给或给了两个来源引用。
- `NOT_FOUND`：对象或工作区不存在，或工作区尚未初始化。重读 ID/路径；未初始化时请用户运行 `task-tree init <workspace>`，不要直接建库或修改数据库。
- `ARCHIVED`：节点自身或祖先分支已归档。只读检查可按工具支持传 `include_archived=true`；写操作需要由维护者先 `branch_restore` 恢复对应分支。恢复只清除该分支自身的标记，不自动恢复祖先或后代。旧版服务没有归档工具时提示升级，不要手改数据库。
- `STORE_BUSY`：SQLite 暂时忙碌。短暂退避后重试同一操作；反复失败就报告，不要并发轰炸。
- `SCHEMA_TOO_NEW`：服务版本比工作区 schema 旧。停止写入，升级 task-tree；不要降级、删除或手改数据库。
- `INTERNAL_ERROR`：服务内部异常，已脱敏。最多重试一次；仍失败则报告服务日志，不假定写入成功。

## 拼接结果与上下文

- `tree_overview` 的 `truncated=true`：查看 `truncated_reasons`。`max_nodes` 时用 `next_cursor` 继续翻页；`max_depth` 时对相关分支用更大的 `max_depth` 或直接 `node_get`。两种原因可能同时存在。
- `node_get` 的某个 section `truncated=true`：用该 section 自己的 `next_cursor` 与对应 `*_cursor` 参数继续读；不要把一个 section 的游标用于另一个 section。
- `search` 结果被分页：用返回的 `next_cursor` 继续；查询词最长 200 字符、默认每页 20 条。片段不是完整正文，关键结论需再用 `node_get`/`doc_get` 核对。
- `leaf_list` 被分页：保持相同过滤条件并用 `next_cursor` 继续；它只给队列摘要，认领前用 `node_get` 核对目标。`branch_id` 必须是分支；归档分支默认返回 `ARCHIVED`，明确需要历史时传 `include_archived=true`。
- 列表按创建/记录顺序返回稳定页；游标是不透明的，不要手改或自行构造。
- 文档正文只在 `doc_get`；不要根据 `node_get` 中的标题、哈希或摘要猜测正文。
- `tree_overview` 的 `dormant=true` 只是子树最近 30 天（可配置）没有活动的展示提示，不影响状态与认领；`source_update.stale=true` 只是来源已更新，不代表叶子无效或被改写。

## 汇报检查

恢复或接手时，汇报中说明：哪个叶子、发生了什么冲突（例如租约过期/已被接手/文档已更新）、你是否已停止写入、是否取得新凭证、哪些产出已确认写入、还有什么未完成。不要把 `claim_id` 写进汇报或共享文档。
