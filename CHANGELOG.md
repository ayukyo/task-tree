# 变更记录

本项目遵循 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/) 的组织方式；版本号遵循语义化版本。当前项目以 Git 标签发布，尚未发布到 PyPI 等包索引；`0.1.0rc1` 是未单独发布的候选版本。

## [0.75.0] - 2027-01-02

### Added

- **叶子队列最新创建优先排序。** 只读 `TaskTree.leaf_list`、CLI `leaves --sort` 与 MCP `leaf_list` 的 `sort` 新增 `created_desc`：先按既有条件 AND 筛选，再把匹配叶按其自身存储的 `created_at` 降序排列，最新创建的叶先；相等创建时间保持稳定创建正序而非反转并列，不按 `updated_at`、完成时间或子树活动代替。默认 `created` 仍按创建顺序从旧到新，其他排序、筛选、字段、匹配集计数、分页与投影不变。排序值绑定续页游标；它不改写任何时间、认领租约或写路径，仍只读、**29 个 MCP 工具**、schema v3，无新表、迁移、事件或写入。
- 领域、CLI、MCP 回归覆盖降序且相等创建时间保留正序、筛选与计数分页、归档、其他排序和游标绑定、真实生命周期及只读；同步入口说明、技能参考与发布文档。
- 本地验证、发布制品与真实树回填事实见 [v0.75.0 发布验证记录](evidence/v0.75.0-release-verification.md)。

## [0.74.0] - 2027-01-02

### Added

- **叶子队列创建时间半开窗筛选。** 只读 `TaskTree.leaf_list`、CLI `leaves` 与 MCP `leaf_list` 新增可选 `created_since` / `created_before`（CLI `--created-since` / `--created-before`），按叶节点存储的 `created_at` 以半开窗 `created_since <= created_at < created_before` 筛选；任一侧可省略，相等为空，下界晚于上界拒绝。边界须为带显式 UTC 偏移或 `Z` 的 ISO 8601 并截断至毫秒、规范化为 UTC，`filters` 回显 UTC 或 `null`，规范化边界绑定游标；与其他筛选为 AND，先筛选后计数分页，可与既有排序、投影组合。它不改写创建、更新或完成时间，不汇总父分支活动，也不读取或改变认领租约。仍只读、**29 个 MCP 工具**、schema v3，无新表、迁移、事件或写入。
- 领域、CLI、MCP 回归覆盖半开边界、偏移时间与毫秒规范化、等值空窗、倒置/非法边界、组合筛选、稳定排序、分页与游标绑定、真实终态生命周期和逐表只读；同步祖先路径、技能契约与发布文档。
- 本地验证、发布制品与真实树回填事实见 [v0.74.0 发布验证记录](evidence/v0.74.0-release-verification.md)。

## [0.73.1] - 2027-01-01

### Fixed

- **`leaves --include-ancestor-path` 帮助与当前终端输出一致。** 帮助文本明确：启用投影时，每个返回叶的人读 `path:` 行为从根主干到直接父分支的 UTF-8 JSON 字符串数组，列出各分支当前标题，并提示需要结构化数据时使用 `--json`。仅同步帮助文案并新增真实 CLI `--help` 回归；输出格式、领域、`--json`、MCP、参数、筛选、排序、计数、分页、游标、只读边界与写入不变，仍为 29 个 MCP 工具、schema v3。
- 验证见 [v0.73.1 发布验证记录](evidence/v0.73.1-release-verification.md)。

## [0.73.0] - 2026-12-31

### Changed

- **终端祖先分支路径人读改为 JSON 字符串数组。** CLI `leaves --include-ancestor-path` 的人读 `path:` 行改以 UTF-8 JSON 字符串数组展示祖先分支当前标题，如 `path: ["根项目", "Top / 顶层"]`；编码保留原文，转义引号、反斜杠与控制字符，不转义非 ASCII。标题自身含斜杠或引号不再改变可解析的标题段数。该改动只影响启用投影时的人读文本行，不改变领域 `leaf_list` 的 `ancestor_path`、JSON 输出、MCP、参数、筛选、排序、计数、分页、游标、只读性或任何写路径；依赖旧 ` / ` 人读拼接的脚本应改用 `--json` 或解码 `path:` 后的 JSON 数组。仍只读、29 个 MCP 工具、schema v3，无新表、迁移、事件或写入。
- 验证见 [v0.73.0 发布验证记录](evidence/v0.73.0-release-verification.md)。

## [0.72.0] - 2026-12-31

### Added

- **叶子工作队列按需返回当前页祖先分支路径。** 只读 `TaskTree.leaf_list`、CLI `leaves --include-ancestor-path` 与 MCP `leaf_list` 新增可选布尔值 `include_ancestor_path`，默认 `false`。为 `true` 时仅为当前页每项增加 `ancestor_path`：同一只读快照中从根主干到直接父分支的 `{"id", "title"}` 有序数组，按分支当前标题由根向叶排列，不含叶自身，不内联 `brief`、完成标准或文档。它是筛选、排序、计数与分页之后的返回投影，不是筛选或游标选项；不改变匹配、顺序、状态计数、预算、归档可见性或其他字段，同一续读切换该开关仍使用原游标。领域严格校验布尔值，CLI 人读仅在启用时于 `branch:` 后显示 `path:`，JSON 与 MCP 原样透传。仍只读、29 个 MCP 工具、schema v3，无新表、迁移、事件或写入。
- 验证见 [v0.72.0 发布验证记录](evidence/v0.72.0-release-verification.md)。

### Documentation

- 补齐上一版发布时遗漏的 v0.71.0 需求章节，并在本版新增祖先路径契约。

## [0.71.0] - 2026-12-30

### Added

- **叶子工作队列返回存储创建时间。** 只读 `TaskTree.leaf_list`、CLI `leaves` 与 MCP `leaf_list` 的每个叶条目新增 `created_at`，返回该叶节点存储的创建时间（UTC 毫秒 `Z` 文本），默认及 `include_details` 均返回；编辑、认领、续租、完成、阻塞和重开不改写它，它与可变的 `updated_at`、终态派生的 `closed_at` 独立。不新增筛选或排序，不改其他字段、状态计数、分页预算或写入；CLI 人读在 `branch:` 后显示 `created:`，JSON/MCP 原样透传。仍只读、29 个 MCP 工具、schema v3，无新表、迁移、事件或写入。
- 验证见 [v0.71.0 发布验证记录](evidence/v0.71.0-release-verification.md)。

## [0.70.0] - 2026-12-29

### Added

- 只读叶子工作队列新增直接父分支当前标题片段筛选：领域 `TaskTree.leaf_list`、CLI `leaves --parent-title-contains TEXT` 与 MCP `leaf_list` 的 `parent_title_contains`；复用 NFKC→casefold→NFKC 折叠后的连续子串匹配，只匹配直接父分支当前标题，与叶自身标题、祖父或更高祖先、`brief` 与子树活动无关。参数与其他筛选 AND，先过滤再排序、计数、分页，响应回显去首尾空白后的原输入并绑定游标；不裁剪或改写标题，不改变其他排序、字段、分页预算、当前页详情投影或写入，仍只读、29 个 MCP 工具、schema v3。

## [0.69.0] - 2026-12-29

### Added

- **叶子工作队列按直接父分支当前标题分组排序。** 只读 `leaf_list`、CLI `leaves`（`--sort parent_title`）与 MCP `leaf_list` 的 `sort` 新增 `parent_title`。先应用全部既有 AND 筛选，再把每个匹配叶的直接父分支当前标题按与叶标题排序相同的 NFKC→casefold→NFKC 折叠，并按 Unicode 码点升序稳定分组。不按叶自身标题排序，不使用祖父或更高祖先标题、`brief` 或子树活动，不裁剪标题，不使用 locale、拼音或数字自然排序。直接父分支折叠值相同的叶同组并保留创建顺序；不同直接父分支的折叠值并列也同组稳定保序，无单独尾组、不反转。返回的 `parent_title` 仍是原文，不写回或重命名父分支。排序在全部筛选之后、状态计数与分页之前完成，其他排序、筛选、字段、分页预算、`include_details` 投影或写入不变；仍只读、29 个 MCP 工具、schema v3。
- 验证见 [v0.69.0 发布验证记录](evidence/v0.69.0-release-verification.md)。

## [0.68.0] - 2026-12-28

### Added

- **叶子工作队列筛选当前有有效认领的叶。** 只读 `leaf_list`、CLI `leaves`（`--claimed`）与 MCP `leaf_list` 增加可选布尔值 `claimed`，默认 `false`。为 `true` 时仅保留本次只读快照中当前有有效认领的叶：认领未释放且 `expires_at` 晚于快照当前时刻；从未认领、已释放、已到期以及已完成或丢弃后释放认领的叶不命中。`false` 或省略关闭该筛选，不要求叶没有有效认领，也不等价于 `unclaimed=true`。`claimed=true` 与 `unclaimed=true` 互斥，返回 `INVALID_ARGUMENT` 且 `details.field=claimed`；与其他筛选项按 AND 组合、在排序计数分页前生效，布尔值绑定续页游标。响应始终回显 `filters.claimed`，CLI 仅启用时显示 `claimed=true`。它不认领、续租、释放、修改租约或写回时钟，不返回认领凭据，不改字段、计数、分页预算、详情投影或写入，仍为只读、29 个 MCP 工具、schema v3。
- 验证见 [v0.68.0 发布验证记录](evidence/v0.68.0-release-verification.md)。

## [0.67.0] - 2026-12-28

### Added

- **叶子工作队列按当前有效认领最早到期优先排序。** 只读 `leaf_list`、CLI `leaves`（`--sort lease_expires_asc`）与 MCP `leaf_list` 的 `sort` 新增 `lease_expires_asc`。先应用全部既有筛选，再把当前有有效认领的叶按该认领的 `expires_at` 升序置前，最早到期先；从未认领、已释放或已到期的叶没有当前有效认领，统一列后并保留创建顺序。到期相同的叶保留创建顺序，不反转尾组；当前有效性沿用只读快照的当前时钟判断。它只读已有认领，不认领、不续租、不释放、不修改租约、不另行调时、刷新或写回时钟或租约，也不保证对端在到期前完成。不改变既有筛选、字段、计数、分页预算、`include_details` 投影或写入，仍为只读、29 个 MCP 工具、schema v3。
- 验证见 [v0.67.0 发布验证记录](evidence/v0.67.0-release-verification.md)。

## [0.66.0] - 2026-12-27

### Added

- **按当前有效认领租约到期上界筛选叶子。** 只读 `leaf_list`、CLI `leaves`（`--lease-expires-before`）与 MCP `leaf_list` 增加可选 `lease_expires_before`。值为带显式 UTC 偏移或 `Z` 的 ISO 8601 时间，先截断到毫秒再规范化为 UTC；仅保留当前有效认领的到期时刻严格早于该边界的叶，等于边界不命中，从未认领、活动凭证已释放或租约已到期的叶不命中。省略或 `null` 不筛选；筛选与既有条件按 AND 组合、在排序分页和状态计数前生效，规范化上界绑定游标。它不认领、续租、释放或修改租约；当前有效性沿用只读快照的当前时钟判断，不调时、不写时钟或租约。不改变既有字段、排序或写入，仍为只读、29 个 MCP 工具、schema v3。
- 验证见 [v0.66.0 发布验证记录](evidence/v0.66.0-release-verification.md)。

## [0.65.0] - 2026-12-26

### Added

- **叶子工作队列最早完成优先排序。** 只读 `leaf_list`、CLI `leaves` 与 MCP `leaf_list` 的 `sort` 新增 `closed_asc`。全部既有筛选按 AND 应用后，当前有效状态为 `done`/`dropped` 且叶自身派生 `closed_at` 非空的记录按该完成时间升序置前，最早完成先；无派生完成时间的记录按原创建顺序列后。同值与尾组都保留稳定创建顺序；这是独立排序模式，不是反转 `closed`。不改变 `closed`、`created`、`updated`、`updated_asc`、`title`、筛选、状态计数、分页预算、`include_details` 投影或写入，仍为只读、29 个 MCP 工具、schema v3。
- 验证见 [v0.65.0 发布验证记录](evidence/v0.65.0-release-verification.md)。

## [0.64.0] - 2026-12-26

### Added

- 为只读叶工作队列 `leaf_list`、CLI `leaves` 与 MCP `leaf_list` 增加当前终态完成时间窗 `closed_since` / `closed_before`（CLI `--closed-since` / `--closed-before`）。半开窗只看当前 `done`/`dropped` 叶自身派生 `closed_at`，仅历史完成、重开或升格的叶不命中；筛选在排序分页前与其他条件 AND，规范化边界绑定游标，不改变时间、认领、详情投影或其他查询行为。
- 验证见 [v0.64.0 发布验证记录](evidence/v0.64.0-release-verification.md)。

## [0.63.0] - 2026-12-25

### Added

- **叶子工作队列匹配集五态状态分面计数。** 只读 `leaf_list`、MCP `leaf_list` 与 CLI `leaves` 现在始终在响应顶层返回 `status_counts`。它固定按 `open`、`in_progress`、`blocked`、`done`、`dropped` 五态汇总当前有效状态，口径是全部 AND 筛选之后、分页之前的完整匹配集：五个非负整数始终存在，之和等于 `total_matches`，不受 `limit`、当前页或 `include_details` 影响。它是匹配集分面，不是整棵树或某个子树的统计，也不表示可认领资格。CLI 默认人读在叶列表前增加固定五态顺序的 `Matched leaf status: open=…, in_progress=…, blocked=…, done=…, dropped=…` 行，JSON 与 MCP 始终透传同一对象。筛选、排序、分页、游标、条目与详情投影、只读语义均不变；仍为只读，保持 **29 个 MCP 工具**、schema v3，无新表、迁移、事件或写入路径。
- 实现、本地验证、分发与真实树回填事实见 [v0.63.0 发布验证记录](docs/evidence/v0.63.0-release-verification.md)。

## [0.62.0] - 2026-12-25

### Added

- **叶子工作队列按当前可认领状态筛选。** 只读 `TaskTree.leaf_list`、MCP `leaf_list` 与 CLI `leaves` 新增可选 `claimable`（CLI `--claimable`）。为 `true` 时只保留未归档且当前有效状态为 `open` 的叶，即符合 `leaf_claim` 所需的状态；它不认领、不预占、不改租约，即使同时 `include_archived=true` 也不包含归档叶。省略或 `false` 只是不启用，不要求叶为 `open`；它不等同于 `unclaimed`，后者仅判断无有效认领，仍可包含阻塞或终态叶。`filters.claimable` 始终回显布尔值，参与游标绑定，与既有条件以 AND 组合并先筛选后排序分页。领域严格校验布尔值，CLI JSON/MCP 透传，CLI 仅非默认时在人读筛选行显示 `claimable=true`。仍只读、29 个 MCP 工具、schema v3，无新表、迁移、事件或写入路径。
- 实现、本地验证、分发与真实树回填事实见 [v0.62.0 发布验证记录](docs/evidence/v0.62.0-release-verification.md)。

## [0.61.0] - 2026-12-24

### Added

- **叶子工作队列按需返回存储的 brief 与完成标准。** 只读 `TaskTree.leaf_list`、MCP `leaf_list` 与 CLI `leaves` 新增可选 `include_details`（CLI `--include-details`），默认仍返回紧凑摘要，不包含 `brief` 或 `done_criteria`。启用后只给本次当前页的每个叶项加入按原样存储的 `brief`（空字符串保留）与 `done_criteria`（缺省为 `null`），不裁剪、不折叠、不截断，也不加载文档、产出或沉淀。它是返回投影，不是筛选、搜索、排序或游标选项；与其他条件组合时先按原规则筛选、排序和分页，切换投影不改变匹配叶、顺序、总数或续读位置。领域严格接受布尔值，CLI JSON 与 MCP 透传；仍为只读、29 个 MCP 工具、schema v3，无新表、迁移或事件。

## [Unreleased]

### Fixed

- **贡献者文档索引重新覆盖全部发布证据。** `docs/README.md` 的建议阅读顺序补齐 `v0.54.0`、`v0.55.0`、`v0.56.0` 并消除重复编号；文档清单补回九份已有证据，恢复 `v0.38.0` 的版本位置，同时把需求、架构、开发计划、兼容性和开发说明的索引状态对齐当前 `v0.56.0`。这是文档与契约测试维护，不改变运行时、工具面、schema、包版本、标签、制品或宿主安装。

## [0.60.0] - 2026-12-24

### Added

- **终端节点上下文可选择显示节点自身更新时间。** 只读 CLI `task-tree show --show-updated` 仅在默认人读视图的 `Revision:` 行后额外显示 `Updated at: <updated_at>`，值直接取同一份 `node_get` 结果已有的节点自身存储 UTC 时间，不是整棵子树活动汇总、来源更新或派生 `closed_at`。启用时普通、活动认领、阻塞、终态与显式 `--include-archived` 的归档节点均适用；选项不续租、不检查认领有效性、不重新查询、聚合、重算或写回时间。默认不带选项的人读输出、`--json`、MCP 与领域字段、各节分页、游标、计数、归档和只读语义保持。仍为 **29 个 MCP 工具**、schema v3，无新表、迁移、事件或写入路径。
- 全部验证、分发、宿主边界与真实树回填事实见 [v0.60.0 发布验证记录](docs/evidence/v0.60.0-release-verification.md)。

## [0.59.0] - 2026-12-23

### Added

- **终端树总览可选择显示每节点的最近活动时间。** 只读 CLI `task-tree overview --show-activity` 在默认人读视图的每个返回节点标题下显示 `  last activity: <last_activity_at>`（没有活动时间时显示 `none`），值直接取同一份 `tree_overview` 结果已有的 `last_activity_at`。该时间表示节点所在完整子树（含未显示及已归档后代）的最近一次直接或间接活动，包含既有活动折叠口径，不是仅节点自身 `updated_at`；只看总览不能判断是否有未过期认领、下一步是否可接手，也不能把休眠叶当成已完成。默认不带选项的人读输出、`--json`、MCP 与领域返回字段、筛选、`sort=recent`、分页、游标、计数、归档与只读语义保持；本选项不新增筛选、不改变排序或节点范围。仍为 **29 个 MCP 工具**、schema v3，无新表、迁移、事件或写入路径。
- 全部验证、分发、宿主边界与真实树回填事实见 [v0.59.0 发布验证记录](docs/evidence/v0.59.0-release-verification.md)。

## [0.58.0] - 2026-12-23

### Added

- **终端工作队列每片叶直接显示更新时间。** 只读 CLI `task-tree leaves` 的人读输出在每个叶标题下新增 `  updated: <updated_at>`，值直接取领域返回的叶自身 UTC 时间；活动认领叶与终态叶都显示，与 `sort=updated`、`sort=updated_asc`、`--updated-since` / `--updated-before` 使用的时间依据一致。它在终态叶的可空 `  closed:` 行之前显示，不替代派生完成时间。`--json`、MCP 与领域返回字段不变，原有筛选、排序、分页、游标、计数、归档和只读语义保持。
- 这项展示不检查认领到期、不汇总父分支活动、不判断阻塞或是否可接手，也不重算或改写时间。仍为 **29 个 MCP 工具**、schema v3，无新表、迁移、事件或写入路径；实现、验证与发布事实见 [v0.58.0 发布验证记录](docs/evidence/v0.58.0-release-verification.md)。

## [0.57.0] - 2026-12-22

### Added

- **工作队列可以只看某段更新时间内动过的叶。** 只读 `leaf_list`、MCP `leaf_list` 与 CLI `leaves` 新增可选 `updated_since`（含）与 `updated_before`（不含）/ `--updated-since` / `--updated-before`。它们只比较每个叶自身的 `updated_at`：先经过全部既有 AND 过滤，再按半开 UTC 时间窗筛选，之后才排序、计数、分页和生成游标；不检查认领到期、不汇总父分支活动、不重算或改写时间。
- 两个边界都必须是带显式 UTC 偏移的 ISO 8601 时间，响应 `filters.updated_since` / `updated_before` 回显规范化的 UTC 值，省略为 `null`。相等的边界得到空区间；下界晚于上界以 `INVALID_ARGUMENT` / `details.field="updated_before"` 拒绝。游标绑定规范化后的边界，同一 UTC 时刻的不同偏移写法可以续页，改边界须从头。CLI 人读在设置边界时显示对应 `Filters`。

### Compatibility

- 这是向后兼容的只读查询参数增量，仍为 **29 个 MCP 工具**、schema v3，无新表、迁移、事件或写入路径。字段为新增可空回显，既有过滤、排序和返回字段保持原义。实现、验证与发布事实见 [v0.57.0 发布验证记录](docs/evidence/v0.57.0-release-verification.md)。

## [0.56.0] - 2026-12-21

### Added

- **工作队列可以先把久未更新的叶排到前面。** 只读 `leaf_list`、MCP `leaf_list` 与 CLI `leaves --sort` 新增 `updated_asc`：先应用全部既有 AND 过滤，再按每个叶自身的 `updated_at` 升序排列，最后计数和分页；时间相同的并列项保留创建顺序。它只改变浏览顺序，不筛选状态或认领，不检查阻塞原因、等待时长或下一步是否可执行，也不会把 `updated_at` 改写成当前时间。
- 原有 `created`（默认）、`updated`（最近更新优先）、`title`、`closed` 排序及其余输入、字段和计数口径不变；响应回显规范化后的排序名，`next_cursor` 绑定它，续页须保留，换排序须从头。CLI 人读在非默认排序时显示对应的 `Filters: sort=...`，JSON/MCP 透传。

### Compatibility

- 这是只读查询参数增量，仍为 **29 个 MCP 工具**、schema v3，无新表、迁移、事件或写入路径。领域、MCP schema 与 CLI choices 都只接受既有排序名或 `updated_asc`；非法值在计数和分页前拒绝。实现、验证与发布事实见 [v0.56.0 发布验证记录](docs/evidence/v0.56.0-release-verification.md)。

## [0.55.0] - 2026-12-21

### Added

- **工作队列可以按规范化标题稳定浏览。** 只读 `leaf_list`、MCP `leaf_list` 与 CLI `leaves --sort` 新增 `title`：先完成状态、认领人、无有效认领、分支、标题片段和归档等 AND 过滤，再按 NFKC→casefold→NFKC 折叠后的码点升序排列，最后计数和分页。并列项保留稳定创建顺序；不使用 locale、拼音或数字自然排序，不按分支层级分组，也不改写返回的原始标题。
- 原有 `created`（默认）、`updated`、`closed` 排序及其余输入、字段和计数口径不变；`next_cursor` 绑定规范化后的排序名，续页须保留，换排序须从头。CLI 人读在非默认排序时显示 `Filters: sort=title`，JSON/MCP 透传。

### Compatibility

- 这是只读查询参数增量，仍为 **29 个 MCP 工具**、schema v3，无新表、迁移、事件或写入路径。领域、MCP schema 与 CLI choices 都只接受既有排序名或 `title`；非法值在计数和分页前拒绝。实现、验证与发布事实见 [v0.55.0 发布验证记录](docs/evidence/v0.55.0-release-verification.md)。

## [0.54.0] - 2026-12-21

### Added

- **工作队列现在可以直接找出可以接手的叶子。** 只读 `leaf_list`、MCP `leaf_list` 与 CLI `leaves` 新增可选 `unclaimed`/`--unclaimed`。为 `true` 时，只保留当前没有有效认领的叶：从未认领、旧租约已过期、或活动凭证已释放的叶都在结果中；仍被任一未过期且未释放的认领占用的叶不出现（包括调用者自己持有的认领）。它看的是当前有效租约，不要求历史上从未认领，也不把已过期或已释放的叶永久排除。
- 该条件可与状态、多状态、当前认领人、分支范围、标题片段、归档门禁及排序以 AND 组合，先过滤再排序分页。`filters.unclaimed` 始终回显布尔值，省略与 `false` 等价；游标绑定这个布尔值，因此续页可以显式保留 `true/false`，要改变筛选范围须从头读取。JSON/MCP 透传，CLI 人读有该筛选时显示 `unclaimed=true`。内容与统计快照不变。

### Compatibility

- `false` 或省略只是不启用“无有效认领”筛选，并不要求叶必须有认领；原有筛选、排序、分页、归档及认领行为不变。`filters` 新增 `unclaimed: false`。这是只读参数增量，仍为 **29 个 MCP 工具**、schema v3，无新表、迁移、事件或写入路径。实现、验证与发布事实见 [v0.54.0 发布验证记录](docs/evidence/v0.54.0-release-verification.md)。

## [0.53.0] - 2026-12-21

### Added

- 只读 `leaf_list`、MCP `leaf_list` 与 CLI `leaves` 新增可选 `title_contains`/`--title-contains`，在叶自身标题中查找连续片段；查询先去首尾空白后须为 1–500 字符的单个非空行且不含控制/行段分隔字符，再与标题分别做 NFKC→casefold→NFKC 规范化。仅经该折叠后相同的形式匹配（并非任意大小写都等价），但不分词、不折叠内部空白、不支持正则/通配，不搜父分支标题、`brief` 或其他字段。
- 条件与状态、当前认领人、分支范围、归档门禁及排序以 AND 组合，先过滤再排序分页；`filters.title_contains` 回显去空白原输入（省略为 `null`），游标绑定折叠后的查询范围，等价 Unicode 写法可续页，换语义须从头。内容与统计快照不变，原始标题不改写。

### Compatibility

- 省略 `title_contains` 时原有字段语义、排序、分页、归档和其他筛选保持原样；`filters` 新增 `title_contains: null`；仍为只读增量，**29 个 MCP 工具**、schema v3，无新表、迁移、事件或写入路径。非法空/纯空白/去首尾空白后仍含控制或行段分隔字符/超长/非字符串输入由领域严格拒绝（`INVALID_ARGUMENT`，`details.field=title_contains`）。实现、验证与发布事实见 [v0.53.0 发布验证记录](docs/evidence/v0.53.0-release-verification.md)。

## [0.52.0] - 2026-12-21

### Added

- **浅层或分页的树总览现在能直接看到整个范围的总进度。** 既有只读 `TaskTree.tree_overview`、MCP `tree_overview` 与 CLI `overview` 顶层新增 `scope_leaf_status_counts`，固定含 `open`、`in_progress`、`blocked`、`done`、`dropped` 五键，汇总全项目或 `branch_id` 焦点所选范围的整棵当前可见子树叶。它与节点级 `subtree_leaf_status_counts` 同口径，不受 `max_depth`、分页、排序或 `leaf_statuses` 状态筛选缩小；默认排除归档整棵，`include_archived=true` 纳入。旧顶层 `leaf_status_counts` 仍只表示本次深度与状态筛选内可见的匹配叶计数（不受分页大小影响），不改变含义。
- CLI 人读顶部明确区分 `Visible leaf status:` 与 `Scope leaf status:`，节点级 `leaves:` 汇总与 JSON/MCP 透传的旧字段不变。新字段为只读响应增量，不新增请求参数或写入路径。

### Compatibility

- 旧调用方忽略顶层 `scope_leaf_status_counts` 即可；旧请求、排序、筛选、分页、归档、认领与游标绑定不变。CLI 人读顶部新增一行且旧计数行改标签，依赖精确文本的脚本应改读 JSON。仍 **29 个 MCP 工具**、schema v3，无新表、迁移、事件或写入路径；实现与发布事实见 [v0.52.0 发布验证记录](docs/evidence/v0.52.0-release-verification.md)。

## [0.51.0] - 2026-12-21

### Added

- **跨分支工作队列现在能直接看出每个叶子属于哪个分支。** 既有只读 `TaskTree.leaf_list`、MCP `leaf_list` 与 CLI `leaves` 的每个叶项新增 `parent_title`，取同一读取快照中该叶直接父分支的当前标题，与已有 `parent_id` 并存。它消除队列只有不透明父 ID 与叶标题、每次挑选任务都要为候选逐项 `node_get` 的摩擦；只是直接父分支的定位上下文，不内联祖先路径或正文。
- CLI 人读在每个叶标题下一行显示 `branch: <parent_title>`，`--json` 与 MCP 透传字段。字段是读取时派生的只读增量，不改变状态/认领人/分支/归档筛选、`sort=created|updated|closed`、分页、总数、`closed_at` 或续读游标，不新增请求参数或写入路径。

### Compatibility

- 纯只读响应字段增量；旧调用方忽略 `parent_title` 即可，旧筛选、排序、分页、归档与认领语义不变。CLI 人读每个叶项多一行，依赖精确文本的脚本应改读 JSON。仍 **29 个 MCP 工具**、schema v3，无新表、迁移、事件或写入路径；实现与发布事实见 [v0.51.0 发布验证记录](docs/evidence/v0.51.0-release-verification.md)。

## [0.50.0] - 2026-12-21

### Added

- **浅层树总览现在可以直接定位含指定叶状态的整棵子树，不必逐分支翻工作队列。** 只读 `tree_overview` 增加可选 `leaf_statuses`（CLI 可重复的 `--leaf-status STATUS`，逗号不拆分）：只保留整棵当前可见子树中至少有一个有效叶状态命中的节点，未命中的分支及其所有后代不返回、也不占深度或页预算。候选在深度截断、排序、顶层计数和分页前判定，叶自身按有效状态参与；归档可见性沿用 `include_archived`。
- 状态集合仅接受 `open`、`in_progress`、`blocked`、`done`、`dropped` 的精确字符串；省略保持旧视图，空集合、未知值、大小写变体和非字符串明确拒绝。重复值去重并按固定状态顺序回显，CLI 激活时人读显示 `Filters: leaf_statuses=...`，JSON 与 MCP 透传。
- 规范化状态集合与焦点、深度、排序、归档、休眠和页偏移一起绑定 `next_cursor`；等价重复写法可续页，`limit` 可调整，省略/更换白名单、旧格式或跨入口游标需从头分页。`total_visible_nodes`、顶层 `leaf_status_counts` 与截断反映筛选后的视图；每个返回节点既有的 `subtree_leaf_status_counts` 仍是完整当前可见子树五键计数，不被缩窄；`child_count`、休眠/活动、归档与认领等节点元数据沿用未按叶状态修改的可见树。

### Compatibility

- 纯只读可选参数与响应字段增量，省略 `leaf_statuses` 的旧调用保持原结果、顺序和字段。仍 **29 个 MCP 工具**、schema v3，无新表、迁移、事件或写入路径。重复值与顺序由领域规范化；MCP 输入 schema 约束为可空字符串数组，领域严格校验五态精确白名单，CLI 不设 `choices`，非法状态统一由领域返回结构化 `INVALID_ARGUMENT`。人读的 `Filters:` 文本格式可能增加筛选行，依赖精确文本的脚本应改读 JSON。

### Verification

- 领域先红后绿并扩充 CLI/MCP 真实协议回归，最终验证与发布事实见 [v0.50.0 发布验证记录](docs/evidence/v0.50.0-release-verification.md)。

## [0.49.0] - 2026-12-20

### Added

- **树总览节点可以直接报告整棵可见子树的叶子进度。** 既有只读 `tree_overview` 的每个返回节点（分支或叶）新增 `subtree_leaf_status_counts`，固定包含 `open`、`in_progress`、`blocked`、`done`、`dropped` 五个整数键，汇总该节点的整棵当前可见子树。叶节点自身计一，分支累加所有可见后代叶；`max_depth` 以下、当前页之外和嵌套分支的叶仍进入祖先汇总，排序与截断不改变结果。顶层既有 `leaf_status_counts` 保持原义，只统计本次深度视图内可见的叶。
- 计数在读取时按当前有效状态与有效租约派生，不写回时间或状态，也不保留历史累计。默认排除归档分支整棵（含继承归档后代）且不向父累加；`include_archived=true` 时按当前有效状态纳入。CLI `overview` 在分支人读标签追加非零状态（例如 `leaves: open=1, in_progress=1`，无可见叶为 `leaves: none`），叶行不重复；`--json` 与 MCP 返回所有节点的完整五键对象。

### Compatibility

- 纯只读响应增量；请求参数、CLI 选项、顶层旧字段、分页、排序、截断、状态/认领/归档和写路径不变。仍 **29 个 MCP 工具**、schema v3，无新表、迁移或事件。旧调用方忽略新字段即可；依赖人读输出精确文本的脚本应改读 JSON。

### Verification

- 领域先红后绿，覆盖五态/有效认领、叶自身、嵌套与深度外后代、过期租约/释放/重开/升格后的汇总、默认排除归档整棵与显式纳入、焦点/分页/最近排序一致、旧顶层计数不回归及事件数只读；复审后补充 CLI 空叶 `leaves: none` 与 MCP 后续页字段断言，并完成全量回归、独立复核与发布验证（最终计数与发布边界见 [v0.49.0 发布验证记录](docs/evidence/v0.49.0-release-verification.md)）。

## [0.48.0] - 2026-12-20

### 新增

- **回顾近期交付或只筛终态叶时，现在可以先看实际完成时间。** `TaskTree.leaf_list`、MCP `leaf_list` 与 CLI `leaves` 的 `sort` 新增 `closed`：在状态、认领人、分支范围与归档选项完成 AND 过滤之后、分页之前，把当前为 `done`/`dropped` 且派生 `closed_at` 非空的叶按完成时间降序置前，再把没有 `closed_at` 的叶按原创建顺序列后。终态并列与后一组都保留稳定创建顺序；默认 `created` 和 `updated` 的语义、结果及响应回显不变。
- `closed` 只读当前终态叶的最新 `leaf.finished` 时间；不从 `updated_at` 或创建时间推断完成，不把已重开或升格后为 `null` 的历史完成拿来排序，不汇总子树、不重算或写回时间，也不新增条目字段。匹配集合、`total_matches`、分页预算、状态/认领/归档语义与其他旧字段不变。响应回显 `sort`，CLI 仅非默认时人读显示 `Filters: sort=closed`，JSON/MCP 始终透传。
- 续读游标继续绑定规范化排序；同一模式可调整 `limit`，换排序、省略已绑定值或使用旧版游标返回 `INVALID_ARGUMENT`、`details.field=cursor`，须从头分页。领域严格枚举拒绝空串、未知值、大小写变体、`null`、整数与布尔值；MCP 输入 schema 与 CLI choices 在入口校验。仍只读、29 个 MCP 工具、schema v3，无新表、迁移、事件或写路径。

### 测试

- 扩充 `tests/test_leaf_list.py`、`tests/test_cli_leaves.py` 与 `tests/test_mcp.py`，并由既有技能与文档契约检查同步，覆盖：默认 `created`/`updated` 不回归；`done`/`dropped` 与开放叶混合时按 `closed_at` 降序且空值后置；终态并列按创建顺序而非完成操作顺序；重开叶使用 `null`；过滤先于排序分页、跨不同父与分支/认领筛选、领域与 CLI/MCP 续页改变 `limit`、换排序及旧游标拒绝；`closed` 专属非法值与旧游标拒绝、CLI JSON/人读、MCP 协议层完整排序与真实 stdio 排序/空值读回；只读快照无新事件。最终验证、分发、宿主边界与真实树回填见[v0.48.0 发布验证记录](docs/evidence/v0.48.0-release-verification.md)。

## [0.47.0] - 2026-12-20

### 新增

- **叶子工作队列现在可以先看最近更新的任务。** `TaskTree.leaf_list`、MCP `leaf_list` 与 CLI `leaves` 增加可选 `sort`（CLI `--sort`）：`created` 为默认值，保持稳定创建顺序；`updated` 在状态、认领人、分支范围和归档选项完成 AND 过滤之后、分页之前，按每个叶自身节点的 `updated_at` 降序排序，时间相同保留原创建顺序。
- `updated` 不汇总子节点、认领事件、文档、产出或沉淀的时间，不使用 `tree_overview` 的整棵子树活动口径，不重算也不写回 `updated_at`。匹配集合、`total_matches`、分页预算、有效状态/认领/归档语义及既有条目字段不变；项目与分布在不同父下的叶都按同一自身更新时间规则排序。响应新增 `sort` 回显，CLI 仅非默认时人读显示 `Filters: sort=updated`，JSON/MCP 始终透传。
- 续读游标绑定规范化排序；同一模式可调整 `limit`，换排序、省略已绑定值或使用旧版游标返回 `INVALID_ARGUMENT`、`details.field=cursor`，须从头分页。领域严格枚举拒绝空串、大小写变体、`null`、整数与布尔值；MCP 输入 schema 与 CLI choices 在入口校验。仍只读、29 个 MCP 工具、schema v3，无新表、迁移、事件或写路径。

### 测试

- 扩充 `tests/test_leaf_list.py`、`tests/test_cli_leaves.py` 与 `tests/test_mcp.py`，并由既有技能与文档契约检查同步，覆盖默认/显式 `created` 等价、`updated` 仅看叶自身更新时间、跨不同父的分支/认领筛选、稳定并列、分页前排序、匹配计数与字段不变、混合状态/`closed_at` 保持、分页续读、换排序与旧游标拒绝、严格枚举和只读快照。最终验证、分发、宿主边界与真实树回填见[v0.47.0 发布验证记录](docs/evidence/v0.47.0-release-verification.md)。

## [0.46.0] - 2026-12-20

### 新增

- **分支和同级节点变多时，查看项目树现在可以先看最近推进的工作，不必按创建顺序从头扫一遍。** `TaskTree.tree_overview`、MCP `tree_overview` 与 CLI `overview` 增加可选 `sort`（CLI `--sort`）：`created` 为默认值，保持稳定创建顺序；`recent` 让同一父节点下的兄弟按各自整棵子树的最新活动时间降序排列。项目总览和 `branch_id` 焦点都支持；时间相同（例如同一时刻创建的兄弟）保留原创建顺序，不把它说成事务提交顺序。
- `recent` 沿用总览已有的整棵子树最新活动口径（节点更新、认领获取/续租/释放及文档修订、产出、沉淀的创建时间），覆盖完整子树而不只当前页或可见深度。它只重排每个兄弟组的入队顺序：仍按父先于子的广度优先次序返回，深度、`leaf_status_counts`、`total_visible_nodes`、归档与休眠判断、每页预算和所有既有字段不变；默认 `created` 的节点顺序逐项保持，响应新增 `sort` 回显。
- 排序模式进入总览续读游标上下文；同一 `sort` 可改 `limit` 继续翻页，把 `created` 游标用于 `recent`、把 `recent` 游标省略 `sort` 或使用旧版游标会返回 `INVALID_ARGUMENT`、`details.field=cursor`。领域只接受精确字符串 `created`/`recent`，MCP 输入 schema 另以枚举提前拒绝非法值。CLI JSON/MCP 透传 `sort`，人读仅在非默认时显示 `Filters: sort=recent`。仍只读、29 个 MCP 工具、schema v3，无新表、迁移、事件或写入路径。

### 测试与文档

- 先扩充领域、CLI、真实 MCP/stdio 与技能/文档契约，再实现排序；覆盖默认/显式 `created` 等价及省略 `sort` 的续读、非根父节点下兄弟逆序重排、整棵子树活动而非仅可见层、深层叶与认领/文档等新活动提升祖先、稳定并列、项目与焦点、父先于子 BFS、深度/计数/页预算不变、分页续读、换排序及旧游标拒绝、严格枚举边界和事件数不变的只读快照。实现后补齐 MCP 与技能；Windows 非 MCP 与 WSL2 完整套件（含真实 MCP/stdio）的最终数字、静态检查、发布、安装、宿主边界与真实树回填见[v0.46.0 发布验证记录](docs/evidence/v0.46.0-release-verification.md)。

## [0.45.0] - 2026-12-20

### 新增

- **查看文档大纲时，标题现在会指出它挂在哪个父标题下，不必靠缩进猜层级、把上一项当父，或在过滤和分页后失去归属。** `TaskTree.doc_outline`、MCP `doc_outline` 与 CLI `outline` 的每个 ATX 或单行 Setext 标题项新增可空只读整数 `parent_line_no`：全篇结构上最近的先前更低级标题的源行号，没有更低级祖先时为 `null`。同级或更高级标题关闭旧分支，跳级标题仍挂到最近更低的祖先。
- 父指针与既有 `section_end_line` 都由完整、未筛选的标题结构先计算，随后才应用 `start_line`、`min_level`/`max_level`、`limit` 与分页；筛选或起点隐藏父标题、以及续读时，子项仍指向其真实源行。`parent_line_no` 是向祖先的指针，`section_end_line` 仍是向后的章节闭区间终点。CLI JSON 原样透传字段，人读范围后缀为 `(parent none; lines a-b)` 或 `(parent N; lines a-b)`。仍只读、29 个 MCP 工具、schema v3，无新参数、表、迁移、事件或写入路径，保守标题识别与所有旧字段、计数、顺序和归档规则保持兼容。

### 测试与文档

- 先扩充领域、CLI、真实 MCP/stdio 与技能/文档契约，再实现字段；覆盖多级父链、同级与更高级分支切换、跳级挂最近更低级祖先、前导多根为 `null`、孤立标题、Setext 源行与 ATX 优先、级别筛选隐藏父、起点跨父、分页/续读稳定、严格字段、历史修订、归档、只读快照和 CLI JSON/人读/MCP 一致。Windows 非 MCP 与 WSL2 完整套件（含真实 MCP/stdio）的最终数字及静态检查、发布、安装、宿主边界与真实树回填见[v0.45.0 发布验证记录](docs/evidence/v0.45.0-release-verification.md)。

## [0.44.0] - 2026-12-20

### 新增

- **查看已完成或已放弃的叶子时，现在能直接看到它的完成时间，不必再翻审计事件或从更新时间猜测。** `TaskTree.leaf_list` 的每项和 `TaskTree.node_get` 的顶层新增可空只读字段 `closed_at`；MCP `leaf_list`/`node_get` 的响应和 CLI `leaves`/`show` 同步透传，终态的人读行也会显示派生完成时间。它在当前有效状态为 `done` 或 `dropped` 时，取该叶最新一条 `leaf.finished` 事件按追加序号胜出的 `created_at`（UTC）；不解析或返回事件载荷，不暴露 `claim_id`、fence 或关闭备注。
- 非终态、无完成事件的旧终态叶子、已重开或已升格的节点返回 `null`；重开后再次完成取新的完成事件。`closed_at` 是当前状态的派生读模型，可能随重开而从有值变回 `null`，不等于 `updated_at`，也不保证永久不变；不补写旧库、不新增表、迁移、事件或写入口。有效状态、筛选、计数、创建顺序分页、归档规则、认领摘要与所有旧字段保持兼容，仍 29 个 MCP 工具、schema v3。

### 测试与文档

- 先扩充领域、CLI、真实 MCP/stdio 与技能契约，旧实现缺 `closed_at` 而失败；实现后不放宽断言，并修正旧精确字段集测试以接纳新增顶层字段。覆盖 done/dropped 与 null 边界、最新完成事件、重开后隐藏并再次完成取新时间、归档后显式回读、升格、同页混合状态、不泄漏凭据与备注、只读快照及 CLI JSON/人读/MCP 一致性；既有筛选、分页与归档回归通过。最终 Windows 非 MCP **358 passed**、WSL2 完整（含真实 MCP/stdio）**379 passed**；发布、安装、宿主边界与真实树回填见[v0.44.0 发布验证记录](docs/evidence/v0.44.0-release-verification.md)。

## [0.43.0] - 2026-12-20

### 新增

- **查看某一层的文档结构时，可以直接按标题级别范围筛选，不必先取回全部标题再自行丢弃。** `TaskTree.doc_outline(document_id, *, revision_no=None, start_line=1, limit=20, min_level=1, max_level=6, include_archived=False)`、第 29 个只读 MCP 工具 `doc_outline` 与 CLI `task-tree outline --min-level N --max-level N` 增加可选闭区间标题级别范围。两个边界是 1–6 的严格整数，默认 1/6，且必须 `min_level <= max_level`；非法类型、越界或倒置范围在读取文档前报 `INVALID_ARGUMENT`。响应回显规范化后的两边界，旧调用结果兼容，仍为 29 个工具、schema v3，无新表、迁移、事件或写入路径。
- 只保留不早于起点且级别在闭区间内的标题参与 `total_headings`、`returned_headings`、`omitted_headings`、`has_more`、`next_start_line` 与 `limit` 分页；空文档、范围无匹配或起点后零命中返回空列表与 `has_more=false`。`section_end_line` 仍由整篇完整未筛选标题结构计算（下一同级或更高级标题前一行，无则最后逻辑行；含子节），筛选掉父/子标题、改变起点或预算都不会缩短它。仍保留 ATX 优先、单行 Setext 及多行 Setext/列表项/HTML 的保守边界。
- CLI JSON 透传两个边界；人读仅在非默认范围时显示 `Levels: Hmin-Hmax`，非末页提示保留 `--revision`、`--min-level`、`--max-level` 与归档选项。`next_start_line` 仍是下一检索起点而非签名游标，稳定续读须保留同一修订号与两个级别边界。技能、工具参考与恢复提示同步说明筛选顺序、整篇章节终点与续读边界。

### 测试与文档

- 先扩充领域、CLI 与技能契约再运行旧实现，旧领域响应缺边界且不接受新增参数、旧 CLI 不识别级别选项而真实失败；实现后定向领域/CLI、真实 MCP/stdio 正例与全量回归通过，不放宽严格校验。覆盖默认回显、单级/多级范围、只筛后计数分页、父节包含被筛掉的更深子节且终点仍由完整未筛选整篇计算、起止边界、空文档与无匹配范围、布尔/浮点/字符串/0/7/倒置范围、历史修订、归档门禁、只读快照，以及 CLI JSON/人读级别与续读提示和 MCP 工具参数/描述。最终 Windows 非 MCP **355 passed**、WSL2 完整（含真实 MCP/stdio）**375 passed**；发布、安装、宿主边界与真实树回填见[v0.43.0 发布验证记录](docs/evidence/v0.43.0-release-verification.md)。

## [0.42.0] - 2026-12-20

### 新增

- **查看长文档大纲时，每个标题现在带有可直接定位的章节闭区间末行。** `TaskTree.doc_outline`、MCP `doc_outline` 与 CLI `task-tree outline` 保持签名、默认 20/上限 100、分页、修订选择与只读边界不变；每个 ATX 或单行 Setext 标题新增向后兼容字段 `section_end_line`：它是后续第一个同级或更高级标题的前一行，没有这样的后续标题时是修订的最后逻辑行。因此父节范围包含全部更深子节，标题没有正文时也至少包含自身行。
- `section_end_line` 按整篇所选修订的已识别标题计算，`start_line` 过滤或 `limit` 分页不会截断它，也不要求本次返回父标题；同页的后级标题不会提前关闭前节，只有同级或更高级标题或文末会关闭。`total_headings`、`omitted_headings`、`next_start_line` 仍只由起点后的标题与本页预算决定。CLI JSON 原样包含该字段，人读在标题后显示 `(lines 起始-结束)`；无新表、迁移、写入、事件或工具，仍为 29 个工具、schema v3。

### 测试与文档

- 先扩充既有领域、CLI 与真实 MCP 标题断言并增加技能参考契约，旧实现因缺少 `section_end_line` 失败；实现后不放宽字段校验，升级了内核、CLI 与人读预期。覆盖 ATX 与单行 Setext 的闭区间、父节包含更深子节、同级/更高级标题关闭前节、相邻标题与文末收口、起点过滤与预算分页不截断整篇范围、历史修订、归档、只读快照及 CLI JSON/人读/MCP 一致性。同步当前状态、技能与恢复/工具参考、需求/架构/计划/开发/兼容文档；最终 Windows 非 MCP **353 passed**、WSL2 完整（含真实 MCP/stdio）**373 passed**。发布、安装、宿主边界与真实树回填见[v0.42.0 发布验证记录](docs/evidence/v0.42.0-release-verification.md)。

## [0.41.0] - 2026-12-20

### 新增

- **只读文档大纲现在也识别常见的单行 Setext 标题。** `TaskTree.doc_outline`、MCP `doc_outline` 与 CLI `task-tree outline` 保持签名、响应字段、分页与只读边界不变，在原有 ATX 识别之外，将紧随普通文本段落行的全 `=` / 全 `-` 下划线分别识别为 1/2 级标题。`title` 取构成标题的文本行并沿用单行规范化与至多 200 字符的有界片段，`line_no` 是该文本行的逻辑行号（不是下划线行），下划线不单独成为标题。文本行最多缩进三个空格；ATX 优先，段落后紧跟合法下划线按 Setext 解释而非分隔线。
- 这是轻量结构预览的保守扩展：空行、ATX、缩进或围栏代码、引用以及列表/分隔线样式的行不能开启新段落，多行段落不识别为单行 Setext；HTML 块、列表项文字或带内联格式的标题未专门解析，不渲染行内 Markdown。`start_line`、`limit`、`total_headings`、`omitted_headings`、`has_more` 与 `next_start_line=最后返回标题行号+1` 的口径保持一致，续读仍需保留修订号。无新表、迁移、写入、事件或工具，仍为 29 个工具、schema v3。

### 测试与文档

- 先扩充领域、CLI、MCP 与技能文档契约再运行旧实现，新增 Setext 断言因旧识别器漏报而失败；实现后领域/CLI 定向与真实 MCP 正例回归通过，不放宽接口。覆盖 `=`/`-` 对应 1/2 级、文本起始行号、前导缩进边界、长标题规范化、ATX 优先、段落后下划线不作分隔线、围栏/缩进代码、引用、列表项与多行段落排除、起点和分页续读、历史修订与归档、只读快照及 CLI/MCP 一致性。同步更新当前状态、技能与工具参考/恢复提示、架构/需求/计划/兼容/开发文档，保留旧版本记录。最终 Windows 非 MCP **353 passed**、WSL2 完整（含真实 MCP/stdio）**373 passed**；发布、安装、宿主边界与真实树回填见[v0.41.0 发布验证记录](docs/evidence/v0.41.0-release-verification.md)。

## [0.40.0] - 2026-12-20

### 新增

- **查看长文档结构时，可以只取有界标题列表而不读正文。** 新增领域 `TaskTree.doc_outline(document_id, *, revision_no=None, start_line=1, limit=20, include_archived=False)`、第 29 个只读 MCP 工具 `doc_outline` 与 CLI `task-tree outline`。`start_line` 为至少 1 的严格整数并包含起点，`limit` 为 1–100 的严格整数、默认 20；可读最新修订或固定历史修订，默认拒绝归档且显式 `include_archived=true`/`--include-archived` 才可读。仅识别行首至多缩进三个空格的 1–6 个 `#` 且其后为空白或行尾的 Markdown ATX 标题；跳过反引号/波浪号围栏、缩进代码、引用、HTML 和 Setext，不渲染行内 Markdown。每项返回一基 `line_no`、`level` 与规范化至多 200 字符的单行 `title` 预览，长标题可能带省略号，不是可回写的正文。
- 响应包含 `document`、无正文的 `revision` 元数据、`latest_revision`、`is_latest`、`start_line`、`limit`、`headings`、`returned_headings`、`total_lines`、`total_headings`、`omitted_headings`、`has_more` 与 `next_start_line`。空文档或起点后无标题返回空列表与 `has_more=false`；空文档只允许起点 1，非空文档起点超过总行数、非法预算或参数类型报 `INVALID_ARGUMENT`，未知文档或修订为 `NOT_FOUND`。`total_headings` 只统计起点后的匹配；`next_start_line` 仅在还有结果时为最后一个返回标题的下一行，是下一检索起点而非签名游标，稳定续读须保留修订号。查询不写修订、任务、事件或缓存，无新表、迁移或写入口，仍 schema v3、29 个 MCP 工具。CLI `--json` 保留领域响应并增 `command="outline"`、`version`、`workspace`；人读只显示标题行号、级别、标题与续读提示，不冒充正文或完整 Markdown 语义。

### 测试与文档

- 先补领域、CLI 与技能契约再运行旧实现，失败来自缺少 `doc_outline`/`outline` 与旧技能工具面；实现后补 MCP 正例、登记表及真实协议/stdio 回归，不放宽接口。修正测试中把布尔 `yes` 误当合法整数的夹具，并扩大技能契约对新入口及 ATX/Setext/续读边界的覆盖。命令覆盖空文档/末尾之后空结果、ATX 1–6 级、缩进边界、闭合 `#`、长标题规范化、围栏/缩进代码/引用/HTML/Setext 排除、起点与预算、计数省略续读、历史修订与归档、严格参数类型、只读快照、CLI 人读/JSON/参数错误/缺库不初始化及真实 MCP/stdio。最终 Windows 非 MCP **352 passed**、WSL2 完整 **372 passed**；发布、安装、宿主边界与真实树回填见[v0.40.0 发布验证记录](docs/evidence/v0.40.0-release-verification.md)。

## [0.39.0] - 2026-12-20

### 新增

- **定位到命中行后，可以按需预览有界邻接上下文，不必立即切换到正文窗口。** `TaskTree.doc_find(document_id, query, *, revision_no=None, start_line=1, limit=20, context_lines=0, include_archived=False)`、MCP `doc_find` 与 CLI `task-tree find --context N` 增加可选邻接预览；`context_lines` 为 0–5 的严格整数且默认 0，旧调用无需改参。每个返回的匹配增加 `context_before`/`context_after`，各为至多 N 项 `{line_no,snippet}`，只取命中行前/后的文档逻辑行；默认 0 时两列表为空。邻接片段独立于命中片段，沿用规范化与至多 200 字符的有界片段，不同匹配可重复同一邻行；仅装饰当页匹配，不改变 `total_matches`、`omitted_matches`、`has_more` 或 `next_start_line`，不返回整篇正文，也不替代 `doc_excerpt` 的精确相邻行与 `doc_get` 的精确原文。查询仍只读，无新表、迁移、缓存或写入口；仍 28 个 MCP 工具、schema v3。

### 测试与文档

- 先补领域与 CLI 契约及技能文档检查再运行目标测试，旧实现因缺参数而真实失败；实现后补齐 MCP 正例断言并修正旧响应的精确字段断言，不放宽校验，不把实现后的回归补测记作先红后绿。覆盖默认关闭、前后窗口独立、文档边界、跨匹配重复邻行、规范化片段与长行省略、归档门禁、无效预算的严格整数边界、计数/分页/续读不变、只读快照、CLI 人读/JSON/参数错误及真实 MCP/stdio。最终 Windows 非 MCP **347 passed**、WSL2 完整 **366 passed**；发布、安装、宿主边界与真实树回填见[v0.39.0 发布验证记录](docs/evidence/v0.39.0-release-verification.md)。

## [0.38.0] - 2026-12-20

### 新增

- **大文档可以按词句定位，不必为确认一个词读回整篇正文。** 新增领域方法 `TaskTree.doc_find(document_id, query, revision_no=None, start_line=1, limit=20, include_archived=False)`、第 28 个只读 MCP 工具 `doc_find` 与 CLI `task-tree find`。`query` 去首尾空白后须为 1–200 字符的单行文本，`start_line` 从 1 开始，`limit` 为 1–50；默认读最新修订，也可固定历史修订，默认拒绝归档文档且显式包含才可搜索。
- 匹配不区分大小写，只在单个逻辑行内查找，不做正则或跨行匹配。结果只返回文档与无正文的修订元数据、`latest_revision`/`is_latest`、`query`、`start_line`、`limit`、`matches[{line_no,snippet}]`、`returned_matches`、`total_lines`、`total_matches`、`omitted_matches`、`has_more` 与 `next_start_line`。`snippet` 有界且长行保留命中附近的上下文并显示省略号；`total_matches` 只统计起点起的匹配行，一行内多次命中只计一行，`omitted_matches` 是本次未返回的匹配行。`next_start_line` 是最后返回行号加 1，仅是下一检索起点，不是签名或快照游标；跨修订稳定遍历须保留返回的同一修订号。
- 空文档或不存在匹配返回空结果；非空文档起点越界、非法查询或行预算为 `INVALID_ARGUMENT`，未知文档或修订为 `NOT_FOUND`，归档门禁沿用 `doc_get`。查询不写修订、任务、认领或事件，不增表、迁移、缓存或写入口，仍为 schema v3。CLI `--json` 保留领域字段并增 `command="find"`、`version`、`workspace`；人读显示匹配行号、有界片段和续读提示，不冒充正文节选。技能、工具参考、恢复提示、README 与架构/需求/计划/开发文档同步说明其与 `doc_excerpt`、`doc_get` 的边界。

### 测试与文档

- 先补领域、CLI 与技能文档契约再运行目标测试，旧实现缺入口及文档仍描述旧版而真实失败；实现后修正 MCP 正例夹具对布尔值的严格类型误设和既有 CLI 错误信封测试的旧版本硬编码，不放宽实现校验。领域/CLI/MCP 正例在实现后补齐，不记为先红后绿。覆盖大小写折叠、首尾空白、最新与历史修订、行内多次命中、200 字符有界片段、分页计数与续读、空文档/空匹配、非法查询/行预算/修订/起点、归档门禁、只读快照、CLI 人读/JSON/错误信封/缺库不初始化及真实 MCP/stdio。最终 Windows 非 MCP **344 passed**、WSL2 完整 **363 passed**；发布、安装、宿主边界与真实树回填见[v0.38.0 发布验证记录](docs/evidence/v0.38.0-release-verification.md)。

## [0.37.0] - 2026-12-20

### 新增

- **大文档可以按逻辑行分段阅读，不必为几行内容取回整篇正文。** 新增领域方法 `TaskTree.doc_excerpt(document_id, *, revision_no=None, start_line=1, max_lines=80, include_archived=False)`、第 27 个只读 MCP 工具 `doc_excerpt` 与 CLI `task-tree excerpt`。`start_line` 从 1 开始，`max_lines` 为 1–500；可读最新修订或指定修订，窗口至多返回 `max_lines` 个逻辑行，并报告文档和修订身份、`is_latest`、`start_line`、`end_line`、`total_lines`、`returned_lines`、`omitted_lines`、`has_more` 与 `next_start_line`。
- 正文行使用 Python `str.splitlines()` 划分，以 LF 连接并省去文档末尾换行，因此窗口是阅读结果，不是可原样回写的存储文本；需要整篇或精确原文仍用 `doc_get`。空文档的起点 1 合法并返回空窗；非空文档起点超过 `total_lines` 返回 `INVALID_ARGUMENT`（`details.field=start_line`）；非法行预算、未知文档或修订、默认归档门禁及显式 `include_archived=true` 沿用既有领域规则。查询不修改修订、任务或事件，无新表、迁移、缓存或写入口，仍为 schema v3。
- MCP 第 27 个工具是薄封装并沿用只读、幂等、非破坏注解；CLI 透传参数，`--json` 增 `command="excerpt"`、`version`、`workspace`，人读显示窗口和下一段行号，不冒充完整正文。技能、工具参考、恢复提示、README 与项目/架构/需求/计划/开发文档同步说明分段滚动与 `doc_get` 的精确原文边界。

### 测试与文档

- 先补领域与 CLI 契约再运行目标测试，旧实现缺入口而真实失败；实现后修正空文档行预算边界与 CLI 人读标题断言，不把初次测试的环境或预期错误计作有效红测。MCP 契约在实现后补齐。覆盖最新与历史修订、空文档、越界起点、行预算、跨空白行分页、窗口外的 `omitted_lines`、LF 归一与末尾换行省略、归档显式包含、只读快照及真实 MCP/stdio。最终 Windows 非 MCP **339 passed**、WSL2 完整 **357 passed**，发布与回填证据见[v0.37.0 发布验证记录](docs/evidence/v0.37.0-release-verification.md)。

## [0.36.0] - 2026-12-20

### 新增

- **不必再靠列表里的截断片段拼回一条产出或沉淀。** 新增领域方法 `TaskTree.output_get(output_id, include_archived=False)`、`TaskTree.sediment_get(sediment_id, include_archived=False)`，第 25、26 个只读 MCP 工具 `output_get`、`sediment_get`，以及只读 CLI `task-tree output <output-id> [path]`、`task-tree sediment <sediment-id> [path]`。两条记录均按不可变 ID 直接取得完整摘要与引用，摘要不受列表或搜索的片段上限影响。
- 产出返回 `id`、`node_id`、`kind`、`title`、`summary`、`ref`、`created_by`、`created_at`；不加载所属节点，不返回 `claim_id`、fence 或幂等键。默认拒绝读取归档叶子上的产出（`ARCHIVED`，`details.node_id` 指出叶子），显式 `include_archived=true`/`--include-archived` 才可读。
- 沉淀返回 `id`、`target_node_id`、`source_node_id`、`source_output_id`、`source_doc_revision_id`、`summary`、`created_by`、`created_at`；不加载来源节点、产出或文档正文，不解析来源是否已归档或升格。可见性只按目标分支：目标归档需显式包含，来源状态不隐藏已沉淀结论。两条读取均不写事件，非法/未知 ID 分别返回 `INVALID_ARGUMENT`/`NOT_FOUND`，归档拒绝不泄漏记录字段；仍为 schema v3，无新表、迁移或写入口。
- CLI `--json` 在领域结果上增加 `command`、`version`、`workspace`；人读输出完整打印摘要、空摘要占位和缺失引用占位，对归档拒绝给出相同领域错误信封，缺库不初始化。技能、工具参考、恢复提示、README 与架构/需求/兼容/开发文档已同步。

### 测试与文档

- 领域与 CLI 先加入正例和边界测试并因旧实现没有新入口而失败，再实现服务与终端；MCP 正例与技能工具面在实现后补齐，不记为先红后绿。CLI 首轮实现后的回归修正了测试夹具把活跃证据误放归档分支的问题，未放宽归档门禁。回归覆盖完整多行摘要/引用、空摘要与可空来源、隐藏归档及显式包含、来源归档/目标仍活跃、非法/未知 ID、只读快照、CLI 人读/JSON/缺库不初始化，以及 MCP 工具面/真实 stdio。Windows 非 MCP 335 passed，WSL2 完整 352 passed，发布与回填证据见[v0.36.0 发布验证记录](docs/evidence/v0.36.0-release-verification.md)。

## [0.35.0] - 2026-12-20

### 新增

- **直接查看两版文档的文本差异，不必并排读两份完整正文。** 新增领域方法 `TaskTree.doc_diff(document_id, from_revision=..., to_revision=..., context_lines=3, max_lines=80, include_archived=False)`、第 24 个只读 MCP 工具 `doc_diff` 和 CLI `task-tree diff <document-id> [path] --from-revision N --to-revision N`。它读取同一文档的两个修订，以 Python 标准库 `difflib.unified_diff` 返回带 `rN` 文件标签、增删行和上下文的文本差异；比较方向是 `from_revision` → `to_revision`，不要求修订号递增。
- 差异是逐行文本比较，不是语义 diff、审查结论或合并工具。`context_lines` 取 0–20、`max_lines` 取 1–500；`diff` 最多返回 `max_lines` 行，完整差异行数另存于 `total_lines`，并给出 `changed`、`returned_lines`、`omitted_lines`、`truncated`。相同修订或同文异号得到空差异；不等修订仍可能无文本差异。未知修订沿用 `NOT_FOUND`，非法参数沿用 `INVALID_ARGUMENT`，归档文档默认拒绝且不泄漏正文；显式 `include_archived=true` 才比较归档资料。仍为 schema v3，无新表、迁移、写入口或修订内容修改。
- CLI 的 `--json` 输出领域结果与 `command="diff"`、`version`、`workspace`；人读显示比较方向、修订号、上下文、差异行数和截断提示。`--from-revision` 与 `--to-revision` 缺少所需值时由 argparse 拒绝，即使带 `--json` 也返回结构化错误且不初始化缺失工作区。技能文档、工具参考与恢复提示同步说明差异容量和门禁边界。

### 测试与文档

- 先以失败的领域与 CLI 测试锁定缺失的 `doc_diff`，再实现服务与终端；MCP 正例与技能工具面在实现后补齐，不记为先红后绿。回归覆盖定向新增/删除、反向比较、同文异号、相同修订、修订缺失、上下文与最大行限制、截断计数、归档门禁及 CLI 人读/JSON 错误。Windows 非 MCP 331 passed，WSL2 完整 347 passed，发布与回填证据见[v0.35.0 发布验证记录](docs/evidence/v0.35.0-release-verification.md)。

## [0.34.0] - 2026-12-20

### 新增

- **让祖先路径直接指出当前摘要文档。** `TaskTree.node_get` 的 `ancestors` 每项新增 `summary_document`：祖先若有 `summary` 文档，这里给出该文档最新修订的元数据（`id`、`node_id`、`role`、`title`、`current_revision`、`content_sha256`、创建者与时间）；没有摘要则为 `null`。只拿到叶子 ID 的协作者可以立即找到最近的共享资料入口，再显式调用 `doc_get(document_id=...)`，不必逐节点读取寻找摘要。`material` 文档不会被选中；仅返回当前元数据，不返回正文。
- 归档祖先仍报告自身 `archived_at` 与摘要元数据，但默认读取摘要正文仍由所属分支的归档门禁拒绝，显式 `include_archived=true` 才可读取。CLI `show` 的 JSON 同步该字段，人读为每个带摘要的祖先追加 `Ancestor summary: ... -> 标题 (文档 ID), revision N`，不打印正文。仍为 23 个 MCP 工具、schema v3，不增表、迁移、写入或消息协议。

### 测试与文档

- 先以失败的领域与 CLI 测试锁定缺失的 `summary_document`，再实现服务、终端和 MCP 说明；随后补齐 MCP 协议层正例。覆盖最新修订标题、material 排除、无摘要为 null、元数据与节点文档列表一致、正文不泄漏、归档祖先仅报告元数据而正文仍受门禁。Windows 非 MCP 326 passed，WSL2 完整 342 passed，Ruff、格式与发布记录见[v0.34.0 发布验证记录](docs/evidence/v0.34.0-release-verification.md)。

## [0.33.0] - 2026-12-20

### 新增

- **读取一个节点时同时给出从主干到直接父节点的路径。** `TaskTree.node_get` 的返回值新增顶层 `ancestors` 数组，按根到父的顺序给出每个祖先的 `id`、`kind`、`title`、`archived_at`。无祖先的主干返回空数组；普通节点无需逐级再读父节点即可知道自己在哪条分支上。列表只含轻量元数据，不递归展开祖先的 children、文档、产出或沉淀，也不增加数据库查询参数。
- `archived_at` 只表示该祖先自身是否被显式归档，不表示从更上层继承的可见性；目标节点默认仍由既有归档门禁保护，只有 `include_archived=true` 才能查看归档路径。CLI `task-tree show` 的 JSON 原样带走该字段，人读在 `Parent` 后新增 `Ancestors:` 路径并以 `[branch; archived]` 标记自身归档的祖先。MCP 仍为 23 个工具、schema v3，无新表、迁移或写入口。

### 测试与文档

- 领域回归覆盖根节点空路径、多层根到父排序、字段集合、归档默认拒绝和显式包含时逐祖先归档标记；CLI 回归覆盖 JSON 与人读路径。技能、用户文档与验证记录同步；完整发布结果见[v0.33.0 发布验证记录](docs/evidence/v0.33.0-release-verification.md)。

## [0.32.0] - 2026-12-20

### 新增

- **让不可变修订 ID 成为可直接读取的入口。** 沉淀只保存 `source_doc_revision_id`，但 `doc_get` 原先必须先知道所属文档，再按编号或最新修订读取；追踪一条历史来源需要先找到节点并枚举修订目录。现在 `TaskTree.doc_get`、MCP `doc_get` 与 CLI 都接受修订 UUID：领域和 MCP 可用 `revision_id` 单独定位所属文档并读取当时正文，也可与匹配的 `document_id` 同用；两者指向不同文档时明确拒绝。`revision_no` 与 `revision_id` 互斥，缺选择器、非法 ID、未知修订沿用结构化 `INVALID_ARGUMENT`/`NOT_FOUND`，归档门禁仍按所属文档执行。
- 新增 CLI-only `task-tree revision <revision_id> [path]`，人读标题与 JSON `command="revision"` 明确区分入口；现有 `task-tree doc`、按修订号读取、返回的 `document`/`revision`/`latest_revision`/`is_latest`、排序分页、快照格式与只读事务不变。仍为 23 个 MCP 工具、schema v3，不新增表、迁移、写入口或修订内容修改能力。

### 测试与文档

- 领域、CLI 与 MCP 回归覆盖按 ID 单独读取、匹配双选择器、最新/历史修订、编号互斥、错配、未知/非法 ID、归档默认拒绝/显式包含、缺库不初始化及读取前后快照不变。领域先红后绿，CLI 与 MCP 回归随后补齐。完整命令、边界与发布记录见[v0.32.0 发布验证记录](docs/evidence/v0.32.0-release-verification.md)。

## [0.31.0] - 2026-12-20

### 新增

- **让树总览的续页游标绑定完整渲染上下文。** `tree_overview` 的 `next_cursor` 现在同时绑定规范化后的分支焦点或全项目模式、`max_depth`、`include_archived` 和 `dormant_after_days`。同一分支 ID 的大小写写法与调整后的 `limit` 仍可续页；改变焦点的存在或指向、深度、归档可见性、休眠阈值，或传入 v0.30 的概览游标与更早的通用游标，会返回 `INVALID_ARGUMENT`、`details.field=cursor`，要求从新视图第一页重读。此前仅校验焦点，改变其他选项后旧偏移会被静默用于新的节点序列或派生字段。
- 领域、CLI 与 MCP 复用既有的不透明范围游标编码与解码，不给响应增加字段，不改变节点顺序、深度零行为、过滤或脱敏规则。仍为 23 个 MCP 工具、schema v3，不新增表、迁移或写入口；`doc_revisions` 与 `event_list` 继续使用显式边界和方向。

### 测试与文档

- 先以失败测试锁定总览跨深度、归档与休眠选项复用游标的问题，再完成实现；MCP/CLI 回归覆盖变更选项拒绝、等价焦点与 `limit` 正例。Windows 非 MCP 319 passed，WSL2 完整 334 passed，Ruff 与格式检查通过。完整命令、边界、发布与宿主记录见[v0.31.0 发布验证记录](docs/evidence/v0.31.0-release-verification.md)。

## [0.30.0] - 2026-12-20

### 新增

- **让不透明续页游标拒绝被悄悄切换的查询范围。** `leaf_list` 的游标绑定规范化后的状态筛选、认领人、分支范围与归档选项；`search` 的游标绑定不区分大小写的查询词、规范化结果类型、分支范围与归档选项；`node_get` 的游标绑定节点、所属分节与归档选项，四个分节不能互用。`limit` 不属于查询范围，可在续页时调整。等价写法如 `status="open"` 与 `statuses=["open"]`、重复的等价类型或不同大小写的同一查询可继续同一序列；改变范围、换节点或分节、使用无法确认范围的旧游标则以 `INVALID_ARGUMENT`、`details.field` 指向相应游标参数拒绝，需从第一页重新读取。`tree_overview` 已绑定焦点，`doc_revisions` 与 `event_list` 使用修订号/序号边界及显式方向，不受此变更影响。
- 同步领域文档、CLI 帮助、MCP 参数描述与独立技能中的续页说明，避免消费者把跨筛选游标当作稳定结果。这是对现有不透明游标的范围约束；响应字段、分页顺序、权限与只读事务均不变，仍为 23 个 MCP 工具、schema v3，不增表、迁移或写入口。

### 测试与文档

- 先以失败测试锁定领域游标拒绝与跨分节隔离，再完成实现；新增 MCP 回归是在实现后补跑，不记作新增 MCP 用例先失败。Windows 非 MCP 318 passed，WSL2 完整 333 passed，Ruff 与格式检查通过。完整命令、边界、发布与宿主记录见[v0.30.0 发布验证记录](docs/evidence/v0.30.0-release-verification.md)。

## [0.29.1] - 2026-12-20

### 修复

- **补齐分支焦点的深度零与游标范围守卫。** `v0.29.0` 的说明允许焦点模式以 `max_depth=0` 只读分支头，并承诺续页游标受焦点约束，但实际领域校验仍要求至少 1，CLI/MCP 帮助也写 1–10，且通用游标仅携带偏移。`v0.29.1` 让未筛选主干仍要求 1–10，只有显式有效 `branch_id` 接受 0–10；`0` 只返回焦点节点、其后代不展开，`truncated_reasons` 为 `max_depth`，叶子计数均为零。概览专用游标绑定规范化焦点或“全项目”模式，跨焦点、主干/焦点互换以及缺少绑定信息的旧概览游标都以 `INVALID_ARGUMENT`、`details.field=cursor` 拒绝，需从头分页。其它列表的游标不变。
- 这是对已推送 `v0.29.0` 的诚实补丁，不改写原标签。焦点子树过滤本身在其标签中可用；但深度零、帮助文字与焦点绑定不能按原说明验收。CLI `overview --help` 与 MCP `tree_overview.max_depth` 描述已与真实行为对齐。仍为 23 个工具、schema v3、只读 SQLite，不增表或写路径。

### 测试与文档

- 安装标签产物复现深度零拒绝后，补齐领域、CLI 与 MCP 的深度零和跨范围游标回归；不把这些行为记作 `v0.29.0` 已交付。完整本地、发布、安装、宿主与真实树回填证据见[v0.29.1 发布验证记录](docs/evidence/v0.29.1-release-verification.md)。

## [0.29.0] - 2026-12-20

### 新增

- **从焦点分支读取有界子树，不必先导出整棵项目树。** `tree_overview` 在 Python 领域、CLI `overview --branch` 和 MCP 既有工具上新增可选 `branch_id`。焦点将从该分支开始，`max_depth` 相对焦点计深度，节点计数只覆盖选中子树；活动状态仍从已认领叶子向焦点传播。不传时保持项目根总览与既有调用方式；归档分支默认拒绝，显式包含归档时仍可查看，不存在的 ID 或非分支 ID 返回明确领域错误。分页游标、归档策略与休眠阈值沿用领域规则，续页时需重复焦点和选项。
- MCP 仍为 23 个工具，schema 仍为 v3，没有新增写入口或数据库迁移。

### 测试与文档

- 以测试覆盖领域、CLI 与 MCP 的焦点范围、相对深度、子树计数、分页、活动聚合和错误边界；完整本地结果、分发与宿主边界见[v0.29.0 发布验证记录](docs/evidence/v0.29.0-release-verification.md)。该标签实测不支持 `max_depth=0`，游标也未绑定焦点；两处缺口由 `v0.29.1` 修复，不能把原发布契约当作已兑现。

## [0.28.0] - 2026-12-20

### 新增

- **MCP 客户端也能读取脱敏审计时间线。** 新增第 23 个只读 MCP 工具 `event_list`，薄适配既有 `TaskTree.event_list`。支持 `limit`（默认 20，范围 1–100）、严格排他的 `before_seq`/`after_seq`、方向 `order`（`desc` 默认或 `asc`）、`since`/`until` 时间窗、`entity_type`/`entity_id`，以及 `event_type`/`event_types` 与 `event_actor`/`event_actors` 的单值或多值过滤。历史 actor 参数在 MCP 中显式命名为 `event_actor(s)`，避免与调用者身份混淆；它只过滤已记录的自述 actor 标签，不改变 MCP 写入身份。返回有序的脱敏事件元数据与方向化续页提示，不返回事件载荷；认领事件只显示叶子 ID，永不暴露原始认领 ID 或 fence。读取不写事件、文档、认领或任务；领域、CLI、schema v3、其他工具和写路径保持不变。

### 测试与文档

- 先以失败测试锁定 MCP 工具注册、只读注解、序列分页、方向、排他边界、时间窗、类型/actor 多值过滤、实体脱敏、非法参数与无写入，再实现并验证；真实 stdio 子进程还核对事件元数据可读而修订正文不泄露。同步版本标签、发布冒烟清单、独立技能参数速查与维护者文档。实际命令、产物、失败与边界见[v0.28.0 发布验证记录](docs/evidence/v0.28.0-release-verification.md)。

## [0.27.1] - 2026-12-20

### 修复

- **发布冒烟清单与真实工具面重新对齐。** `scripts/smoke_installed.py` 的 `EXPECTED_TOOLS` 漏掉了 `v0.27.0` 新增的只读 `doc_revisions`，导致安装后的 CLI 与 MCP stdio 握手虽成功，三平台 Release 工作流仍在工具清单断言处失败。补齐第 22 个工具，不改变安装版运行时、MCP 实现或客户端契约；`v0.27.0` 标签保持不可变，其 Release 失败记录保留在发布证据中。

### 测试与文档

- 在既有发布契约测试中从工具注册源码提取名称并核对冒烟清单：修正前真实失败，补齐后通过，避免新增 MCP 工具再次漏入发布验收。完整本地回归 WSL2 312 passed、Windows 非 MCP 301 passed，Ruff 与格式检查通过；补丁发布与安装与宿主边界见[v0.27.1 发布验证记录](docs/evidence/v0.27.1-release-verification.md)。

## [0.27.0] - 2026-12-20

### 新增

- **MCP 客户端也能读取修订目录。** 新增只读 MCP 工具 `doc_revisions`，使用既有领域 `TaskTree.doc_revisions`：`document_id` 必填，支持 `limit`（默认 20，范围 1–100）、严格排他边界 `before`/`after`、方向 `order`（`desc` 默认或 `asc`）与 `include_archived`（默认 `false`）。保留倒序 `next_before`、正序 `next_after`、有界空窗、末页游标与归档拒绝语义；返回修订元数据（含修订号、标题、内容 SHA-256 等），不读取或返回正文、正文片段，也不写修订、任务、认领或事件。MCP 工具面从 21 个增至 22 个，schema 仍为 v3，领域、CLI 与数据库不变。技能工具速查同步工具计数、参数、分页与仅元数据边界。

### 测试与文档

- 扩展现有 MCP 测试，覆盖工具注册与只读注解、默认倒序、正序定向切片、末页游标、非法参数、归档边界、正文与哈希不泄漏及数据库快照不变；真实 stdio 子进程覆盖写入标题与正文后经 MCP 正序分页，只返回元数据。同步版本元数据与维护者文档。该标签的 Release 工作流因安装冒烟清单漏列新工具而失败；标签不移动，由 `v0.27.1` 修复，完整记录见[v0.27.1 发布验证记录](docs/evidence/v0.27.1-release-verification.md)。

## [0.26.0] - 2026-12-20

### 新增

- **文档修订目录支持正序回放与定向续读。** 领域 `TaskTree.doc_revisions` 与 CLI `task-tree revisions` 新增可选 `order`/`--order`，只接受字符串 `desc`（默认，从新到旧）或 `asc`（从旧到新）；非字符串或未知方向返回 `INVALID_ARGUMENT` 并指向 `order`。新增可选 `after`/`--after` 作为修订号严格下界（最小 `0`），与既有 `before`（严格上界，最小 `1`）按 AND 在分页前组合；反向边界拒绝，相等为合法空窗。响应顶层回显 `order` 并新增 `next_after`：仅正序且还有匹配时非空，倒序的 `next_before` 与既有行为保持兼容；正序消费者复用边界并以页尾修订号继续，末页游标为 `null` 时仍应保留已读到的最高修订号。仍只读，无新 MCP 工具（仍 21 个）、表、schema 变更（仍 v3）、事件或写路径。
- **契约测试与同步文档。** 扩展现有修订目录测试，覆盖默认倒序兼容、正序完整回放、after=0、固定上界切片、末页游标、严格参数校验、CLI JSON/人读输出及读取前后业务数据不变。同步技能参考、入口文档与设计说明。

## [0.25.0] - 2026-12-20

### 修复

- **终端领域错误给出可操作的修正方式。** `leaves` 的 `--status` 与 `search` 的 `--type` 是可重复选项，多个值不应拼进一个参数。非法枚举值的人读错误在原有 `error [INVALID_ARGUMENT]` 后增加 `hint:`，说明逐值重复选项并给出示例；带 `--json` 的错误对象在相同场景下也携带同样的 `hint`。已有 `details.field`、错误码、消息和其他错误的既有 hint（若有）保留；`history` 的标签类型与 actor 是任意文本，不纳入枚举提示。CLI 的所有领域错误出口统一渲染，未改变领域与 MCP 参数校验、输出/分页语义、工具面（仍 21 个）、schema v3 或写路径。
- **契约测试与同步文档。** 新增独立契约测试覆盖状态与搜索类型的逗号误用、JSON 错误提示、通用参数错误不误报，以及 `history` 自由文本标签不被误伤。首轮测试曾错误假设 `history --type` 是枚举并期待失败，实测它接受任意标签文本；已撤回该假设并保留真实行为测试，未改变领域校验。验证见[v0.25.0 发布验证记录](docs/evidence/v0.25.0-release-verification.md)。

## [0.24.0] - 2026-12-20

### 修复

- **终端分页提示给出可执行的续读方式。** `leaves`、`overview` 和 `search` 在人读结果截断时明确提示复用原筛选条件与选项，并把上一页显示的游标作为 `--cursor` 传入。`show` 按子节点、文档、产出、沉淀四节分别给出 `--children-cursor`、`--docs-cursor`、`--outputs-cursor`、`--sediments-cursor`；`revisions` 的 `--before` 下一页提示补充复用其他选项的约束。原有游标行、机器可读 JSON、分页切片、领域 API、MCP 工具面（仍 21 个）、schema v3 和写路径不变。
- **契约测试与同步文档。** 测试先行，覆盖五个终端入口的精确提示，并断言没有下一页时（包括 `overview --max-depth` 仅按深度截断）不追加续读提示。验证见[v0.24.0 发布验证记录](docs/evidence/v0.24.0-release-verification.md)。

## [0.23.0] - 2026-12-20

### 修复

- **审计历史回执补齐上界。** 领域 `TaskTree.event_list` 与 CLI `task-tree history` 原本已按 `after_seq`/`before_seq` 过滤，但响应 `filters` 只回显下界，人读 `Filters` 也漏掉上界，照提示续读时难以核对原切片。现在 `filters.before_seq` 始终为生效的整数上界或 `null`，指定`--before` 时人读 `Filters` 同时显示 `after_seq` 与 `before_seq`。倒序翻页保留原下界并收紧上界；正序续读可以保留固定上界、只推进下界。响应格式增量新增一个键，不改变既有过滤、排序、游标、脱敏、只读边界、MCP 工具面（仍 21 个）、schema v3 或写路径。
- **契约测试与同步文档。** 先让既有精确回执断言在缺失字段上真实失败，再为新字段、双向分页边界复用及人读回执补测；领域历史套件 **75 passed**，后续本地与远端验证见[v0.23.0 发布验证记录](docs/evidence/v0.23.0-release-verification.md)。

## [0.22.0] - 2026-12-19

### 新增

- **只读审计历史支持正序回放。** 领域 `TaskTree.event_list` 与 CLI `task-tree history` 新增可选 `order`/`--order`，只接受字符串 `desc`（默认，从新到旧）或 `asc`（从旧到新）；非字符串、空值及未知方向均返回 `INVALID_ARGUMENT` 并指向 `order`。正序与既有 `after`/`before` 序号边界、脱敏实体、类型、actor、时间窗按原规则组合，先过滤再按所选方向分页。响应顶层新增 `order`；`next_before` 仅倒序且还有匹配时非空，`next_after` 仅正序且还有匹配时非空，`filters` 原键保持不变。正序消费者可复用筛选和边界，以 `next_after` 翻页并保存已返回的最大序号作为检查点；无更多匹配时游标为 `null`，不代表可以清空已保存的序号。仍只读，无新增 MCP 工具（仍 21 个）、表、schema 变更（仍 v3）、事件或写路径。
- **契约测试与同步文档。** 先以失败测试锁定领域和 CLI 的正序分页、边界续读、空窗、筛选与脱敏、无事件写入、严格参数错误、默认倒序兼容及人读提示，再实现并验证；同步技能参考、入口文档、需求、架构与开发说明。实测结果见[v0.22.0 发布验证记录](docs/evidence/v0.22.0-release-verification.md)。

## [0.21.0] - 2026-12-19

### 新增

- **审计历史支持按序号增量续读。** 领域 `TaskTree.event_list` 新增可选 `after_seq`，CLI `task-tree history` 新增 `--after SEQ`，仅返回序号严格大于下界的事件。`0` 可用于全量扫描；与 `--before`、类型、actor、实体和时间条件按 AND 在分页前组合；反向边界返回 `INVALID_ARGUMENT`，相等为合法空窗。`filters` 兼容追加 `after_seq` 或 `null`。向更早分页时保持同一下界，读完新事件切片后调用方再推进游标；`next_before` 只用于翻页。无新增 MCP 工具（仍 21 个）、表、schema 变更（仍 v3）、事件或写路径。
- **契约测试与同步文档。** 领域与 CLI 测试覆盖严格下界、`0`、等值空窗、反向与类型校验、跨页复用与组合筛选、不写事件和凭据不泄露；同步技能参考、入口文档、需求、架构与开发说明。详见[v0.21.0 发布验证记录](docs/evidence/v0.21.0-release-verification.md)。

## [0.20.0] - 2026-12-19

### 新增

- **只读审计历史可以限定时间窗。** 领域 `TaskTree.event_list` 新增可选 `since`/`until`，CLI `task-tree history` 新增 `--since`/`--until`，两端须为带显式 UTC 偏移的 ISO 8601 时间戳，统一归一为 UTC 毫秒精度（更细精度截断，响应带 `Z`）。窗口左闭右开：起点含、终点不含；单边窗口合法，`since > until` 返回 `INVALID_ARGUMENT`，两端相等返回合法空窗口。时间条件与序号、类型、actor 在 SQL 中按 AND 组合，已有脱敏实体过滤与分页边界保持不变；`filters` 兼容追加规范化的 `since`/`until` 或 `null`。无新增 MCP 工具（仍 21 个）、表、schema v3、事件或写路径。
- **契约测试与同步文档。** 领域、CLI、技能参考与文档契约测试覆盖偏移归一、毫秒截断、边界、单边、空窗、反向、无时区拒绝及与多值、实体条件组合；同步安装说明、入口文档、架构、开发说明、开发计划与技能工具参考。详见[v0.20.0 发布验证记录](docs/evidence/v0.20.0-release-verification.md)。

## [0.19.1] - 2026-12-19

### 变更

- **技能按需加载。** 常驻 `SKILL.md` 从 11,990 降至 9,876 个 UTF-8 字节。错误按需入口、`CLAIM_EXPIRED`/`FENCE_STALE`/`INVALID_CLAIM` 停写红线与修订冲突重读规则仍留在主文；逐错误码恢复动作继续由既有 `references/recovery.md` 说明，错误信封示例不再在每次加载时重复。
- **导出/导入细节移到按需参考。** `references/tools.md` 现在列出 CLI/Python 导出、Markdown 审阅和全新工作区恢复命令，并保留“不是 MCP 工具”、JSON 唯一可导入、活动凭证敏感、不覆盖已有工作区、快照不是实时热备等边界；主文保留明确请求与安全约束。
- **契约先红后绿。** `tests/test_skill.py` 将预算收紧到 10,000 字节，覆盖错误参考入口与快照文档分工。最终本地 WSL2 完整套件 **275 passed**，Windows 排除 `tests/test_mcp.py` 后 **265 passed**；无运行时、CLI、MCP 工具（仍 21 个）、schema v3 或写路径变化。详见[v0.19.1 发布验证记录](docs/evidence/v0.19.1-release-verification.md)。

## [0.19.0] - 2026-12-19

### 新增

- **终端审计历史可以按实体追查。** 领域 `TaskTree.event_list` 新增可选 `entity_type`/`entity_id`，CLI `task-tree history` 新增 `--entity-type`/`--entity-id`。过滤按响应中已脱敏的类型和 UUID 精确匹配，与既有类型、actor 过滤按 AND 组合，先过滤再按 `seq DESC` 分页。认领事件只显示其规范化的 `leaf`/叶子 UUID，不能用原始 `claim_id` 匹配；`entity_id` 必须是合法 UUID。`filters` 兼容追加两个键；MCP 仍 21 个工具，schema 仍为 v3，不增加写路径或事件。
- **先失败后通过的契约测试与文档。** 领域、CLI、归档历史与参数错误覆盖，同步技能和设计文档。详见[v0.19.0 发布验证记录](docs/evidence/v0.19.0-release-verification.md)。

## [0.18.0] - 2026-12-19

### 新增

- **搜索可以限定在一个分支子树。** 领域 `TaskTree.search(..., branch_id=None)`、MCP 既有只读 `search` 的可选 `branch_id` 与 CLI `task-tree search --branch` 只保留该分支自身及所有后代节点的命中，可用于从大型项目树中只查看某个中等任务的资料与成果。范围过滤与既有 `types`/`--type` 取交集，先过滤后再计算 `total_matches`、截断标记和游标分页；不存在的分支返回 `NOT_FOUND`，非分支返回 `INVALID_NODE_KIND`，归档分支默认返回 `ARCHIVED`，显式 `include_archived=true` 仍不越出所选子树。响应 `filters.branch_id` 记录范围，只读、有界摘要与凭据隐藏不变。
- **契约测试与同步文档。** 领域、CLI 与 MCP 测试覆盖直属及更深后代命中、兄弟分支排除、类型交集、分页与总数只计算范围内结果、非法范围和归档边界；同步 SKILL、工具参考、架构、开发说明与入口状态。测试先行失败后通过；不新增 MCP 工具（仍 21 个）、表、SQLite schema v3、事件或写路径。最终本地 WSL2 完整套件 **263 passed**（CPython 3.10.12），Windows 排除 `tests/test_mcp.py` 后 **253 passed**（CPython 3.15.0），Ruff 与格式检查通过。详见[v0.18.0 发布验证记录](docs/evidence/v0.18.0-release-verification.md)。

## [Unreleased]

### 文档与维护

- **中英双语、面向新读者的 README**：将首页 `README.md` 改为英语默认入口，并新增内容等价的 `README.zh-CN.md`。两版都先讲清“是什么、核心概念、安装并使用”，再给第一次与 Agent 协作的提示词、常用命令和诚实的安全边界；逐版本发布流水不再堆在首页，历史仍保留在本变更记录、旧 Git 历史与验证证据中。`docs/README.md` 增加双语入口，`tests/test_docs_contract.py` 同时校验两版当前版本、MCP 工具数、对应入门章节、关键命令与相互链接。仅改文档与测试，不改运行时、包版本、MCP 工具面（21 个）、schema v3、写路径或宿主安装；Windows 非 MCP 回归 **244 passed**、Ruff 与格式检查、锁一致性、差异检查通过，wheel 构建成功并确认元数据包含新的英文首页说明。详见[双语 README 改造与验证记录](docs/evidence/v0.16.1-bilingual-readme.md)。
- **三系统 CI 与发布矩阵**：CI 由 Linux/Windows 四组扩展到 Linux/macOS/Windows × Python 3.10/3.14 六组阻断作业。Release 的 `build` 变为 Ubuntu/Windows/macOS 矩阵：各系统运行同栈测试、构建 wheel/sdist、在独立干净 venv 安装并做 CLI+MCP stdio 冒烟，再通过支持附加启动参数的发布冒烟脚本以 `uvx --from <本地 wheel>` 重跑；上传 `task-tree-linux`、`task-tree-windows`、`task-tree-macos` 三个 OS 命名 artifact。条件式 PyPI 发布只下载 Linux 规范产物，开关、environment 与 OIDC 边界不变；无运行时接口、schema 或包版本变化。公开实跑验证了三系统 6 个 CI 单元、Release 三平台构建/隔离安装/CLI+MCP/uvx 冒烟和三个产物；首次 release 冒烟暴露相对启动路径问题并修正后通过，详见[三系统 CI 与发布矩阵验证记录](docs/evidence/v0.16.1-three-system-matrix.md)。
- **再次刷新共享主干摘要**：`v0.13.0` 发布后核对真实项目主干，发现其仍停留在 `v0.12.0` 状态（r4）；获授权维护者通过 `doc_revise(base_revision=4)` 以 CAS 更新为 r5（1914 字符，正文 SHA-256 `375e2072…fdd735`），保留 r1–r4。用已安装的只读 `doc`/`revisions` 回查最新 r5、历史 r4 与修订目录 `5,4,3,2,1`，读取前后数据库摘要一致。该维护不改包版本、运行时代码、工具面、schema、标签或宿主入口，详见[v0.13.0 发布验证记录](docs/evidence/v0.13.0-release-verification.md)。
- **共享主干摘要发布后保鲜**：真实项目树的主干摘要在 `v0.12.0` 发布后仍把 `v0.3.0`、20 个工具和活动认领增强写成现状。维护者已通过 `doc_revise` 以 CAS 基准修订 3 更新到修订 4，保留全部旧修订；只读 `doc` 与 `revisions` 核对最新/旧修订号、SHA-256、正文与历史顺序，读取前后数据库摘要不变。AGENTS、CONTRIBUTING、开发说明与开发计划补充发布收尾约定，并新增文档契约测试锁定四处入口；不改运行时、MCP 工具面（21 个）、schema v3、包版本或 PyPI 状态，不重装宿主。详见[v0.12.0 共享主干摘要维护记录](docs/evidence/v0.12.0-trunk-summary-refresh.md)。
- 维护后本地回归为 WSL2 完整 **199 passed**、Windows 排除 `tests/test_mcp.py` 后 **189 passed**；`v0.12.0` 发布时的 198/188 记录保留在历史证据中。
- **跨系统工作树护栏与测试口径对齐**：修正 `docs/development.md` 继续把 `v0.13.0` 的 210/200 写成“当前”的漂移，当前记录对齐到 `v0.16.1` 发布后的 WSL2 **253 passed**、Windows 非 MCP **243 passed**。AGENTS、CONTRIBUTING 与开发说明新增 Windows/WSL 共用同一工作树的 `.venv` 护栏：根环境只属于一个系统，WSL 使用仓库外隔离环境，不要调用共享 `.venv/bin/python` 或在 WSL 运行会改写根 `.venv` 的 `uv sync`/`uv run`。既有文档契约测试先真实失败（210 != 253）后通过；不改运行时、包版本、标签或宿主。详见[v0.16.1 之后贡献者环境护栏验证记录](docs/evidence/v0.16.1-contributor-env-guard.md)。

## [0.16.2] - 2026-12-19

### 打包与元数据

- **按 PEP 639 发布许可证元数据**：`pyproject.toml` 从旧式 `license = { text = "Apache-2.0" }` 迁移为标准 SPDX 表达式 `license = "Apache-2.0"`，显式声明 `license-files = ["LICENSE"]`，将构建后端最低版本提升到 `hatchling>=1.26`，并删除与新标准重复的旧许可证 classifier。构建出的 wheel 元数据同时带有 `License-Expression: Apache-2.0` 与 `License-File: LICENSE`，sdist 继续携带 `LICENSE`。
- **防回归契约测试**：新增 `tests/test_package_metadata.py`，仅用标准库检查 SPDX 声明、许可证文件声明和 Hatchling 版本下限，并校验仓库 `LICENSE` 是 Apache License 2.0。测试先真实失败，实现后通过；运行时行为、领域接口、MCP 工具面（21 个）、schema v3、写路径与已发布标签均未改动。完整验证见[v0.16.2 发布验证记录](docs/evidence/v0.16.2-release-verification.md)。

## [0.16.1] - 2026-12-18

### 文档与修复

- **校准当前状态到真实实现**：当前安装标签、版本状态与开发计划推进重点统一到 `v0.16.1`；`v0.16.0` 及其之前发布的功能、标签与证据保持原样。运行时代码没有行为变化，MCP 工具仍为 21 个、schema 仍为 v3、写路径未改。
- **纠正事件历史的读取与脱敏边界**：领域 `event_list` 的 SQL 会读取 `payload_json`，仅对认领类事件解析其中的非秘密 `leaf_id`；响应白名单永不返回该列，因此不会输出任意载荷、`claim_id`、fence 或正文。文档此前把“结果不返回载荷”误写成“SQL 不读取或投影该列”，本版修正并统一当前签名、多值筛选与脱敏说明。
- **清理入口文档漂移**：删除 AGENTS 当前阶段重复的 `v0.13.0` 搜索类型分面说明；修正文档索引中重复的编号与遗漏版本；新增文档契约测试锁定安装标签、开发计划“当前”版本、重复句，以及架构/开发文档中的 `event_list` 签名与载荷读取边界。

### 验证

- 新增契约测试先真实失败（3 failed、3 passed）后修复通过；本地 WSL2 完整套件 **253 passed**、Windows 排除 `tests/test_mcp.py` 后 **243 passed**，Ruff 检查、格式检查与 `uv lock --check` 通过。标签构建安装、远端 CI/Release 和 Claude Code/Codex 只读验证结果记录在 [v0.16.1 文档校准记录](docs/evidence/v0.16.1-doc-truth-verification.md)。

## [0.16.0] - 2026-12-18

### 修复

- **兑现历史审计的多值筛选承诺**：`task-tree history` 的 `--type`、`--actor` 改为可重复。`v0.15.0` 的参考文档已声明可重复，但实际重复传参时只有一个值生效；本版使同一维度的多个值按 OR 匹配，类型与 actor 两维按 AND 组合，先去重并在分页前过滤，同时保留倒序、`before_seq` 游标与脱敏白名单。
- **领域契约可组合而不破坏兼容**：`TaskTree.event_list` 新增可选 `event_types`/`actors`，与对应旧单值参数互斥；单值参数仍可用。返回的 `filters` 保留 `type`/`actor`（旧单值或 `null`），并始终提供规范化的 `types`/`actors` 数组（旧单值对应单项数组）。CLI 保留 `--type`/`--actor` 传入顺序并去重，领域集合输入按字典序规范化；非法集合、未知标签语法、多维冲突均在查询前返回结构化 `INVALID_ARGUMENT`。

### 验证

- 自动化覆盖单值兼容、重复参数与领域集合、OR/AND 组合、去重、无匹配值、空集合、非列表/非字符串、超长/多行/空标签、互斥参数、过滤后分页、脱敏边界及 CLI 重复参数传递；新增测试先真实失败（19 failed、19 passed）后通过。`0.16.0` 本地回归为 WSL2 完整套件 **250 passed**、Windows 排除 `tests/test_mcp.py` 后 **240 passed**；Ruff 检查/格式与 `uv lock --check` 通过。标签构建、远端 CI/Release、双宿主只读同步证据见 [v0.16.0 发布验证记录](docs/evidence/v0.16.0-release-verification.md)。

## [0.15.0] - 2026-12-18

### 新增

- **终端只读审计时间线**：新增只读领域查询 `TaskTree.event_list` 与 CLI-only `task-tree history [path]`，按 `seq` 从新到旧列出事件类型、声称的操作者标签、实体类型/ID 与时间。支持 `--limit`（默认 20，1–100）、`--before N`、精确 `--type`/`--actor` 与 `--json`；先过滤再分页，游标稳定。
- **最小披露边界**：事件载荷不参与返回投影；认领类事件只把实体规范化为叶子引用，不返回 `claim_id`、fence、载荷原文或任务正文。`actor` 是事件记录的标签而非认证身份或实时在线状态。只查询、不写事件或任务，不初始化缺库；归档工作区仍可审计。不新增 MCP 工具（仍 21 个）、表、schema v3、状态机或写路径。
- **技能与文档同步**：`SKILL.md`（保持低于 12000 字节上限）、`references/tools.md`、README、AGENTS、架构/需求/计划/兼容/开发说明与成功响应示例版本同步为 `0.15.0`；测试 `test_event_history.py` 与技能文档契约覆盖白名单脱敏、过滤分页、归档/缺库和 CLI 参数。

### 验证

- 新增/扩展领域、CLI、文档与技能测试先失败后通过；`0.15.0` 本地回归为 WSL2 完整套件 **233 passed**、Windows 排除 `tests/test_mcp.py` 后 **223 passed**；Ruff、格式与 `uv lock --check` 通过。
- 标签构建、隔离安装、远端 CI/Release、本机 Claude Code/Codex 用户级技能/MCP 同步及只读验证见 [v0.15.0 发布验证记录](docs/evidence/v0.15.0-release-verification.md)；PyPI 上传仍 skipped。

## [0.14.0] - 2026-12-18

### 新增

- **终端工作队列多状态筛选**：领域 `TaskTree.leaf_list` 新增可选 `statuses` 列表，MCP 同一 `leaf_list` 工具新增同名可选数组，CLI `task-tree leaves` 的 `--status` 改为可重复。只接受 `open`、`in_progress`、`blocked`、`done`、`dropped`，去重后按固定顺序规范化；与 `claimed_by`、`branch_id` 条件按 AND 组合，并在分页切片前过滤。`status` 与 `statuses` 并用、空列表/非列表或未知值返回 `INVALID_ARGUMENT`。旧单 `status` 仍可用，旧 `filters.status` 与无 `statuses` 的 JSON 语义保持兼容；`filters.statuses` 始终返回规范化数组（旧单状态为其单项数组）。CLI 单状态仍输出 `status=...`，多状态显示 `statuses=...`。不新增 MCP 工具（仍 21 个）、表、schema（v3）、事件或写路径。
- **技能与文档同步**：`SKILL.md`（低于 12000 字节上限）及 `references/tools.md` 说明多状态参数、去重规范化、AND 组合与先过滤再分页，成功响应示例版本同步为 `0.14.0`。

### 验证

- 扩展 `tests/test_leaf_list.py`、`tests/test_cli_leaves.py`、`tests/test_mcp.py` 与 `tests/test_skill.py`，并通过文档契约，覆盖多状态去重/固定顺序、AND 组合、跨页、非法参数、旧单状态兼容和只读边界；先真实失败后通过。`0.14.0` 本地回归为 WSL2 完整套件 **211 passed**、Windows 排除 `tests/test_mcp.py` 后 **201 passed**； Ruff、格式与 `uv lock --check` 通过。
- 标签构建、隔离安装、远端 CI/Release、本机 Claude Code/Codex 用户级技能与 MCP 同步及只读验证见 [v0.14.0 发布验证记录](docs/evidence/v0.14.0-release-verification.md)；PyPI 上传仍 skipped。

## [0.13.0] - 2026-12-18

### 新增

- **搜索类型分面**：领域 `TaskTree.search` 新增可选 `types`；MCP 同一个 `search` 工具新增可选 `types` 数组；CLI `task-tree search` 支持可重复的 `--type TYPE`。仅接受 `node`、`document`、`output`、`sediment`，重复值去重并按 `node → document → output → sediment` 固定顺序规范化；省略或 `null` 为四类全选，空集合、未知值或错误类型返回 `INVALID_ARGUMENT`（`types`）。类型过滤在分页切片前执行，`total_matches`、`truncated` 与 `next_cursor` 只针对所选类型；归档过滤、大小写不敏感匹配、有界片段与只读语义保持兼容。默认 CLI 人读输出不变，有过滤时显示 `Filters`；`--json` 和领域响应包含规范化 `types`。不新增 MCP 工具（仍 21 个）、表、schema（v3）、事件或写路径。
- **技能参考同步**：`SKILL.md`（低于 12000 字节上限）与 `references/tools.md` 说明 `types`/`--type`、合法值、去重规范化、先过滤再分页和错误边界；成功响应示例版本同步为 `0.13.0`。文档与技能契约测试先真实失败后通过。

### 验证

- `tests/test_cli_search.py` 扩展覆盖领域、MCP 与 CLI 类型过滤、非法值、去重与固定顺序、分页前过滤、默认全选/归档过滤兼容、只读业务数据不变和 JSON `types`；WSL2 完整套件 **211 passed**（含真实 stdio MCP），Windows 排除 `tests/test_mcp.py` 后 **201 passed**；Ruff、格式与 `uv lock --check` 通过。
- 标签构建、隔离安装、远端 CI/Release、本机 Claude Code/Codex 用户级技能与 MCP 同步及只读验证见 [v0.13.0 发布验证记录](docs/evidence/v0.13.0-release-verification.md)；PyPI 上传仍 skipped。

## [0.12.0] - 2026-12-18

### 新增

- **CLI-only 终端只读修订目录 `task-tree revisions <document_id> [path]`**：新增只读领域查询 `TaskTree.doc_revisions`，接收 `document_id`、`limit`（默认 20，1–100）、可选上界 `before`（≥1）与 `include_archived`，按修订号从新到旧返回修订元数据与 `next_before`；字段不含正文，不写任务或事件。CLI 默认显示文档身份、最新修订号与有限元数据行，支持 `--limit`、`--before`、`--include-archived` 与 `--json`；归档、缺库与参数错误沿用领域边界，不初始化、不认领、不创建或修改修订。MCP 工具面保持 21 个、schema v3，写路径未改。
- **技能参考同步**：`SKILL.md`（11999 字节）与 `references/tools.md` 说明 `revisions` 的命令、参数、分页、JSON 输出及只读/归档边界，明确它不是 MCP 工具、不返回正文；成功响应示例版本同步为 `0.12.0`。

### 验证

- 新增 `tests/test_cli_revisions.py`（4 个测试）与 `test_skill_documents_terminal_revision_listing`，两者先真实失败后通过；覆盖领域与 CLI 分页、字段白名单、归档、非法参数、缺库不初始化及读取前后业务数据不变。`0.12.0` 本地回归为 WSL2 完整套件 **198 passed**、Windows 排除 `tests/test_mcp.py` 后 **188 passed**；Ruff、格式与 `uv lock --check` 通过。
- 发布与宿主验证结果见 [v0.12.0 发布验证记录](docs/evidence/v0.12.0-release-verification.md)；PyPI 上传仍 skipped。

## [0.11.0] - 2026-12-18

### 新增

- **CLI-only 终端只读文档阅读 `task-tree doc <document_id> [path]`**：复用领域 `doc_get`，默认读取最新修订，`--revision N` 读取指定历史修订；人读输出文档/节点/角色、修订号与是否最新、Revision ID、标题、创建者/时间、正文 SHA-256、可选备注与完整正文。归档分支中的文档默认拒绝，显式 `--include-archived` 才可读取；缺库返回 `NOT_FOUND` 而不初始化，省略路径时读 `TASK_TREE_WORKSPACE` 或当前目录。支持 `--json`；只读取一个已存在修订，不认领、不创建或改写文档、不写任务或事件。MCP 工具面保持 21 个，schema 仍为 v3，服务层、MCP 注册表、既有领域字段、状态机与写路径不变。
- **技能参考同步**：`SKILL.md` 与 `references/tools.md` 说明 `doc` 的命令、参数、正文与 JSON 输出、归档与只读边界，明确它是终端命令而不是 MCP 工具；成功响应示例版本同步为 `0.11.0`。

### 验证

- 新增 `tests/test_cli_doc.py`（3 个测试）：覆盖最新/历史修订 JSON 与领域 `doc_get` 逐字段一致、读取前后业务数据不变、归档默认拒绝与显式包含、未知文档/修订与非法参数、缺库不初始化、错误信封及人读的标题/正文/备注/摘要。`tests/test_skill.py` 的新契约测试先真实失败，更新技能文档后通过。`0.11.0` 本地回归为 WSL2 完整套件 **193 passed**、Windows 排除 `tests/test_mcp.py` 后 **183 passed**；Ruff、格式与 `uv lock --check` 通过。
- 标签产物摘要、隔离安装与真实 MCP stdio 冒烟、远端 CI/Release、WSL2 全局安装及维护者本机 Claude Code/Codex 用户级技能同步与只读 `doc` 验证见[v0.11.0 发布验证记录](docs/evidence/v0.11.0-release-verification.md)。PyPI 上传仍 skipped。

## [0.10.0] - 2026-12-18

### 新增

- **CLI-only 终端只读节点上下文 `task-tree show <node_id> [path]`**：复用领域 `node_get`，显示单个可见分支或叶子的字段、有效状态、活动认领人/到期时间（不含凭据）、来源更新、子节点、文档元数据、产出与沉淀。四节各支持 `--children-limit`/`--docs-limit`/`--outputs-limit`/`--sediments-limit`（默认 50/50/20/20，范围 1–100）与独立 `--<section>-cursor`，另有 `--include-archived` 和 `--json`。不返回文档正文、不替代 `doc_get`；只查询，不认领、不续租、不写任务或事件；缺库返回 `NOT_FOUND` 而不初始化，已有库仍执行正常迁移检查。MCP 工具面保持 21 个，schema 仍为 v3，服务层、MCP 注册表、既有领域字段、状态机与写路径不变。
- **技能参考同步**：`SKILL.md` 与 `references/tools.md` 说明 `show` 的命令、参数、分页提示、JSON 输出与只读/归档/凭据边界，明确它是终端命令而不是第 22 个 MCP 工具；同步包版本与锁文件。

### 验证

- 新增 `tests/test_cli_show.py`（5 个测试）：覆盖主干/叶子字段与文档元数据、活动认领摘要、归档默认隐藏与显式包含、四节上限与游标、人读与单对象 JSON、环境变量路径、缺库不初始化、错误信封与读取前后业务表不变。`tests/test_skill.py` 的新契约测试与 CLI 测试先真实失败，更新 SKILL/参考后通过。`0.10.0` 本地回归为 WSL2 完整套件 **189 passed**、Windows 排除 `tests/test_mcp.py` 后 **179 passed**，Ruff、格式与 `uv lock --check` 通过。
- 候选/标签 wheel 与 sdist 摘要、隔离安装和真实 MCP stdio 冒烟、远端 CI/Release、WSL2 全局安装及维护者本机 Claude Code/Codex 用户级技能同步和只读 `show` 验证见[v0.10.0 发布验证记录](docs/evidence/v0.10.0-release-verification.md)。PyPI 上传仍 skipped。

## [0.9.1] - 2026-12-18

### 修复

- **技能参考成功响应示例版本漂移**：`v0.9.0` 发布证据披露 `skills/task-tree/references/tools.md` 的通用成功响应示例仍写 `meta.version: 0.8.0`，与运行时 `0.9.0` 不一致。现改为当前版本 `0.9.1`，包版本同步升至 `0.9.1`。没有新增 MCP 工具、schema、CLI 或领域行为；MCP 工具面仍 21 个，schema 仍 v3，写路径不变。

### 验证

- `tests/test_skill.py` 新增成功响应版本契约测试，解析 `references/*.md` 中所有 `ok: true` 且 `meta.server="task-tree"` 的 JSON 示例，要求 `meta.version` 与 `task_tree.__version__` 一致。测试先行真实失败（旧示例 `0.8.0` 对运行时 `0.9.0`），同步版本号与示例后通过；开发环境完整套件 WSL2 **183 passed**、Windows 非 MCP **173 passed**，Ruff、格式与 `uv lock --check` 通过。
- 标签 wheel/sdist 摘要、隔离安装与真实 MCP stdio 冒烟、远端 CI/Release、WSL2 全局安装，以及本机 Claude Code/Codex 用户级技能同步与示例读取验证见[v0.9.1 发布验证记录](docs/evidence/v0.9.1-release-verification.md)。PyPI 上传仍 skipped。

## [0.9.0] - 2026-12-18

### 新增

- **CLI-only 终端只读知识检索 `task-tree search <query> [path]`**：复用 `TaskTree.search` 在节点标题/说明、当前文档修订、产出与沉淀摘要中做不区分大小写的 Unicode 检索，返回有界摘要、类型、所属节点与稳定游标分页。支持 `--limit`（默认 20，1–50）、`--cursor`、`--include-archived` 与 `--json`；默认隐藏归档内容。只查询，不认领、不续租、不写任务或事件；缺库返回 `NOT_FOUND` 且不初始化，已有库仍执行正常迁移检查。MCP 工具面保持 21 个且不新增工具，schema 仍为 v3，既有领域字段、状态机与写路径不变。
- **技能参考同步**：`SKILL.md` 与 `references/tools.md` 说明 `search` 的命令、参数、人读/JSON 输出与只读边界，明确它是终端命令而不是第 22 个 MCP 工具；更新技能文档契约测试锁定宿主可见说明。

### 验证

- 新增 `tests/test_cli_search.py`（11 个测试）：覆盖节点/文档/产出/沉淀四类命中、Unicode 大小写折叠、归档默认隐藏与显式包含、游标分页无重漏、人读/JSON 与环境变量路径、查询和分页参数校验、缺库不初始化、错误信封以及读取前后数据库业务表不变。`0.9.0` 本地回归为 WSL2 完整套件 **182 passed**、Windows 排除 `tests/test_mcp.py` 后 **172 passed**，Ruff、格式与 `uv lock --check` 通过。
- 候选与标签 wheel/sdist 摘要、全新 venv 安装与真实 MCP stdio 冒烟、四组 CI、标签 Release、WSL2 全局安装以及维护者本机 Claude Code/Codex 用户级技能同步和只读复测结果见[v0.9.0 发布验证记录](docs/evidence/v0.9.0-release-verification.md)。PyPI 上传仍 skipped。

## [0.8.0] - 2026-12-18

### 新增

- **CLI-only 终端只读树总览 `task-tree overview [path]`**：复用领域 `tree_overview` 的可见节点骨架、归档/休眠、活动认领摘要、稳定分页与截断原因，默认按真实父子关系缩进输出人读树，并支持 `--json`、`--max-depth`、`--limit`、`--cursor`、`--include-archived`、`--dormant-after-days`。只查询，不认领、不续租、不写任务或事件；缺库返回 `NOT_FOUND` 而不初始化，已有库仍执行正常迁移检查。MCP 工具面保持 21 个且不新增工具，schema 仍为 v3，既有字段、状态机与写路径不变。
- **技能参考同步**：`SKILL.md` 与 `references/tools.md` 说明 `overview` 的命令、参数、人读/JSON 输出与只读边界；更新技能文档契约测试锁定宿主可见说明，不把该 CLI 误写成第 22 个 MCP 工具。

### 验证

- 新增 `tests/test_cli_overview.py`（10 个测试）：覆盖按真实父子关系缩进、页外父节点作为独立根、归档/休眠/活动认领/阻塞标记、参数校验范围、游标分页、环境变量路径、单对象 JSON、错误信封、缺库不初始化与读取前后任务库不变；`0.8.0` 本地回归为 WSL2 完整套件 **170 passed**、Windows 排除 `tests/test_mcp.py` 后 **160 passed**，Ruff、格式与 `uv lock --check` 通过。
- 候选与标签 wheel/sdist 摘要、全新 venv 安装与真实 MCP stdio 冒烟、四组 CI、标签 Release、WSL2 全局安装以及维护者本机 Claude Code/Codex 用户级技能同步和只读复测结果见[v0.8.0 发布验证记录](docs/evidence/v0.8.0-release-verification.md)。PyPI 上传仍 skipped。

## [0.7.1] - 2026-12-18

### 修复

- **补齐宿主可见技能文档中的只读 CLI `task-tree leaves`**：`v0.7.0` 已交付终端工作队列，但 `SKILL.md` 与 `references/tools.md` 没有说明它，Claude Code 与 Codex 的真实只读验收都得到 `cli_leaves_documented=no`。本补丁在技能入口提示该只读命令，并在工具参考补充筛选、稳定分页、`--json` 信封、缺库和“不认领、不写入”的边界；`SKILL.md` 压缩后为 11992 字节，低于既有 12000 字节上限。
- **增加技能文档契约测试**：`tests/test_skill.py` 锁定技能正文与工具参考必须说明 `leaves` 及其参数、JSON/非写边界；该测试在补丁前失败、修复后通过。本版不改运行时代码、MCP 工具面（仍为 21 个且无新增工具）、schema v3、状态机、写路径或宿主支持结论，也不改写已发布的 `v0.7.0` 标签。

### 验证

- `0.7.1` 本地回归为 WSL2 完整套件 **159 passed**、Windows 排除 `tests/test_mcp.py` 后 **149 passed**，Ruff、格式与 `uv lock --check` 通过；提交 `ba18901` 的四组 CI 与 tag `v0.7.1` 的 Release workflow 成功（PyPI job skipped）；维护者全局安装标签产物并同步技能后，Claude Code `2.1.351` 与 Codex CLI `0.178.0-alpha.5` 的只读复测均加载 `0.7.1` 技能与 MCP 并报告 `cli_leaves_documented=yes`。完整结果见[v0.7.1 发布验证记录](docs/evidence/v0.7.1-release-verification.md)。

## [0.7.0] - 2026-12-18

### 新增

- **CLI-only 终端工作队列 `task-tree leaves [path]`**：复用 `leaf_list` 的有效状态、认领人、分支子树与归档过滤语义，提供有限行的人读视图、`--json` 单对象、稳定分页与错误信封。它只查询，不认领、不续租、不写产出或事件，输出不含 `claim_id`/fence；缺库时不初始化。MCP 工具面保持 21 个、schema 仍为 v3，既有字段、状态机与写路径不变。

### 验证

- 新增 `tests/test_cli_leaves.py`（8 个测试）；覆盖状态/认领人/分支/归档筛选、分页与截断提示、人类与 JSON 输出、错误信封、只读与缺库不初始化；`0.7.0` 发布回归为 WSL2 完整套件 **158 passed**、Windows 排除 `tests/test_mcp.py` 后 **148 passed**，Ruff、格式与 `uv lock --check` 通过。
- 已构建本地候选 wheel/sdist，并在全新 WSL2 venv 安装 wheel 后通过带版本断言的 21 工具 MCP stdio 冒烟；安装版 `leaves` 对真实项目输出有限行队列与 8 条匹配 JSON，读取后任务库 SHA-256 仍为 `d81316a616c79dc43e426b76a7a390a3bcc707b05f3064d7b59f8fc0d9c0f5bd`。候选产物摘要、输出文件哈希与发布记录见[v0.7.0 发布验证记录](docs/evidence/v0.7.0-release-verification.md)。
- 发布提交 `79d417f` 的四组 [CI run 50127342131](https://github.com/ayukyo/task-tree/actions/runs/50127342131) 全部通过；annotated tag `v0.7.0` 的 [Release run 50127918865](https://github.com/ayukyo/task-tree/actions/runs/50127918865) 构建/安装冒烟成功、PyPI job skipped（仍未上传）。维护者已在 WSL2 全局安装该标签的 `0.7.0`，把完整 SKILL 同步到 Claude Code `2.1.351` 与 Codex CLI `0.178.0-alpha.5` 用户级目录；两宿主都真实加载技能并调用用户级 MCP，但技能没有说明 `leaves`，最终都报告 `cli_leaves_documented=no`。因此本版宿主文档同步不完整，补丁见 `0.7.1`，完整记录见[v0.7.0 发布验证记录](docs/evidence/v0.7.0-release-verification.md)。

## [0.6.0] - 2026-12-18

### 新增

- **只读工作区诊断 `task-tree doctor [path] [--json]`**：CLI-only 排障入口，直接以 SQLite 只读连接检查已有工作区的目录、数据库、schema、`integrity_check`、外键和唯一项目主干，并报告分支、叶子、归档节点计数。旧 schema 是 warning，高于支持版本或无 schema 是 error；健康/warning 退出 0，有 error 退出 1。它不初始化、不迁移、不修复、不写任务或认领；MCP 工具面保持 21 个、schema 仍为 v3，既有字段、状态机和写路径不变。活动 WAL 下只读连接可能更新 SQLite 共享内存边车，不承诺文件系统零副作用，任务库内容不变。

### 验证

- 新增 `tests/test_doctor.py`（11 个测试，含 CLI 子进程内部测试）；覆盖健康库、缺失工作区、未初始化、旧 schema、无 schema、过高 schema、损坏库、完整性与项目异常、只读连接不创建/迁移且任务数据不变、CLI 文本/JSON 输出与退出码。`0.6.0` 本地回归为 WSL2 完整套件 **150 passed**、Windows 排除 `tests/test_mcp.py` 后 **140 passed**，Ruff、格式与 `uv lock --check` 通过。
- 本地候选 wheel 安装到全新 WSL2 venv 后通过带版本断言的 21 工具 MCP stdio 冒烟；安装版对真实项目执行 `doctor --json` 返回 `ok=true/status=healthy`、6 项检查通过、schema v3、8 分支/10 叶子/1 归档节点，前后任务库 SHA-256 相同。候选产物摘要及通过真实 CLI/MCP 的安装验证见[v0.6.0 发布验证记录](docs/evidence/v0.6.0-release-verification.md)。
- 发布准备提交 `f439c2a` 的四组 GitHub Actions CI（run `50120600773`）通过；annotated tag `v0.6.0` 触发 Release run `50121063866`，标签产物的构建/安装冒烟成功，PyPI job `skipped`。维护者从该标签干净构建并在 WSL2 用 `uv tool install` 安装 `0.6.0`，`doctor --json` 对真实项目报告 healthy 且前后任务库哈希不变；完整 SKILL 同步到 Claude Code 与 Codex 用户级目录，两宿主分别真实加载技能、通过既有用户级 MCP 连接并完成只读 `tree_overview`，均返回 `meta.version=0.6.0` 与同一真实项目。该验证仅覆盖安装落位、连接与只读读取，不等同于自动触发、写路径或并发验收。细节、产物摘要、备份与边界见[v0.6.0 发布验证记录](docs/evidence/v0.6.0-release-verification.md)。

### 文档

- **修复贡献者入口状态漂移并增加契约测试**：`AGENTS.md` 的「当前阶段」与工程验证从旧稳定版 `v0.4.1` / 20 工具对齐为 `v0.5.0` / 21 工具，明确发布后宿主验证边界与约定；新增 `tests/test_docs_contract.py`，以包版本和 MCP 注册表为真源核对 AGENTS、README、docs 入口与架构/需求/开发计划的当前版本、工具数。同步开发说明中的用例数（139 个，Windows 非 MCP 129 passed 的重跑）与文档索引。详见[v0.5.0 贡献者文档契约维护记录](docs/evidence/v0.5.0-contributor-docs-contract.md)。

### 验证

- 新测试在修复前 2 项失败，对齐后通过；WSL2 完整套件 **139 passed**，Ruff 检查/格式与 `uv lock --check` 通过。Windows 首次与 WSL 并行验证时既有并发用例出现一次 `PermissionError` 瞬时失败（1 failed, 128 passed），隔离重跑与整套重跑 **129 passed**；保留该记录，不把首次失败写成全绿。提交 `410c6a7` 的四组 [远端 CI run 50114889157](https://github.com/ayukyo/task-tree/actions/runs/50114889157) 全部成功。
- **无运行时或分发变更**：生产代码、SKILL、工具面、schema v3、版本与锁文件未改；不发布新标签、不上传 PyPI、不重装宿主。稳定版仍为 `v0.5.0`。

## [0.5.0] - 2026-12-18

### 新增

- **只读叶子工作队列 `leaf_list`**：按有效状态、当前有效认领人和分支子树筛选叶子，条件按 AND 组合；返回稳定创建顺序的有界摘要与游标分页。`effective_status` 和活动认领在读取时由当前租约派生，`claimed_by` 只精确匹配当前未过期的执行者；默认隐藏归档子树，`include_archived=true` 可显式包含，归档分支默认拒绝。结果不包含文档、历史或 `claim_id`/fence；不改 schema（v3）、既有字段、状态机或写路径，MCP 工具面由 20 增至 21。
- **技能与工具契约同步**：`SKILL.md` 与 `references/tools.md`、`references/recovery.md` 补充复杂工作区先筛选、再对候选调用 `node_get` 的读取顺序，以及分页、归档分支与凭据边界；MCP 契约、技能文档测试和安装后冒烟脚本的预期工具清单更新为 21。

### 验证

- 新增 `tests/test_leaf_list.py`，并在 `tests/test_mcp.py` 覆盖工具清单、有效状态与续租/过期、有效认领人、分支子树、AND 过滤、稳定分页与无更多结果、归档默认拒绝和显式包含、非分支 `branch_id`、凭据字段不泄漏。
- `0.5.0` 版本回归：WSL2 完整套件 **137 passed**，Windows 排除 `tests/test_mcp.py` 后 **127 passed**，Ruff 格式/检查与 `uv lock --check` 通过。独立 venv 安装构建轮子后通过 21 工具 MCP stdio 冒烟（工具清单包含 `leaf_list`，实际调用为 `tree_overview` 与 `branch_add`）。
- **远端与标签发布验证**：发布提交 `a16b333` 的[四组 CI run 50109589786](https://github.com/ayukyo/task-tree/actions/runs/50109589786) 全部成功；annotated tag `v0.5.0`（tag object `6fd2393`，指向 `a16b333`）的 [Release run 50110105836](https://github.com/ayukyo/task-tree/actions/runs/50110105836) 完成测试、wheel/sdist 构建、全新 venv 与临时 `uvx` 的 CLI/MCP 冒烟；PyPI job 按开关 `skipped`，仍未上传。详见[v0.5.0 发布验证记录](docs/evidence/v0.5.0-release-verification.md)。
- **本机全局宿主同步（有边界）**：从 annotated tag `v0.5.0` 干净导出构建 wheel，在 WSL2 用 `uv tool install --force` 持久安装 29 个包并核对 receipt 指向该标签产物；`--version` 返回 `task-tree 0.5.0`。该标签完整三个 SKILL 文件同步到 Claude Code 与 Codex 用户级目录，保留既有用户级 MCP 注册并备份旧配置。真实 Claude Code `2.1.330` 与 Codex CLI `0.178.0-alpha.5` 均实际调用只读 `tree_overview {}` 与 `leaf_list {"status":"in_progress","limit":5}`，两次结果均 `ok=true`、`meta.version=0.5.0`，读到同一真实项目、9 个可见节点与 1 个进行中的叶子。此证据只覆盖安装、连接与只读读取，不涵盖全局技能自动触发、写路径、并发、租约接手或恢复。

## [0.4.1] - 2026-12-18

### 变更

- **校准 MCP 工具安全注解**：`branch_archive` 与 `branch_restore` 对已归档/已恢复的目标重复调用不会产生新写入，声明 `idempotentHint=true`；`leaf_promote` 是没有降级工具、会清空完成标准与来源关联等叶子专属字段的单向转换，声明 `destructiveHint=true`；其余写工具维持 `destructiveHint=false`、`idempotentHint=false` 的保守默认。读取工具仍为只读且幂等，工具总数仍为 20、schema 仍为 v3，领域行为、参数与返回信封不变。
- **说清迁移后果与重试语义**：`leaf_promote` 的工具说明、SKILL 与工具参考明确单向不可逆以及被清空的叶子字段；`branch_restore` 说明对已恢复分支重复调用为 no-op。注解只是宿主提示，不是授权或权限边界。

### 验证

- `tests/test_mcp.py` 逐工具校验只读、幂等、破坏性与 open-world 注解映射，检查 `leaf_promote`/`branch_restore` 的关键说明，并在 MCP 场景中实际重复归档/恢复以确认第二次调用不改变结果；既有 M3 测试继续验证重复调用不产生新事件。
- `0.4.1` 版本回归：WSL2 Ubuntu + CPython 3.10.12 完整套件 **133 passed**（含真实 stdio MCP）；Windows + CPython 3.15.0 排除 `tests/test_mcp.py` 后 **124 passed**；`uv lock --check`、Ruff 检查与格式检查通过。本地构建的 `task_tree-0.4.1-py3-none-any.whl` 在全新 WSL2 虚拟环境安装后，通过带版本断言的 CLI + MCP stdio 冒烟。本地 wheel/sdist 摘要与冒烟细节见[v0.4.1 发布验证记录](docs/evidence/v0.4.1-release-verification.md)。
- 技能正文在加入升格警告后首次触发既有的 12000 字节上限（实测 12015 字节），压缩为 11940 字节后重跑全部通过；没有放宽测试上限。
- **远端与标签发布验证**：`046974a`（说明/SKILL 提交，包含 `0df4f5d` 的实现代码）的[四组 CI run 50100471547](https://github.com/ayukyo/task-tree/actions/runs/50100471547) 与发布提交 `1a48369` 的[四组 CI run 50101778061](https://github.com/ayukyo/task-tree/actions/runs/50101778061) 全部成功；`0df4f5d` 没有独立 run，不单独宣称。annotated tag `v0.4.1` 的[Release run 50101817454](https://github.com/ayukyo/task-tree/actions/runs/50101817454) 完成测试、wheel/sdist 构建、全新 venv 与临时 `uvx` 的 CLI/MCP 冒烟；PyPI job 按开关 skipped，仍未上传。详见[v0.4.1 发布验证记录](docs/evidence/v0.4.1-release-verification.md)。
- **本机全局宿主同步（有边界）**：从标签 `v0.4.1` 干净导出构建后，在 WSL2 用 `uv tool install --force` 持久安装 `0.4.1`（29 个依赖包），把该标签完整三个 SKILL 文件同步到 Claude Code 与 Codex 用户级目录，保留既有用户级 MCP 注册，并备份旧配置。真实 Claude Code `2.1.330` 与 Codex CLI `0.178.0-alpha.5` 最终各一次只读 `tree_overview` 返回同一真实项目、7 个可见节点与 `meta.version=0.4.1`；Codex 首次传入不支持的 `project_root` 失败，未计通过，新会话用 `{}` 重试成功。此证据仅覆盖安装、连接与只读读取，不涵盖全局技能自动触发、写路径、并发或恢复；详见[v0.4.1 全局宿主安装验证](docs/evidence/v0.4.1-global-host-install.md)。

### 文档

- 同步架构中的注解规则与升格字段清理说明、开发测试说明、SKILL、工具参考以及 v0.4.1 版本与发布验证记录。历史版本证据保持原样，不把 `v0.4.0` 的测试、CI 或宿主结果改写成本版结果。

## [0.4.0] - 2026-12-18

### 新增

- **树总览显示活动认领人**：`tree_overview` 的每个节点条目新增 `active_claim`，对当前仍有效且未释放的叶子认领返回 `{actor, expires_at}`，其他节点为 `null`；与 `node_get` 保持一致，不暴露 `claim_id`/fence。协调者无需逐叶调用 `node_get` 即可看出谁在执行哪个叶子；不改 schema、工具数或既有字段。

### 验证

- 新增/扩展 `tests/test_claims.py` 与 `tests/test_mcp.py` 断言：认领后总览显示执行者与过期时间，续租后更新、过期/释放/完成后清除，且不泄露认领凭据。
- 功能实现提交 `66e126d` 的[四组远端 CI 全部通过](https://github.com/ayukyo/task-tree/actions/runs/50094020280)（Ubuntu/Windows × Python 3.10/3.14）。
- `0.4.0` 版本回归：WSL2 Ubuntu + CPython 3.10.12 完整套件 **133 passed**（含真实 stdio MCP）；Windows + CPython 3.15.0 排除 `tests/test_mcp.py` 后 **124 passed**；`uv lock --check`、Ruff 检查与格式检查通过。本地构建的 `task_tree-0.4.0-py3-none-any.whl` 在全新 WSL2 虚拟环境安装后，通过带版本断言的 CLI + MCP stdio 冒烟。
- 发布提交 `c0e5b3ebfb67cb5c61e86c904c3ee468751257af` 的四组远端 CI [全部通过](https://github.com/ayukyo/task-tree/actions/runs/50096143806)；以 annotated tag `v0.4.0` 发布的[标签流水线](https://github.com/ayukyo/task-tree/actions/runs/50096167455) 构建与真实 MCP 安装冒烟成功，PyPI job 按开关跳过。
- 维护者本机已从 `v0.4.0` 标签把 WSL2 CLI 与 Claude Code、Codex 两处全局技能同步到 `0.4.0`；真实 Claude Code `2.1.346` 与 Codex CLI `0.177.4` 会话各一次只读 `tree_overview` 均返回 `meta.version=0.4.0` 与同一项目的 5 个可见节点。详见[v0.4.0 全局宿主安装验证](docs/evidence/v0.4.0-global-host-install.md)；这是安装/读取验证，不代表全局技能自动触发或写路径验收。

### 文档

- 包版本由 `0.3.0` 升至 `0.4.0`；同步 README、开发计划、开发与测试说明、架构与需求验收状态。工具面仍为 20 个，数据库 schema 仍为 v3，不改领域状态机与既有字段。

## [0.3.0] - 2026-12-17

### 新增

- **M4 分发基线：标签驱动的发布流水线**：新增 `.github/workflows/release.yml`。在 `v*` 标签（或手动触发构建）上，先在 Python 3.10 上执行完整测试与 Ruff，再构建 sdist 与 wheel、上传为构建产物；把 wheel 安装进全新虚拟环境，并通过 CLI 与真实 MCP stdio 会话完成端到端安装冒烟；另以 `uvx --from <wheel>` 在独立临时环境重装并重跑冒烟。第三方 Actions 均固定到完整 commit SHA，顶层权限默认只读。
- **PyPI Trusted Publishing 配置（默认关闭）**：发布 job 仅在版本标签且仓库变量 `PYPI_PUBLISH_ENABLED == 'true'` 时运行，使用 GitHub OIDC 的 `id-token: write` 权限发布已测试的构建产物并开启 attestation，不使用 PyPI 密码或长期令牌。没有开启变量时构建 job 仍会运行并产出分发物，publish job 明确跳过。
- **独立安装冒烟脚本**：新增 `scripts/smoke_installed.py`，可从安装后的 `task-tree` 可执行文件启动，校验版本、无 MCP 的初始化，再通过官方 MCP SDK 以真实 stdio 握手、列出 20 个工具、读取树视图并写入分支后回读，确保打包产物不只是“能导入”。
- **发布契约测试**：新增 `tests/test_release_contract.py`，用 PyYAML 检查发布/CI 工作流的权限、固定版本引用、标签与开关条件、构建/冒烟/发布步骤及无凭据约束；开发依赖增加 `pyyaml`。
- **无需克隆的安装方式**：`v0.3.0` 起可直接从 Git 标签安装或临时运行：`uv tool install --from "git+https://github.com/ayukyo/task-tree.git@v0.3.0" task-tree`；已实测安装后的版本号、CLI、`uvx` 入口与 MCP stdio 冒烟。
- **文档**：新增 `docs/evidence/v0.3.0-distribution-verification.md`，并同步 README、开发与测试说明、架构、开发计划、需求验收记录、兼容性记录、文档索引与技能工具参考中的版本示例。

### 变更

- 包版本由 `0.2.0` 升至 `0.3.0`；`pyproject.toml` 增加项目与文档链接，锁文件同步；CLI、Python API、MCP 工具面（20 个）与数据库 schema（v3）语义保持不变。
- CI 的 checkout 与 Python 安装 Actions 升级并固定到完整 commit SHA；原有 Linux/Windows × Python 3.10/3.14 四组检查保持不变。

### 验证

- 本地 WSL2 Ubuntu + CPython 3.10.12：完整套件 **132 passed**（含真实 stdio MCP 协议测试与新增发布契约测试）；Ruff 检查与格式检查通过。
- 本地 Windows + CPython 3.15.0 受限沙箱：排除需要 loopback 的 `tests/test_mcp.py` 后 **123 passed**；Ruff 检查与格式检查通过。
- 工作流经 `actionlint` 检查通过；本地模拟发布流程得到 `task_tree-0.3.0-py3-none-any.whl` 与 sdist，在全新 venv 与独立缓存/环境的 `uvx` 中分别通过带版本断言的 CLI + MCP stdio 冒烟。
- 实现提交 `fc07846` 的[四组远端 CI 全部通过](https://github.com/ayukyo/task-tree/actions/runs/50076483322)（Ubuntu/Windows × Python 3.10/3.14）。
- annotated tag `v0.3.0` 已推送并触发 [Release run 50078223314](https://github.com/ayukyo/task-tree/actions/runs/50078223314)：构建、分发物安装与 CLI/MCP stdio 冒烟 job 成功，PyPI 发布 job 按开关默认跳过；公开标签的 `uvx --from "git+https://github.com/ayukyo/task-tree.git@v0.3.0" task-tree --version` 与隔离安装后的 `task-tree --version` 均返回 `task-tree 0.3.0`；文档提交 `7b79247` 的四组 CI 也全部通过。

### 发布后补录

- **M3 真实宿主补测（2026-12-17）**：新增 [v0.3.0 M3 真实宿主补测证据](docs/evidence/v0.3.0-m3-host-retest.md)，记录在 `task-tree 0.3.0` 上使用 Claude Code `2.1.351` 与 DeepSeek Harness（DSH）`0.3.0-rc.1` 各完成一次 M3 单会话真实验收：项目级 SKILL 加载、MCP 认领/产出/沉淀/检索/叶子完成闭环；DSH 另实测归档/恢复与 `include_archived` 可见性，Claude Code 另实测 JSON/Markdown 导出、全新目录恢复后 `data` 等价、重复导入 `PROJECT_EXISTS` 与 Markdown `SNAPSHOT_INVALID`。同步更新兼容性矩阵、需求验收状态、开发计划/说明、架构接入表、README 与文档索引。
- **稳定版本全局安装记录（2026-12-17）**：新增 [v0.3.0 全局宿主安装验证](docs/evidence/v0.3.0-global-host-install.md)，记录稳定标签技能/wheel 摘要、Claude Code 与 Codex 的用户级 MCP 注册、真实只读调用结果、未验证边界与后续稳定里程碑的同步约定；开发与测试说明补充通用步骤，README 与文档索引增加入口。
- 以上只补录发布后证据，**未修改包代码、MCP 工具面、schema、版本号或 `v0.3.0` 标签**，也未发布 PyPI；Cursor 的 M3 复测仍被周配额阻断。Claude Code 与 DSH 均仅完成单会话补测，没有多会话并发、租约接手、旧凭证拒绝或原会话恢复证据，因此不写成“已支持”。

### 已知限制

- **尚未真实发布到 PyPI**：仓库变量与 PyPI Trusted Publisher 没有配置，`v0.3.0` 的 PyPI 上传 job 不会执行；当前可用的安装方式是 Git 标签 + `uv tool install` / `uvx`，以及 `git clone` 后本地安装/构建。`uvx --from task-tree` 在真实 PyPI 发布并验证前不可用。
- 本版不新增或修改任何领域行为，也不新增宿主验收；`v0.1.0` / `v0.2.0` 的宿主覆盖与边界（包括 Cursor 的 M3 新能力、Claude Code、DSH 尚未实测）保持不变。
- M4 其余候选（PyPI 实际上传后验证、宿主插件、MCPB、MCP Registry、叶子依赖、写范围提示、远端协作等）仍未实现，须按真实反馈另行评审。

## [0.2.0] - 2026-12-17

### 新增

- **搜索与发现**：新增只读 MCP 工具 `search`，不区分大小写地检索节点标题/说明、当前文档修订、产出与沉淀摘要；返回有界片段、命中类型、所在节点与不透明分页游标，默认隐藏已归档子树。
- **长期使用与归档**：`tree_overview` 新增 `include_archived` 与 `dormant_after_days`；节点条目带 `archived`、`dormant` 与 `last_activity_at`。新增 `branch_archive` / `branch_restore`，归档前检查子树内是否有未过期认领；恢复只清除分支自身的归档标记。`node_get` 对固定文档来源的叶子返回 `source_update` 提示来源是否已更新，但不改写叶子。
- **幂等重试**：`output_add` 与 `sediment_add` 支持可选 `idempotency_key`；同 actor、同操作、同键且请求相同则重放首次结果，请求不同返回 `IDEMPOTENCY_CONFLICT`。幂等记录在数据库 schema v3 中只追加、不可修改或删除，随事务提交。
- **可携带快照与非覆盖式导入**：新增 `task-tree export [--format json|markdown] [-o FILE]` 与 `task-tree import SNAPSHOT [PATH] [--actor] [--json]`，以及 Python 门面 `TaskTree.export_snapshot()`、`export_markdown()`、`TaskTree.import_snapshot(...)`。JSON 快照是唯一可恢复格式，包含全部表、历史与小写十六进制 SHA-256 完整性摘要；导入先校验格式版本、摘要、字段/引用/生命周期不变量，再在临时数据库中恢复全部记录并原子发布到全新工作区，已有数据库即使不是合法 SQLite 也拒绝覆盖。Markdown 只包含树结构、当前文档修订、有效任务状态与摘要，明确不可导入。导出/导入不属于 MCP 工具面。
- **真实自举与宿主复测**：在源码工作区的 `.task-tree/` 中建立 task-tree 自己的任务树，两个独立 Codex CLI `0.167.0-alpha.3.2` 会话（`codex-m3-a`、`codex-m3-b`）分别认领不同叶子、从 SKILL 出发执行、记录产出并自行沉淀。A 实测 `search`、`branch_archive`/`branch_restore`、休眠/归档可见性与 `output_add` 幂等重放（仅一条产出）；B 实测 CLI JSON/Markdown 导出、在全新目录导入后 `data` 完全一致、Markdown 不含认领凭证、重复导入被拒且未改动恢复库。叶子、产出、沉淀 ID 与本地留档哈希见 [v0.2.0 自举与真实宿主复测证据](docs/evidence/v0.2.0-selfhost-and-host-retest.md)。
- **测试与文档**：新增 `tests/test_m3_features.py` 与 `tests/test_snapshot.py`（导出确定性、完整回滚恢复、篡改拒绝、非覆盖与 CLI 原子写出），并扩展 MCP、CLI、SKILL 契约测试；MCP 工具面为 20 个，当前测试套件 128 个用例。架构、需求追踪、开发说明与 SKILL 同步更新。

### 变更

- 数据库 schema 由 2 升为 3（自动向前迁移，新增 `idempotency_keys` 表与守卫）；开发版本号 `0.2.0.dev0` 在发布提交中定为 `0.2.0`。
- `tree_overview` 默认仍返回有界骨架；归档只改变可见性，不改变叶子状态，休眠是由子树最近活动派生的展示提示。
- **发布验证**：提交 `26b3635`（`0.2.0.dev0` 对应代码）的[四组 GitHub Actions CI 全部通过](https://github.com/ayukyo/task-tree/actions/runs/50038368867)；本地完整套件在 WSL2 Ubuntu + CPython 3.10.12 为 128 passed，Windows CPython 3.15.0 受限沙箱排除异步 MCP 用例后为 119 passed。发布提交 `8cb4448` 同步版本号与文档，并修正 `tests/test_snapshot.py` 对随机 UUID 排序的隐式依赖（仅测试夹具，不改变生产代码）；该提交的[四组 CI 全部通过](https://github.com/ayukyo/task-tree/actions/runs/50046228763)，并由标签 [v0.2.0](https://github.com/ayukyo/task-tree/releases/tag/v0.2.0) 标记。

### 已知限制

- M3 主批（搜索、归档/恢复、休眠/来源提示、幂等键、导出/导入、自举与发布）已交付；叶子依赖、写范围提示与宿主分发封装仍属后续 M4 范围，当前不提供。
- 真实宿主对 M3 新工具与快照的复测由 Codex CLI 的两个独立会话完成，不是新增两家宿主的验收。Cursor CLI 的复测尝试被周配额阻断、没有发生工具调用，因此 Cursor 的 M3 新能力仍未验证；Claude Code 与 DeepSeek Harness 未实测。v0.1.0 的 Cursor + Codex 多会话验收不自动外推到 v0.2.0 新能力。
- 导出/导入仅通过 CLI / Python 使用，不是 MCP 工具。JSON 是含完整历史与活动认领凭证的时点快照，不是加密容器、数字签名或实时热备份；导入只面向全新工作区，不覆盖、不合并、不解决跨机并发同步。Markdown 是有损只读审阅视图，不能作为恢复来源。

## [0.1.0] - 2026-12-17

### 新增

- **MCP stdio Server**：新增 `task-tree mcp` 与 `task_tree.mcp_server`，基于官方 Python MCP SDK `mcp 2.3.0`，暴露 17 个 P0 工具：`tree_overview`、`node_get`、`doc_get`、`branch_add`、`leaf_add`、`leaf_edit`、`leaf_promote`、`leaf_block`、`leaf_reopen`、`doc_create`、`doc_revise`、`leaf_claim`、`leaf_renew`、`leaf_release`、`leaf_finish`、`output_add`、`sediment_add`。
- **稳定的工具信封**：成功为 `{"ok": true, "data": ..., "meta": ...}`；失败为 `{"ok": false, "error": {"code", "message", "hint?", "details?"}, "meta": ...}` 且 `isError` 为真。鉴权/参数错误、未知工具、领域错误与内部错误均映射为结构化 `error.code`，内部异常不向模型泄露堆栈或路径。
- **服务端身份与工作区解析**：`--workspace` > `TASK_TREE_WORKSPACE` > 当前目录；`--actor` > `TASK_TREE_ACTOR` > 进程内临时标签 `agent-*`。工具参数不接受 actor/workspace 覆盖；临时标签在 `meta` 与初始化说明中明确标记。
- **独立 SKILL 包**：新增 `skills/task-tree/SKILL.md`、`references/tools.md` 与 `references/recovery.md`，覆盖读树、建节点、认领与续租、交付记录、沉淀、完成/升格、冲突恢复与凭证保密。SKILL 不依赖任何宿主私有工具名，也不替代内核强制。
- **测试**：新增 `tests/test_mcp.py` 与 `tests/test_skill.py`，纳入真实 stdio 子进程协议、成功/错误信封、非法输入、敏感凭证保护、SKILL 参考链接与工具覆盖检查。测试套件共 87 个用例。
- **真实宿主验收**：在同一个隔离工作区用 Cursor CLI `2026.11.22-e9042b2` 与 Codex CLI `0.167.0-alpha.3.2` 完成 MCP + SKILL 多会话验收。两家均完成独立叶子交付与并发冲突验证；Codex 完整覆盖租约接手、旧凭证拒绝以及恢复原会话后停止盲写，Cursor 的原会话恢复尝试受周配额限制并明确标为未验证。Windows 宿主通过 `wsl.exe` 启动 WSL2 MCP Server 的配置已实测。
- **文档**：新增 `docs/compat.md`、`docs/evidence/v0.1.0-host-acceptance.md` 与本变更记录；更新 README、开发与测试说明、架构、开发计划与文档索引。

### 变更

- 包版本由 `0.1.0.dev0` 升至 `0.1.0rc1`，发布前定为 `0.1.0`。
- 运行依赖新增 `mcp>=2.3.0`、`pydantic>=2.10,<3`；领域内核仍只依赖标准库，核心模块不导入 MCP SDK。
- 主入口新增 `task-tree mcp`，原有 `init`、`version` 行为保持兼容。

### 已知限制

- 本地单机 SQLite 协作；无 HTTP 服务、账号认证或跨机同步。
- 已验证的宿主是 Cursor CLI 与 Codex CLI（精确版本见[兼容性记录](docs/compat.md)）；Claude Code 与 DeepSeek Harness 未实测，不宣称支持。Cursor 上的原会话恢复场景受周配额限制未完成，不能把协议自动化通过当成该宿主已验证。
- 真实宿主验收走的是 Windows 宿主 + WSL2 MCP Server；Windows 原生 Python 进程的 MCP 自动化测试在 CI 中通过，但本轮未作为交互宿主路径实测。
- 搜索、分支归档/恢复、导出/导入、幂等键、叶子依赖与分发封装尚未实装。
- 受限 Windows 沙箱若禁止 loopback，异步 MCP/stdio 测试无法运行；请在 WSL/Linux 或正常 Windows 环境验证。

## 未发布开发记录

- 2026-12-17：建立需求、架构、开发计划、治理文件与仓库基线。
- 2026-12-17：实现 M1 领域内核（SQLite 持久化与迁移、文档修订 CAS、认领/租约/fencing、产出、沉淀、升格、多进程并发测试），版本 `0.1.0.dev0`。
