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
- `INVALID_ARGUMENT`：修参数，不要靠重试解决。常见原因：缺少必填字段、超过长度、游标损坏或已绑定到另一查询范围、给了 `actor` 之类的未声明参数、`sediment_add` 没给或给了两个来源引用。若 `details.field` 是 `cursor`、`children_cursor`、`docs_cursor`、`outputs_cursor`、`sediments_cursor` 或对应 CLI `--*-cursor`，确认续页仍使用产生该游标的原查询、焦点/深度、节点/分节与归档、休眠选项；范围已改变或游标来自旧版时只能从头读取，不要重放或重建游标。`limit` 可调整，单值/多值状态或类型的等价规范化写法不会改变绑定范围。
- `NOT_FOUND`：对象或工作区不存在，或工作区尚未初始化。重读 ID/路径；未初始化时请用户运行 `task-tree init <workspace>`，不要直接建库或修改数据库。
- `ARCHIVED`：节点自身或祖先分支已归档。只读检查可按工具支持传 `include_archived=true`；写操作需要由维护者先 `branch_restore` 恢复对应分支。恢复只清除该分支自身的标记，不自动恢复祖先或后代。旧版服务没有归档工具时提示升级，不要手改数据库。
- `STORE_BUSY`：SQLite 暂时忙碌。短暂退避后重试同一操作；反复失败就报告，不要并发轰炸。
- `SCHEMA_TOO_NEW`：服务版本比工作区 schema 旧。停止写入，升级 task-tree；不要降级、删除或手改数据库。
- `INTERNAL_ERROR`：服务内部异常，已脱敏。最多重试一次；仍失败则报告服务日志，不假定写入成功。

## 拼接结果与上下文

- `tree_overview` 的 `truncated=true`：查看 `truncated_reasons`。`max_nodes` 时保留同焦点、深度、排序（`sort`/`--sort`）、归档与休眠选项并用 `next_cursor` 继续翻页；`max_depth` 时对相关分支用更大的 `max_depth` 或直接 `node_get`，扩大深度会改变视图，不要沿用旧游标。两种原因可能同时存在。节点级 `subtree_leaf_status_counts` 汇总整棵可见子树，不受深度、分页或截断影响；顶层 `leaf_status_counts` 仍只描述本次深度内可见节点，不能用它代替节点汇总；`v0.52` 的顶层 `scope_leaf_status_counts` 才汇总整棵所选范围（含焦点子树）且不受 `max_depth`、分页或 `leaf_statuses` 影响，CLI 分别显示 `Visible leaf status:` 与 `Scope leaf status:`。焦点模式 `max_depth=0` 只返回分支头，不是完整子树。需要核对人读总览的时间依据可用 `task-tree overview --show-activity`，它在每个实际返回节点标题下显示同一结果中 `last_activity_at` 对节点所在完整子树（含未显示及已归档后代）的既有活动汇总（无活动为 `none`），不重新查询或计算，也不筛选或重排节点；它不是仅节点自身更新时间，不代表有效认领、阻塞、可接手性或完成，默认不带选项及 `--json`/MCP/领域字段不变。`sort=recent` 只把同级兄弟按整棵子树最新活动排前面，不会扩大深度或改变计数；想回到稳定创建顺序用默认 `created` 并从头读取。`leaf_statuses`/`--leaf-status` 只保留整棵可见子树含至少一个所选状态叶的节点：不匹配的分支不会以空壳出现，顶层计数和截断反映筛选结果，节点汇总仍是未缩小的整棵可见子树。值不是空列表，逗号拼接无效；重复传精确值即可。续页重复规范化后的筛选（输入顺序/重复不影响），省略或改变会拒绝旧游标。
- `node_get` 的某个 section `truncated=true`：用该 section 自己的 `next_cursor` 与对应 `*_cursor` 参数继续读；保持同一节点与归档选项，可调整该节 limit。不要把一个 section 的游标用于另一个 section，也不要换节点后继续使用；这类错配会被拒绝，需对新视图从头分页。
- 拿到叶子 ID 但不知道所属分支或共享资料：看 `node_get` 顶层 `ancestors` 的根到父路径；每项 `summary_document` 是当前摘要文档元数据或 `null`，可用其 `id` 再 `doc_get`，但先看归档边界。祖先项的 `archived_at` 只标记其自身归档；目标归档时默认仍拒绝读取，需明确传 `include_archived=true`；不要用旧路径推断当前可见性。
- `search` 结果被分页：保留原查询词、类型、分支范围与归档选项，用返回的 `next_cursor` 继续；可改 `limit`。查询词最长 200 字符、默认每页 20 条。换查询、筛选或范围后旧游标被拒绝，须从该新视图第一页读取。片段不是完整正文，关键结论需再用 `node_get`/`doc_get` 核对。
- `leaf_list` 被分页：保持规范化后的状态、认领人、`unclaimed`（是否只筛当前无有效认领的叶）、`claimable`（是否只筛当前未归档且有效状态为 `open` 的叶；不认领、不预占、不续租，也不保证认领成功；非 `open` 叶即使无有效认领也不命中）、分支范围、标题查询的 NFKC→casefold→NFKC 最终折叠字符串、归档与排序（`sort`/`--sort`）选项，用 `next_cursor` 继续；可改 `limit`。`claimable` 的布尔值绑定游标：切换 true/false 须从头读取；旧版不含该绑定的队列游标会被拒绝，改用第一页或仅调整 `limit`/`include_details`。`include_details` 只投影当前页，不参与筛选、计数或游标绑定，可在续页切换后沿用同一 `next_cursor`。换筛选、排序或范围后旧游标被拒绝，须从头读取；`title_contains`/`--title-contains` 仅在叶自身标题中匹配连续子串（去首尾空白、单个非空行、1–500 字符且不含控制/行段分隔字符），仅最终折叠结果相同的查询写法等价（并非任意大小写都等价），但不分词、不折叠内部空白，也不搜父分支标题或 `brief`，换标题语义须从第一页重来。可用 `updated_since`/`updated_before`（CLI `--updated-since`/`--updated-before`）只看叶自身 `updated_at` 在 `[updated_since, updated_before)` 的记录：边界须为带显式 UTC 偏移或 `Z` 的 ISO 8601 时间，截断到毫秒并规范化为 UTC；任一边界可省略、相等为空、下界晚于上界拒绝，不检查认领到期、不汇总父分支活动、不改写时间。续 `leaf_list` 游标时还须保留这两个规范化边界（省略/`null` 等价；同一时刻不同偏移写法等价）；改边界须从第一页重读。同一只读 `leaf_list` 还可用 `closed_since`/`closed_before`（CLI `--closed-since`/`--closed-before`）筛选当前终态完成时间：边界是各自可省略的带显式 UTC 偏移或 `Z` 的 ISO 8601 时间，先截断到毫秒再规范化为 UTC；只有当前 `done`/`dropped` 且自身派生 `closed_at` 非空的叶参与 `[closed_since, closed_before)`，任一侧省略不限制该侧、相等为空、下界晚于上界拒绝。重开、升格、历史完成事件或旧库无当前完成记录的叶不能凭 `updated_at` 命中，不补写时间、不检查认领到期、不改写认领。续页时同时保留两个规范化边界（省略与 `null` 等价；同一时刻不同偏移等价），改值、换非等价边界或使用不含该绑定的旧游标须从第一页读取。它不改变 `include_details` 当前页投影、其他筛选或排序。终端 `task-tree leaves` 的人读输出在每个叶标题下显示 `  updated: <updated_at>`（值来自同一叶结果），终态叶随后仍显示可空 `closed:`；这只是展示，不改变筛选、排序、游标或只读语义。它只给队列摘要，认领前用 `node_get` 核对目标。`sort=updated` 按每个叶自身最近更新时间降序，不汇总子树活动，也不重算时间；`sort=updated_asc` 按每个叶自身 `updated_at` 升序、时间并列保留创建顺序，只是久未更新优先的浏览顺序，不筛选状态或有效认领，不判断阻塞或是否可接手，也不改写时间；`sort=title` 先应用全部 AND 过滤，再按叶自身标题经 NFKC→casefold→NFKC 折叠后的码点升序稳定排列，折叠等价并列保留创建顺序；它不是 locale、拼音或数字自然排序，不按分支层级分组，也不以父分支标题或 `brief` 参与排序，返回原文。`sort=parent_title` 则按每个匹配叶的直接父分支当前标题经同规则 NFKC→casefold→NFKC 折叠后的 Unicode 码点升序稳定分组，先应用全部既有 AND 筛选；同一父分支组内与不同父分支的并列折叠值都保留创建顺序，无单独尾组、不反转，不按叶标题或祖父等更高祖先标题、`brief` 或子树活动排序，不改写标题原文；换排序或旧游标须从头读取。想回到稳定创建顺序用默认 `created` 并从头读取。`sort=closed` 用于先看最近交付/放弃：只把当前终态叶按 `closed_at` 降序置前，没有该派生时间的项排后，并列与后一组保留创建顺序；不要拿 `updated_at` 代替或把已重开叶的历史完成当当前值。`closed_at` 是当前终态的派生完成事件时间：非终态或重开/升格后为 `null`，旧库未补写时也可为空，不要当永久关闭日期、`updated_at` 或写入依据；要看终态记录用最新 `node_get`。`sort=closed_asc` 用于先看最早完成：在全部既有筛选后，把当前终态且有派生 `closed_at` 的叶按完成时间升序置前，最早交付/放弃先；无该派生时间的项按创建顺序列后，同值与尾组均保留稳定创建顺序，不是反转 `closed`，也不拿 `updated_at` 或历史完成代替当前值。`branch_id` 必须是分支；归档分支默认返回 `ARCHIVED`，明确需要历史时传 `include_archived=true`。回答“这个任务属于哪个分支”可先用队列项的 `parent_title` 直接定位，它是同一读取快照的直接父分支当前标题，不是稳定 ID 或完整祖先路径；需要权威 ID、祖先层次或摘要时仍用 `node_get`。用 `task-tree show` 核对节点时，可选 `--show-updated` 只在人读的 `Revision:` 行后额外打印该节点自身已存储的 `Updated at: <updated_at>`，不取子树活动、来源更新或派生完成时间，不重新查询、重算或写回；不续租、不检查认领有效性，不改变各节分页、游标或归档；`--json` 忽略该选项且结果不变。
- 只想浏览当前已有有效认领（未释放且未到期）的叶，可运行只读 `leaf_list(claimed=True)` 或 `task-tree leaves --claimed`（MCP 同名工具）；默认或 `claimed=False` 只关闭筛选，不要求叶无认领，也不等同于 `unclaimed=true`。两者同时启用会被拒绝（`INVALID_ARGUMENT`、`details.field=claimed`）；启用后与状态、认领人、可认领和排序等条件 AND，在排序计数分页前生效，布尔值绑定游标。已释放、已到期、从未认领以及完成/丢弃释放认领的叶不命中；它不认领、不续租、不改租约或时钟、不返回凭据。
- 多会话协作可先运行只读 `leaf_list(sort="lease_expires_asc")`（CLI `--sort lease_expires_asc`）查看优先处理的当前有效认领：最早到期的排前，未认领、已释放或已到期的叶统一列后并按创建顺序稳定排列；这不会认领、续租、延长或释放租约，也不保证对端会在到期前完成，需要接手时仍按认领协议另行操作。
- 要查看当前由他人认领且租约即将到期的叶，可用只读 `leaf_list(lease_expires_before=...)`（CLI `--lease-expires-before`）：仅保留当前有效认领的到期时刻严格早于给定边界的叶，没有有效认领、凭证已释放或已到期以及恰在边界到期的不命中。它不认领、不续租、不修改租约；当前有效性沿用只读快照的当前时钟判断，不调时或写回时钟。规范化后的上界绑定游标，改变边界或复用旧游标须从头分页。
- 列表按创建/记录顺序返回稳定页；游标是不透明的，不要手改、跨查询/节点/分节复用或自行构造。旧版或不匹配的游标返回 `INVALID_ARGUMENT` 不是数据丢失，也不代表数据库损坏。文档修订与事件时间线改用显式修订号/序号边界与方向，末页游标为空时仍保存实际读到的最高编号作检查点。
- 完整精确正文由 `doc_get` 提供；大文档可用 `doc_find`（CLI `find`）不区分大小写地定位匹配行，`next_start_line` 只是下一检索起点，跨修订遍历须固定返回的同一修订号并保留查询、文档与归档选项；`omitted_matches` 只统计本次起点之后未返回的匹配行。`doc_find` 可选 `context_lines`（CLI `--context`，0–5，默认 0）只在命中行前/后各取至多 N 行的规范化有界片段，独立窗口可重复但不增加匹配、不改变计数或续页起点，也不替代精确相邻行。`doc_excerpt`（CLI `excerpt`）则按逻辑行读有界正文窗口，沿 `next_start_line` 续到 `has_more=false`，自行保留文档 ID、修订号与归档选项；`omitted_lines` 是窗口外总行数。窗口与匹配片段都省去文档末尾换行，不能回写精确原文；空文档从 1 查询得到空结果，非空文档起点越界是 `INVALID_ARGUMENT`。不要猜行号或根据标题、哈希与摘要编造正文。`doc_outline`（CLI `outline`）只读列出起点后的 Markdown ATX 标题与单行 Setext 标题（下划线行取文本行、1/2 级；至多 200 字符单行标题）；可选 `min_level`/`max_level`（CLI `--min-level`/`--max-level`，1–6，默认 1/6，且 min 不大于 max）先按标题级别闭区间筛选再计数分页，响应回显规范化范围。每项另有 `parent_line_no`，为整篇完整结构上最近先前更低级标题的源行（无则 `null`），筛选隐藏父、起点与分页都不改变。`section_end_line` 仍是整篇完整标题计算的章节闭区间末行（至下一同级或更高级标题前一行，无则最后逻辑行；含子节，级别筛选、起点与分页都不截断）。按 `start_line`/`next_start_line` 续读时保留同一修订号、两个级别边界与归档选项；它是轻量结构预览，跳过围栏/缩进代码与引用，不专门解析多行 Setext、列表项或 HTML，不替代正文。
- 产出与沉淀列表/搜索只显示有界摘要；需要全文时按 ID 用 `output_get`/`sediment_get`（CLI `output`/`sediment`），不要逐叶翻查或据截断片段推断。归档默认隐藏；产出按所属叶子判断，沉淀只看目标分支，来源归档或升格不隐藏已沉淀结论。恢复时先读目标，不要为取回来源正文而放宽归档门禁或创建重复记录。
- `tree_overview` 的 `dormant=true` 只是子树最近 30 天（可配置）没有活动的展示提示，不影响状态与认领；`source_update.stale=true` 只是来源已更新，不代表叶子无效或被改写。

## 汇报检查

恢复或接手时，汇报中说明：哪个叶子、发生了什么冲突（例如租约过期/已被接手/文档已更新）、你是否已停止写入、是否取得新凭证、哪些产出已确认写入、还有什么未完成。不要把 `claim_id` 写进汇报或共享文档。
