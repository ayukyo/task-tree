# task-tree

> 一个持续生长的项目知识与任务树，让人和 AI Agent 在同一棵树上协作。  
> *A living project knowledge and task tree for humans and AI agents — via MCP + SKILL.*

## 这是什么

项目知识常常散落在聊天记录、会议纪要和不同 Agent 会话里；任务被拆成工单后又脱离了背景；工单和代码分支会结束，但项目主题还在继续。task-tree 用一个**长期存在、持续生长的树**同时承载知识与任务：

```text
主干 Trunk        共性底座：背景、术语、规范、共享资料与共识（持续维护，修订有版本）
└── 分支 Branch   持续存在的主题/方向/职责域，可再分叉；没有“完成”，可以一直生长
    ├── 叶子 Leaf  有边界的任务：待做 / 进行中 / 阻塞 / 完成 / 放弃
    └── 沉淀       叶子的成果回流为分支或主干知识（不覆盖旧文档，保留来源）
```

两种动态支撑这棵树：

- **生长**：随时添加子分支、叶子、文档与产出；追加便宜、冲突小。
- **沉淀**：把已完成叶子的成果吸收回分支或主干；文档修订不可变、可追溯，摘要持续更新。

这里的“分支”不是 Git 分支，“沉淀”不是代码合并。task-tree 不感知 PR，也不要求代码工程存在；代码提交、PR 链接只是叶子产出的一种外部引用，任务是否完成由知识是否记录、沉淀来决定。一个项目可以在主干摘要里引用多个 Git 工程，而不需要把它们纳入同一个仓库。

## 为什么适合多 Agent 协作

- **一个内核，两种接口**：MCP Server 提供可执行能力；独立 SKILL 告诉 Agent 何时使用、如何读树、认领、交付与沉淀。
- **不同会话可并行**：认领只作用于叶子，不锁整棵树或分支；每个叶子同一时刻只有一个有效执行者，租约到期后可由他人接手，旧执行者会被 fencing token 拒绝写入。
- **不绑定宿主或流程**：面向支持 MCP stdio 与 SKILL/指令文件的 Agent 工具；独立于 ICODE，不要求特定工单、代码托管或研发流程。宿主接入验证状态见[兼容性记录](docs/compat.md)。
- **本地优先**：状态保存在工作区本地 SQLite 数据库，多个宿主进程直接共享；无守护进程、无云依赖。

> 信任边界：v0 面向同一工作区内相互信任的协作者。actor 是归属标签，claim 凭证与 fencing token 用于并发协调，不是强身份认证或防恶意用户的权限机制。

## 架构一览

```text
宿主 Agent 会话（Claude Code / Codex / DSH / ...）
  ├── SKILL：使用协议（何时用、按什么顺序做、禁忌）
  └── MCP（stdio）──▶ task-tree MCP Server ──▶ 领域内核 ──▶ workspace/.task-tree/tree.db
                                                        （SQLite WAL，多进程事务协调）
宿主自身工具 ──▶ 代码 / 文档 / 外部系统；结果通过产出引用记回叶子
```

MCP 与 SKILL 是两个独立发布物：内核强制的规则（独占认领、凭证校验、修订并发控制、不可变历史）不依赖提示词；SKILL 负责工作流程与意图判断。

## 当前状态

**v0.16.1：校准当前文档与事件历史读取语义（无运行时行为变化）。** 当前安装标签、版本状态、历史审计签名与回归契约全部对齐到 `v0.16.0` 的真实实现。文档现在明确：事件历史 SQL 为脱敏会读取 `payload_json`，认领事件只从中提取非秘密叶子 ID，响应白名单永不返回该列或 `claim_id`/fence。修复重复的入口说明与旧安装标签，并由先失败的文档契约测试锁定；MCP 仍 21 个工具、schema v3、写路径与检索语义均未改变。验证见[v0.16.1 文档校准记录](docs/evidence/v0.16.1-doc-truth-verification.md)。

**v0.16.0（历史版本）：只读审计时间线支持真正的多值筛选。** `task-tree history [path]` 的 `--type` 与 `--actor` 均可重复：`--type leaf.claimed --type output.created --actor alice --actor bob` 匹配两种事件且操作者属于两人的记录。同一选项的多个值按 **OR** 匹配，类型与 actor 两维按 **AND** 组合，并先去重、过滤再分页。旧单值和 JSON 的 `filters.type`/`filters.actor` 保持兼容，同时返回规范化的 `filters.types`/`filters.actors`。它仍只返回元数据，不返回事件载荷、认领凭据或正文；认领事件只显示叶子实体 ID，当前状态仍用 `show` 查看。不新增 MCP 工具（仍 21 个），schema v3 与写路径未改。完整验证见[v0.16.0 发布验证记录](docs/evidence/v0.16.0-release-verification.md)。

**v0.14.0（历史版本）：终端工作队列支持一次查看多个状态。** `task-tree leaves --status open --status blocked` 可重复传值，`leaf_list` 新增可选 `statuses` 数组，按固定状态顺序去重并先过滤再分页；单个 `status` 与旧 JSON 保持兼容，二者并用或空/未知列表返回 `INVALID_ARGUMENT`。MCP 仍为 21 个工具，schema 仍为 v3，只读语义与写路径未改。完整验证见[v0.14.0 发布验证记录](docs/evidence/v0.14.0-release-verification.md)。

**v0.13.0（历史版本）：知识搜索支持按结果类型先过滤再分页。** 此前 `search` 总是混合返回节点、文档、产出与沉淀，只想看其中一类也会占用每页名额与总量。本版在领域 `TaskTree.search`、MCP `search` 与终端 `task-tree search` 同步新增可选类型分面：`types`（MCP/领域）或可重复的 `--type`（CLI）接受 `node`、`document`、`output`、`sediment`；省略或 `null` 保持四类全选，重复值去重并按固定顺序规范化，空集合、未知值或错误类型返回 `INVALID_ARGUMENT`。过滤发生在构建全部命中之后、分页切片之前，所以 `total_matches` 与 `next_cursor` 只反映所选类型，不会出现过滤后每页不足。CLI 人读默认格式不变，有过滤时多一行 `Filters`；`--json` 的 `search` 结果新增规范化 `types`。只读行为、归档过滤、稳定分页、21 个 MCP 工具、schema v3 与写路径均未改变。领域、CLI 与 MCP 回归和发布、双宿主同步结果见[v0.13.0 发布验证记录](docs/evidence/v0.13.0-release-verification.md)。

**v0.10.0（历史版本）：新增终端只读节点上下文 `task-tree show <node_id> [path]`。** 终端用户此前可用 `overview`/`leaves`/`search` 定位节点，但查看单个分支或叶子的完整上下文仍需 MCP 宿主或脚本。本版复用 `node_get`，输出节点字段、有效状态、活动认领摘要（仅 `actor`/`expires_at`）、来源更新、子节点、文档元数据、产出与沉淀；不返回文档正文与认领凭据。支持子节点/文档/产出/沉淀各自的 `--children-limit`、`--docs-limit`、`--outputs-limit`、`--sediments-limit`（默认 50/50/20/20，范围 1–100）及对应的 `--...-cursor`，还支持 `--include-archived` 与 `--json`；默认忽略归档，缺库返回 `NOT_FOUND` 且不初始化，只查询，不认领、不写任务或事件。自 `v0.5.0` 起工具面增至 21 个，本版保持 21 个；schema 仍为 v3，既有领域行为与写路径不变。先行的 5 个 CLI 测试和技能文档防回归测试先失败后通过；本地回归、发布与双宿主同步结果见[v0.10.0 发布验证记录](docs/evidence/v0.10.0-release-verification.md)。

**v0.9.1（历史版本）：补齐技能参考的成功响应示例版本契约。** `v0.9.0` 发布后确认 `skills/task-tree/references/tools.md` 的通用成功示例仍写 `0.8.0`，与运行时 `0.9.0` 不一致。本补丁把示例更新为 `0.9.1`，并在 `tests/test_skill.py` 新增契约测试：解析 `references/*.md` 中所有 `ok: true` 且 `meta.server="task-tree"` 的 JSON 示例，要求其版本集合等于运行时 `task_tree.__version__`；先复现 `{'0.8.0'} != {'0.9.0'}` 的失败，再修复示例与版本号使其通过。该测试不依赖已发布 wheel，也不新增 doctest 依赖。MCP 工具仍为 21 个、schema 仍为 v3，领域行为、CLI 与写路径不变。`0.9.1` 本地回归为 WSL2 完整套件 **183 passed**、Windows 非 MCP **173 passed**，Ruff、格式与 `uv lock --check` 通过；发布与双宿主同步结果见[v0.9.1 发布验证记录](docs/evidence/v0.9.1-release-verification.md)。

**v0.9.0（历史版本）：新增终端只读知识检索 `task-tree search <query> [path]`。** 终端用户无需离开命令行即可在节点标题/说明、当前文档修订、产出与沉淀摘要中做不区分大小写的 Unicode 检索，获取有界摘要、结果类型/所属节点与稳定分页游标；默认每页 20 条、最多 50 条，支持 `--cursor`、`--include-archived`、`--json`，归档节点或文档默认不返回。它复用 `TaskTree.search`，只查询，不认领、不写任务或事件，输出不含凭据；缺库返回 `NOT_FOUND` 且不初始化数据库。MCP 工具面保持 21 个、不新增工具，schema 仍为 v3、既有领域行为与写路径不变。只读 `search` 的 11 项 CLI 测试与技能文档防回归测试先失败后通过；本地 WSL2 完整套件 **182 passed**、Windows 非 MCP **172 passed**，Ruff、格式与 `uv lock --check` 通过；发布与双宿主同步结果见[v0.9.0 发布验证记录](docs/evidence/v0.9.0-release-verification.md)。

**v0.8.0（历史版本）：新增终端只读树总览 `task-tree overview [path]`。** 此前终端用户只能看 `leaves` 队列，或用 `doctor` 检查健康，无法像 MCP 宿主那样从主干阅读有界树骨架与活动认领人。本版新增 CLI-only `overview`，复用 `tree_overview` 的 `--max-depth`、`--limit`、`--cursor`、`--include-archived`、`--dormant-after-days` 与 `--json`，默认按真实父子关系输出人读树，JSON 复用领域字段并加 `command`/`version`/`workspace`；它只查询，不认领、不写任务或事件，输出不含凭据。MCP 工具面保持 21 个、不新增工具，schema 仍为 v3、既有领域行为与写路径不变。只读 `overview` 的 10 项 CLI 测试与技能文档防回归测试先失败后通过；本地回归与标签发布、双宿主同步结果见[v0.8.0 发布验证记录](docs/evidence/v0.8.0-release-verification.md)。

**v0.6.0（历史版本）：新增只读工作区诊断命令 `task-tree doctor [path] [--json]`。** 它直接检查已有工作区的目录、数据库、schema、完整性、外键与项目主干，不初始化、不迁移、不修复、不改任务状态。MCP 工具面保持 21 个，schema 仍为 v3。发布证据见[v0.6.0 发布验证记录](docs/evidence/v0.6.0-release-verification.md)。

**v0.5.0（历史版本）：新增只读叶子工作队列 `leaf_list`。** 协调者与 Agent 可以按叶子有效状态、当前有效认领人和分支子树筛选（AND），按稳定创建顺序获得有界摘要与分页游标。有效状态与当前认领人由现有租约在读取时派生；MCP 工具面增至 21 个，schema 仍为 v3。本地回归为 WSL2 完整套件 **137 passed**、Windows 非 MCP **127 passed**；功能提交 `1b5cd79`，发布提交 `a16b333` 的[四组 CI](https://github.com/ayukyo/task-tree/actions/runs/50109589786)与 annotated tag `v0.5.0` 的[标签发布流水线](https://github.com/ayukyo/task-tree/actions/runs/50110105836)均成功，PyPI job 按开关跳过（仍未上传）。当时已从该标签同步本机 Claude Code 与 Codex 并完成只读 `tree_overview`/`leaf_list` 调用，边界见[v0.5.0 发布验证记录](docs/evidence/v0.5.0-release-verification.md)。

**v0.4.1 已发布（2026-12-18）：MCP 工具的幂等与破坏性提示更准确。** `branch_archive` 与 `branch_restore` 对已归档/已恢复的目标重复调用不会产生新写入，因此声明 `idempotentHint=true`；`leaf_promote` 单向、不可降级，并且会清空完成标准与来源关联等叶子专属字段，因此声明 `destructiveHint=true`；其余写工具保持 `destructiveHint=false`、`idempotentHint=false` 的保守默认。工具总数仍为 20、schema 仍为 v3，领域行为、参数、已有字段与返回信封不变。**注解只是给宿主的提示，不是授权或权限边界。** 本地回归为 WSL2 完整套件 **133 passed**、Windows 非 MCP **124 passed**，Ruff、格式与锁文件检查通过，wheel 在全新 WSL2 虚拟环境通过真实 CLI + MCP stdio 冒烟；产物摘要、修复记录与发布证据见[v0.4.1 发布验证记录](docs/evidence/v0.4.1-release-verification.md)。提交 `046974a` 与发布提交 `1a48369` 的各四组远端 CI 均通过；annotated tag `v0.4.1` 的[标签发布流水线](https://github.com/ayukyo/task-tree/actions/runs/50101817454)构建/安装冒烟成功，PyPI job 按开关跳过。

**维护者本机全局宿主安装（`v0.4.1`）：** 已从 annotated tag `v0.4.1` 干净导出并构建 wheel，在 WSL2 用 `uv tool install --force` 安装 `task-tree 0.4.1`；该标签导出的完整 SKILL 已同步到用户级 `~/.claude/skills/task-tree` 与 `~/.agents/skills/task-tree`，既有用户级 `task-tree` stdio MCP 注册保留并指向该 WSL2 入口。真实 Claude Code `2.1.330` 与 Codex CLI `0.178.0-alpha.5` 最终各一次只读 `tree_overview` 返回同一真实项目、7 个可见节点与 `meta.version=0.4.1`。Codex 首次调用因模型传入不支持的 `project_root` 失败，未计通过；新会话以 `{}` 重试成功。**这是标签安装与只读读取验证，不是全局技能自动触发、写路径或多会话验收。** 产物/技能摘要、失败与成功调用、会话和边界见[v0.4.1 全局宿主安装验证](docs/evidence/v0.4.1-global-host-install.md)。

**v0.4.0（历史版本）：** `tree_overview` 的每个节点条目新增只读 `active_claim`：当前有效的叶子认领显示执行者与过期时间，其他节点为 `null`，不暴露认领凭据；续租后更新，过期、释放或完成后清除。协调者不再需要逐叶调用 `node_get` 才能看清占用情况。本版保持 20 个 MCP 工具、schema v3、既有字段和任务语义不变；本地回归为 WSL2 完整套件 **133 passed**、Windows 非 MCP **124 passed**，Ruff 与锁文件检查通过，本地 wheel 在全新虚拟环境通过真实 CLI + MCP stdio 冒烟。`v0.4.0` 以 annotated tag 发布，[四组远端 CI](https://github.com/ayukyo/task-tree/actions/runs/50096143806) 与[标签发布流水线](https://github.com/ayukyo/task-tree/actions/runs/50096167455)均已成功（构建/安装冒烟通过，PyPI job 按开关跳过）；证据见[v0.4.0 发布验证记录](docs/evidence/v0.4.0-release-verification.md)。

**v0.3.0（历史版本）：M4 的首个“可信分发与安装验证”切片已交付。** 版本标签会触发 `release.yml`：先在 Python 3.10 上运行完整测试与 Ruff，再构建 sdist/wheel，把 wheel 装进全新虚拟环境并通过 CLI 与真实 MCP stdio 会话完成“初始化 → 列 20 个工具 → 建分支写入 → 回读”冒烟，同时用 `uvx --from <wheel>` 的临时环境重跑同一冒烟。所有第三方 Actions 固定 commit SHA；PyPI 可信发布（OIDC，无长期 token）已配置为 tag 上由仓库变量 `PYPI_PUBLISH_ENABLED == 'true'` 显式开启的独立 job。**当前尚未配置 PyPI Trusted Publisher 并保持开关关闭，所以 PyPI 上还没有 `task-tree` 包，真实上传未执行。** `v0.3.0` 标签的[发布流水线](https://github.com/ayukyo/task-tree/actions/runs/50078223314)构建/冒烟成功，PyPI job 按开关跳过；公开标签的 `uvx` 与隔离 `uv tool install` 均返回 `task-tree 0.3.0`。可通过 Git 标签直接安装运行（见下方快速开始）。本切片发布实现没有新增 MCP 工具、没有修改 schema 或任务语义，也没有新增宿主验收；自动化结果为 WSL 完整套件 132 项、Windows 非 MCP 123 项，证据见 [v0.3.0 分发与安装验证记录](docs/evidence/v0.3.0-distribution-verification.md)。

**v0.3.0 发布后 M3 宿主补测（2026-12-17，文档补录）：** 按维护者“M3 待验收的项也要做”的要求，在 `task-tree 0.3.0` 上用 **Claude Code `2.1.351`** 与 **DeepSeek Harness（DSH）`0.3.0-rc.1`** 各完成一次真实 M3 单会话验收。两者都加载项目 SKILL，经 MCP 完成认领、产出、沉淀、检索与叶子完成闭环；DSH 实测分支归档/恢复及可见性过滤，Claude Code 实测 JSON/Markdown 导出、全新目录恢复后 `data` 完全相等、重复导入被拒与 Markdown 不可导入。**这是单会话、各用独立工作区的补测，不是并发/租约接手/原会话恢复验收，因此两款宿主均不写成“已支持”。** Cursor 的 M3 复测仍被周配额阻断，PyPI 仍未上传。完整环境和数据库回查见[v0.3.0 M3 真实宿主补测证据](docs/evidence/v0.3.0-m3-host-retest.md)。

**维护者本机全局宿主安装（`v0.4.0`）：** 已从稳定标签构建并安装 `task-tree 0.4.0` 到 WSL2 的 `uv tool` 环境，同时把该标签导出的完整 SKILL 同步到用户级 `~/.claude/skills/task-tree` 与 `~/.agents/skills/task-tree`；两处用户级 `task-tree` stdio MCP 注册继续由各宿主 CLI 管理，Windows 宿主经 `wsl.exe` 调用该持久安装，不传 `--workspace`。真实 Claude Code `2.1.346` 与 Codex CLI `0.177.4` 会话各一次只读 `tree_overview` 均返回同一真实项目、5 个可见节点、`meta.version=0.4.0`。**这是安装落位与只读读取验证，不是全局技能自动触发、写路径或多会话验收。** 产物/技能摘要、会话与边界见[v0.4.0 全局宿主安装验证](docs/evidence/v0.4.0-global-host-install.md)。

**维护者本机全局宿主安装（`v0.3.0`，历史记录）：** 当时已把稳定标签的完整 SKILL 安装到用户级 `~/.claude/skills/task-tree` 与 `~/.agents/skills/task-tree`，并通过各宿主 CLI 注册用户级 `task-tree` MCP（Windows 宿主调用 WSL2 内持久安装的 `task-tree 0.3.0`，不传 `--workspace` 以读取宿主当前目录所属的树）。当时真实 Claude Code `2.1.351` 与 Codex CLI `0.178.0-alpha.5` 会话均经新注册的 MCP 调用 `tree_overview`，读到同一真实项目与 6 个可见节点。命令、产物摘要与边界见[v0.3.0 全局宿主安装验证](docs/evidence/v0.3.0-global-host-install.md)。

**v0.2.0（历史版本）：[M3 的长期使用与知识沉淀增强已交付。](https://github.com/ayukyo/task-tree/releases/tag/v0.2.0)** 在 `v0.1.0` 的 M1 内核、MCP Server、独立 SKILL 与 17 个 P0 工具之上，新增 `search`、`branch_archive`、`branch_restore`、休眠与来源更新提示，以及 `output_add`/`sediment_add` 的可选幂等键；MCP 工具面共 20 个，数据库自动迁移到 schema v3。另提供仅通过 CLI / Python 使用的 JSON 可搬运导出、只读 Markdown 审阅导出与非覆盖式导入；MCP 工具面不包含导出/导入。完整变更见 [CHANGELOG](CHANGELOG.md)。

`v0.1.0` 的宿主验收在隔离工作区使用 **Cursor CLI 与 Codex CLI** 完成：两家都覆盖独立交付与并发冲突，Codex 完整覆盖租约接手、旧凭证拒绝及恢复原会话后的停止盲写；Cursor 的原会话恢复尝试受周配额限制。`v0.2.0` 新增工具与快照由 **两个独立 Codex CLI 会话**从 SKILL 出发完成真实自举复测：分别实测搜索/归档/幂等与 JSON/Markdown 导出/恢复；Cursor CLI 的 M3 复测尝试被周配额阻断，**Cursor 的 M3 新能力仍未验证**。`v0.3.0` 发布后，**Claude Code 与 DeepSeek Harness 各完成一次 M3 单会话实测**（各有边界，不构成多会话支持性验收）；覆盖细节、版本与原始记录摘要见[兼容性记录](docs/compat.md)、[v0.2.0 自举与复测证据](docs/evidence/v0.2.0-selfhost-and-host-retest.md)与[v0.3.0 M3 真实宿主补测证据](docs/evidence/v0.3.0-m3-host-retest.md)。

- [x] 需求文档、架构设计草案、开发计划
- [x] 仓库基线：README、许可证、贡献指南、Agent 说明、忽略规则
- [x] M1：领域内核与持久化闭环（多进程并发认领、租约/fencing、文档修订 CAS、产出/沉淀/升格）
- [x] M2 实现：官方 Python MCP SDK stdio 适配、结构化的成功/错误信封、SKILL 与参考文档、本地自动化测试
- [x] M2 验收：Cursor CLI 与 Codex CLI 真实多会话实测记录、发布 `v0.1.0`
- [x] M3：搜索、归档/恢复、休眠与来源提示、幂等键、JSON/Markdown 快照导出与非覆盖式导入；Codex 双会话自举复测、128 项自动化、四组远端 CI 与 `v0.2.0` 发布
- [x] M4 第一切片：固定版本 SHA 的 CI/发布工作流、标签驱动 sdist/wheel 构建、干净 venv 与 `uvx` 的 CLI/MCP 冒烟、受开关保护的 PyPI Trusted Publishing 配置、`v0.3.0`
- [ ] M4 其余候选（按真实反馈逐项评审）：PyPI 实际上传、叶子依赖、写范围提示、宿主插件/MCPB/注册表元数据等

## 快速开始

### 1. 安装并初始化工作区

**从 Git 标签安装（当前 `v0.16.1`）：** 不克隆仓库，直接用 uv 安装到用户工具环境。`task-tree` 目前**尚未发布到 PyPI**，所以必须带 `--from "git+...@v0.16.1"`，不能省略为 `uvx --from task-tree`。

```bash
uv tool install --from "git+https://github.com/ayukyo/task-tree.git@v0.16.1" task-tree
task-tree --version
task-tree init ~/work/my-project --actor alice --json
```

若 `task-tree` 不在 PATH，执行 `uv tool update-shell` 重开终端，或查看 `uv tool dir --bin`；也可以不常驻安装，用 `uvx --from "git+https://github.com/ayukyo/task-tree.git@v0.16.1" task-tree <子命令>` 临时运行。Windows 上使用相同命令，把工作区路径换为本地路径。查看可见树可运行 `task-tree overview ~/work/my-project --max-depth 2`（或 `--json`）；查看单个节点可运行 `task-tree show <node-id> ~/work/my-project --json`；从文档元数据取到 ID 后可运行 `task-tree doc <document-id> ~/work/my-project`（或 `--json`）；查看工作队列可运行 `task-tree leaves ~/work/my-project --status open --status blocked --limit 20 --json`；检索已有知识可运行 `task-tree search "发布" ~/work/my-project --type document --limit 10 --json`（重复 `--type` 可组合类型，先过滤再分页）；审计历史可运行 `task-tree history ~/work/my-project --type leaf.claimed --type output.created --actor alice --limit 20 --json`；列出文档修订可先运行 `task-tree revisions <document-id> ~/work/my-project`（或 `--json`）；排查已有工作区时可先运行 `task-tree doctor ~/work/my-project`（或 `--json`），它只读检查现有数据库，不会替你初始化或迁移。

**从源码安装（开发与贡献）：**

Windows PowerShell：

```powershell
git clone https://github.com/ayukyo/task-tree.git
Set-Location task-tree
uv venv --python 3.12
uv pip install --python .venv\Scripts\python.exe -e ".[dev]"
.\.venv\Scripts\task-tree.exe init D:\work\my-project --actor alice --json
```

Linux / macOS：

```bash
git clone https://github.com/ayukyo/task-tree.git
cd task-tree
uv venv --python 3.12
uv pip install --python .venv/bin/python -e ".[dev]"
.venv/bin/task-tree init ~/work/my-project --actor alice --json
```

`init` 会在目标工作区创建 `.task-tree/tree.db` 与主干节点。详细安装方式、Python 门面示例、构建与发布冒烟见[开发与测试说明](docs/development.md)。

### 2. 让 Agent 宿主启动 MCP Server

`task-tree mcp` 是 **stdio** 服务，由宿主作为子进程启动，不要直接在交互终端里运行。下面是通用 stdio 配置形状，具体配置文件位置与字段名以宿主版本文档为准：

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

Linux / macOS 将 `command` 换成本项目的 `.venv/bin/task-tree`。`--workspace` 省略时依次读取 `TASK_TREE_WORKSPACE`、当前目录；`--actor` 省略时依次读取 `TASK_TREE_ACTOR`，仍没有则生成进程内临时标签 `agent-*`，并在工具结果 `meta` 中标记 `temporary_actor: true`。每个会话如需被人类识别，建议配置不同的稳定 actor。

接入前请确认正在使用的宿主版本能启动 stdio MCP；当前仓库的[兼容性记录](docs/compat.md)会如实列出已实测与未实测的宿主，不把配置示意当作验证结论。`v0.1.0` 实际验收通过的 Windows 宿主路径是 **Cursor CLI / Codex CLI 从 Windows 启动 `wsl.exe`，由 WSL2 Python 运行 MCP Server**；具体配置、技能放置目录与覆盖边界见[开发与测试说明第 5 节](docs/development.md#5-在-agent-宿主中接入-mcp-与-skill)。

### 3. 安装 SKILL

[skills/task-tree](skills/task-tree/SKILL.md) 是独立目录（`SKILL.md` + `references/`）。将它复制或链接到宿主的技能发现位置（项目级或用户级），或仅把 `SKILL.md` 作为项目指令交给 Agent 阅读；具体目录与启用方式随宿主版本而异。本轮实测中，完整目录放在 Cursor 的 `.cursor/skills/task-tree/` 与 Codex 的 `.agents/skills/task-tree/` 后均被真实会话读取；SKILL 只定义工作方式，所有持久化与并发规则仍由 MCP Server 强制。

### 4. 导出、审阅与恢复

快照由已安装的 `task-tree` CLI（或 Python `TaskTree` 的 `export_snapshot` / `export_markdown` / `import_snapshot`）提供，**不是 MCP 工具**：

```powershell
$tt = ".\.venv\Scripts\task-tree.exe"
& $tt export D:\work\my-project -o D:\work\tree.json
& $tt export D:\work\my-project --format markdown -o D:\work\review.md
& $tt import D:\work\tree.json D:\work\restored --actor alice
```

Linux / macOS 将 `$tt` 换成 `.venv/bin/task-tree` 并按 shell 语法传参。也可在 Python 中调用 `TaskTree.open(...).export_snapshot()` / `export_markdown()` 与 `TaskTree.import_snapshot(target, actor=..., snapshot=...)`。

- **JSON 是唯一可导入格式**：包含树结构与全部持久化历史（文档修订、认领、产出、沉淀、事件、幂等记录）以及 SHA-256 校验值；导入只接受全新工作区，不覆盖已有数据库，也不做合并。
- **Markdown 只用于审阅**：包含结构、当前修订、有效状态与知识摘要，刻意省略历史修订、认领令牌、事件与幂等记录，**不能导入**。
- **敏感性与备份边界**：JSON 会原样保留活动认领的 `claim_id`/`fence` 与完整历史，按敏感文件保管，不要发进聊天或公开仓库；它是时点快照，不是实时热备份、跨机同步或访问控制机制。

### 5. 运行检查

```powershell
.\.venv\Scripts\python.exe -m pytest -q
uv tool run ruff check .
uv tool run ruff format --check .
```

## 当前能力与限制

- **21 个 MCP 工具**：17 个 P0 工具覆盖读取、结构、状态、文档、认领与知识（`tree_overview`、`node_get`、`doc_get`、`branch_add`、`leaf_add`、`leaf_edit`、`leaf_promote`、`leaf_block`、`leaf_reopen`、`doc_create`、`doc_revise`、`leaf_claim`、`leaf_renew`、`leaf_release`、`leaf_finish`、`output_add`、`sediment_add`），加上 M3 的只读搜索 `search`、分支归档 `branch_archive` 与恢复 `branch_restore`，以及 `v0.5.0` 的只读叶子工作队列 `leaf_list`。`tree_overview` 可显示派生休眠提示、按需包含归档节点，并直接列出每个节点的活动认领人（`active_claim.actor`/`expires_at`，不含凭据）；`leaf_list` 按有效状态、当前有效认领人与分支子树以 AND 组合筛选叶子，返回稳定分页摘要，默认隐藏归档子树且不返回凭据；`node_get` 对文档来源叶子提示来源是否已更新；`output_add`/`sediment_add` 支持可选 `idempotency_key`。参数、结果信封和错误码见 [SKILL 工具参考](skills/task-tree/references/tools.md)。
- **真实宿主覆盖**：`v0.1.0` 在 Cursor CLI `2026.11.22-e9042b2` 与 Codex CLI `0.167.0-alpha.3.2` 上完成多会话验收；`v0.2.0` 新工具与快照由 Codex CLI 的两个独立会话完成自举复测，Cursor CLI 的 M3 复测因周配额阻断未执行，不能把 v0.1.0 的 Cursor 记录外推到新能力。`v0.3.0` 发布后，Claude Code `2.1.351` 与 DSH `0.3.0-rc.1` 各完成一次 M3 单会话实测（各用独立工作区；没有并发、租约接手或原会话恢复证据，不写成“已支持”）。已验证路径为 Windows 宿主 + WSL2 MCP Server。覆盖细节、未验证宿主与原始记录摘要见[兼容性记录](docs/compat.md)、[v0.1.0 验收证据](docs/evidence/v0.1.0-host-acceptance.md)、[v0.2.0 复测证据](docs/evidence/v0.2.0-selfhost-and-host-retest.md)与[v0.3.0 M3 补测证据](docs/evidence/v0.3.0-m3-host-retest.md)。
- **可携带快照（CLI / Python，非 MCP 工具）**：`task-tree export` 从单个一致性读事务导出 JSON 或 Markdown；`task-tree import` 严格校验格式版本、SHA-256 摘要、表结构与业务不变量后，先构建临时数据库再原子发布到全新工作区，从不覆盖已有工作区，也不合并。JSON 保留全部表与凭证，Markdown 为有损只读审阅视图。用法与边界见[开发与测试说明](docs/development.md#4-cli-用法)和[架构设计](docs/architecture.md)。
- **只读工作区诊断（CLI，非 MCP 工具）**：`task-tree doctor [path] [--json]` 检查已有目录和数据库的可用性、schema 版本、SQLite 完整性、外键、项目根与节点计数；不初始化、不迁移、不修复、不更改任务状态。旧 schema 为 warning、健康检查退出 0、错误退出 1；适合在升级、迁移或排障前确认当前状态，不是备份或自动修复器。
- **终端叶子工作队列（CLI，非 MCP 工具）**：`task-tree leaves [path]` 复用 `leaf_list` 的过滤器、有效状态/认领人派生、归档边界、稳定分页与凭据隐藏规则，提供人读摘要和 `--json`。默认 `--limit 50`，支持 `--status`、`--claimed-by`、`--branch`、`--cursor`、`--include-archived`；仅查询，不认领、不写入任务。它打开已有数据库时与普通命令一样执行正常迁移检查，不是 `doctor` 那样的只读连接，也不承诺文件系统零副作用。
- **终端只读树总览（CLI，非 MCP 工具）**：`task-tree overview [path]` 复用 `tree_overview` 的可见节点骨架、归档过滤、休眠提示、活动认领摘要（仅 `actor`/`expires_at`）、稳定分页与截断原因，默认输出按实际父子关系缩进的人读树，`--json` 返回 `command`/`version`/`workspace` 与领域结果。默认 `--max-depth 2`、`--limit 100`，支持 `--cursor`、`--include-archived`、`--dormant-after-days`；它不初始化、不认领、不写任务或事件，缺库返回 `NOT_FOUND`。与普通命令一样，打开已有数据库时执行正常迁移检查，不是 `doctor` 式只读连接。
- **终端只读知识检索（CLI，非 MCP 工具）**：`task-tree search <query> [path]` 复用 `TaskTree.search` 在节点标题/说明、当前文档修订、产出与沉淀摘要中检索，不区分大小写并返回有界摘要、类型与所属节点。默认 `--limit 20`（1–50），支持 `--cursor`、可重复的 `--type`（`node`/`document`/`output`/`sediment`，先过滤再分页）、`--include-archived`、`--json`；归档内容默认隐藏。它缺库返回 `NOT_FOUND` 且不初始化，不认领、不写任务或事件，输出不含认领凭据；打开已有数据库时仍经过正常迁移检查，不是 `doctor` 式只读连接。
- **终端只读节点上下文（CLI，非 MCP 工具）**：`task-tree show <node_id> [path]` 复用 `node_get`，显示单个分支或叶子的字段、有效状态、活动认领摘要、来源更新、子节点、文档元数据、产出与沉淀；不返回文档正文或 `claim_id`/fence。四个分节分别支持 `--children-limit`/`--docs-limit`/`--outputs-limit`/`--sediments-limit`（默认 50/50/20/20，1–100）与对应 `--...-cursor`、`--include-archived`、`--json`。缺库不初始化，只查询，不认领、不写任务或事件；打开已有数据库时仍执行正常迁移检查，不是 `doctor` 式只读连接。
- **终端只读文档正文（CLI，非 MCP 工具）**：`task-tree doc <document_id> [path]` 复用 `doc_get`，默认读取最新修订，`--revision N` 读取指定历史修订；输出文档/节点/角色、修订号与是否最新、标题、创建者/时间、正文 SHA-256、可选备注与完整正文，支持 `--json`。归档分支中文档默认拒绝，显式 `--include-archived` 才可读取；缺库不初始化，只查询，不认领、不创建或改写文档、不写任务或事件；打开已有数据库时仍执行正常迁移检查，不是 `doctor` 式只读连接。
- **终端只读修订目录（CLI，非 MCP 工具）**：`task-tree revisions <document_id> [path]` 复用 `doc_revisions`，默认按修订号从新到旧列出文档身份、最新修订号与每条的 Revision ID、标题、创建者/时间、正文 SHA-256 和可选备注，不返回正文。默认每页 20（1–100），`--before N` 只取严格小于 N 的修订并返回 `next_before`；归档文档默认拒绝，显式 `--include-archived` 才可读取；支持 `--json`，不写任务或事件。
- **终端只读审计时间线（CLI，非 MCP 工具）**：`task-tree history [path]` 复用 `TaskTree.event_list` 按 `seq` 从新到旧列出场景元数据：`seq`、`type`、`actor`、`entity_type`、`entity_id`、`created_at`。默认 `--limit 20`（1–100），`--before N` 只取严格更早的事件，`--type`/`--actor` 精确过滤；归档工作区只读仍可审计。输出白名单不包含 `payload_json`、`claim_id`、fence 或任务正文；认领事件将实体规范化为对应叶子，`actor` 是事件记录的标签而非认证身份，也不是实时在线状态。缺库不初始化，只查询，不写事件或任务，不是第 22 个 MCP 工具；打开已有数据库时仍执行正常迁移检查，不是 `doctor` 式只读连接。
- **只做本地单机协作**：每个工作区一个 SQLite 数据库，同一机器上的多个 MCP 进程可共享；没有 HTTP 服务、账号体系或跨机同步。
- **结构化错误**：领域错误以 `{"ok": false, "error": {"code": ...}, "meta": ...}` 返回，`isError` 为真；调用方按 `error.code` 分支，不解析文案。
- **分发现状（v0.3.0）**：支持从 Git 标签用 `uv tool install` / `uvx` 安装运行；发布工作流生成 wheel 与 sdist 并在干净虚拟环境中验证 CLI 与 MCP stdio。PyPI 可信发布通道已写好但尚未配置启用（未上传任何包）；MCPB、MCP Registry、Claude Code 插件等打包未实现。
- **尚未交付**：叶子依赖、写范围提示、宿主插件/单文件分发属于后续 M4 候选，当前不提供；导出/导入不提供远端同步、部分合并或实时热备份。Cursor 的 M3 新能力复测仍未验证；Claude Code 与 DSH 只完成 M3 单会话补测，多会话协作/租约恢复验收仍未完成；CodeBuddy、WorkBuddy 等宿主未验证。

## 文档导航

| 文档 | 内容 |
| --- | --- |
| [需求文档](docs/requirements.md) | 定位、目标与非目标、核心概念与不变量、分级功能需求、非功能需求、MVP 验收口径。 |
| [架构设计](docs/architecture.md) | 组件分层、数据模型、认领/租约/fencing 并发协议、修订 CAS、已实装 MCP 工具面与 SKILL 协议。 |
| [开发计划](docs/development-plan.md) | M0–M4 里程碑、退出标准、测试策略、风险、需求追踪与完成定义。 |
| [开发与测试说明](docs/development.md) | 环境、测试、CLI/Python 用法、MCP 配置、构建冒烟与 CI 说明。 |
| [兼容性记录](docs/compat.md) | 实际验证过的宿主、版本、场景与证据；未验证项明确标注。 |
| [v0.1.0 验收证据](docs/evidence/v0.1.0-host-acceptance.md) | 真实宿主验收的环境、叶子/认领/产出 ID、场景边界与原始记录清单。 |
| [v0.2.0 自举与复测证据](docs/evidence/v0.2.0-selfhost-and-host-retest.md) | 两个独立 Codex 会话的自举、实测结果与边界。 |
| [v0.3.0 分发与安装验证记录](docs/evidence/v0.3.0-distribution-verification.md) | 发布工作流、干净 venv 与 `uvx` 的 CLI/MCP 冒烟、自动化与远端 CI 证据。 |
| [v0.3.0 M3 真实宿主补测证据](docs/evidence/v0.3.0-m3-host-retest.md) | Claude Code 与 DSH 各一次 M3 单会话实测：环境、数据库回查、快照往返、边界与原始日志哈希。 |
| [v0.3.0 全局宿主安装验证](docs/evidence/v0.3.0-global-host-install.md) | 稳定标签安装到维护者本机 Claude Code 与 Codex 的全局 SKILL/MCP：产物摘要、只读实测与边界。 |
| [v0.4.0 发布验证记录](docs/evidence/v0.4.0-release-verification.md) | `tree_overview.active_claim` 增量的自动化、构建摘要、远端 CI、标签发布结果与边界。 |
| [v0.4.0 全局宿主安装验证](docs/evidence/v0.4.0-global-host-install.md) | 稳定 `v0.4.0` 同步到本机 WSL2 与两套宿主的产物/技能摘要、只读实测与边界。 |
| [v0.4.1 发布验证记录](docs/evidence/v0.4.1-release-verification.md) | 工具安全注解契约校准的本地回归、工作树构建摘要、远端 CI 与标签发布结果。 |
| [v0.4.1 全局宿主安装验证](docs/evidence/v0.4.1-global-host-install.md) | 从稳定标签构建安装 `0.4.1`、同步两处全局 SKILL、真实只读调用（含 Codex 首次失败）与边界。 |
| [v0.5.0 发布验证记录](docs/evidence/v0.5.0-release-verification.md) | 叶子工作队列的本地回归、标签构建摘要、远端 CI/Release、本机 Claude Code 与 Codex 同步及真实只读 `tree_overview`/`leaf_list` 调用。 |
| [v0.6.0 发布验证记录](docs/evidence/v0.6.0-release-verification.md) | 只读 `doctor` 的自动化、构建冒烟、远端 CI/Release 与本机 Claude Code/Codex 同步验证。 |
| [v0.7.0 发布验证记录](docs/evidence/v0.7.0-release-verification.md) | 终端 `leaves` 工作队列的自动化、构建冒烟、远端 CI/Release、标签安装与本机 Claude Code/Codex 同步验证。 |
| [v0.7.1 发布验证记录](docs/evidence/v0.7.1-release-verification.md) | 宿主可见技能文档补齐、防回归测试、补丁发布与 Claude Code/Codex 真实只读复测。 |
| [v0.8.0 发布验证记录](docs/evidence/v0.8.0-release-verification.md) | 终端只读树总览 `overview` 的自动化、标签构建与安装、远端 CI/Release，以及本机 Claude Code/Codex 技能同步与真实只读验证。 |
| [v0.9.0 发布验证记录](docs/evidence/v0.9.0-release-verification.md) | 终端只读知识检索 `search` 的自动化、标签构建与安装、远端 CI/Release，以及本机 Claude Code/Codex 技能同步与真实只读验证。 |
| [v0.9.1 发布验证记录](docs/evidence/v0.9.1-release-verification.md) | 技能参考响应示例版本契约的测试先行、标签构建与安装、远端 CI/Release，以及本机 Claude Code/Codex 同步与该示例的读取验证。 |
| [v0.10.0 发布验证记录](docs/evidence/v0.10.0-release-verification.md) | 终端只读 `show` 的测试先行、本地回归、标签构建与安装、远端 CI/Release，以及本机 Claude Code/Codex 同步与只读节点上下文验证。 |
| [v0.11.0 发布验证记录](docs/evidence/v0.11.0-release-verification.md) | 终端只读 `doc` 的测试先行、本地回归、标签构建与安装、远端 CI/Release，以及本机 Claude Code/Codex 同步与只读文档正文验证。 |
| [v0.12.0 发布验证记录](docs/evidence/v0.12.0-release-verification.md) | 终端只读 `revisions` 的测试先行、本地回归、标签构建与安装、远端 CI/Release，以及本机 Claude Code/Codex 同步与只读验证。 |
| [v0.13.0 发布验证记录](docs/evidence/v0.13.0-release-verification.md) | 搜索类型分面的测试先行、本地与远端回归、标签构建与安装、远端 CI/Release，以及本机 Claude Code/Codex 同步与只读验证。 |
| [v0.14.0 发布验证记录](docs/evidence/v0.14.0-release-verification.md) | 终端工作队列多状态筛选的测试先行、本地回归、标签构建与安装、远端 CI/Release，以及本机 Claude Code/Codex 同步与只读验证。 |
| [v0.16.0 发布验证记录](docs/evidence/v0.16.0-release-verification.md) | 修复 `history` 多值筛选契约：测试先行、本地回归、标签构建与安装、远端 CI/Release，以及本机 Claude Code/Codex 同步与只读验证。 |
| [v0.16.1 文档校准记录](docs/evidence/v0.16.1-doc-truth-verification.md) | 当前文档版本/安装标签与 `v0.16.0` 实现对齐、纠正事件历史载荷读取边界、重复说明清理与契约测试先红后绿；无运行时行为变化。 |
| [v0.15.0 发布验证记录](docs/evidence/v0.15.0-release-verification.md) | 终端只读审计时间线 `history` 的测试先行、本地回归、标签构建与安装、远端 CI/Release，以及本机 Claude Code/Codex 同步与只读验证。 |
| [SKILL 入口](skills/task-tree/SKILL.md) | 面向 Agent 的使用协议；工具速查与失败恢复在 `references/`。 |
| [变更记录](CHANGELOG.md) | 版本变更与已知限制。 |
| [文档索引](docs/README.md) | 阅读顺序与文档维护约定。 |

## 参与贡献

最需要的反馈是真实多会话使用场景、宿主接入差异、并发与恢复反例，以及当前版本中的缺陷报告。贡献方式见 [CONTRIBUTING.md](CONTRIBUTING.md)；在本仓库中工作的 AI Agent 请先阅读 [AGENTS.md](AGENTS.md)。

## 许可证

采用 [Apache License 2.0](LICENSE)，版权声明为 “task-tree contributors”。
