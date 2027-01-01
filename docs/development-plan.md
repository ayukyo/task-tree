# task-tree 开发计划与测试策略

| 项目 | 内容 |
| --- | --- |
| 文档状态 | 草案 v1.0（M1/M2 已作为 `v0.1.0`、M3 已作为 `v0.2.0`、M4 分发基线已作为 `v0.3.0` 交付；`v0.4.x` 至 `v0.16.2` 交付只读视图、工作队列与审计筛选；`v0.18.0` 增加搜索分支范围，`v0.19.0` 增加审计实体过滤，`v0.19.1` 技能按需加载，`v0.20.0` 增加只读审计时间窗，`v0.21.0` 增加增量续读下界，`v0.22.0` 增加审计正序回放，`v0.23.0` 补齐 `filters.before_seq` 回执与人读 `Filters` 上界，`v0.24.0` 增加终端分页续读指引，`v0.25.0` 增加终端领域错误可操作提示，`v0.26.0` 增加文档修订正序回放与定向续读，`v0.27.0` 增加 MCP 修订目录、`v0.27.1` 修复安装冒烟工具清单，`v0.28.0` 增加 MCP 脱敏审计时间线，`v0.29.0` 增加树总览分支焦点与有界子树，`v0.29.1` 补齐其深度零与焦点绑定游标契约，`v0.30.0` 将列表续页游标绑定规范化查询范围，`v0.31.0` 为树总览续页绑定完整渲染上下文，`v0.32.0` 支持仅凭不可变修订 UUID 定点读取历史正文，`v0.33.0` 为节点读取增加根到父的祖先路径，`v0.34.0` 为每个祖先增加当前摘要文档元数据指针，`v0.35.0` 为同一文档的修订增加有界只读文本差异，`v0.36.0` 增加按 ID 完整读取产出与沉淀，`v0.37.0` 增加文档正文有界行窗口读取，`v0.38.0` 增加文档修订有界行定位，`v0.39.0` 为文档定位增加可选有界邻接上下文预览，`v0.40.0` 增加只读有界 Markdown ATX 文档大纲，`v0.41.0` 在同一只读大纲补齐单行 Setext 标题，`v0.42.0` 为每个大纲标题增加整篇计算的闭区间 `section_end_line`，`v0.43.0` 为大纲标题增加先于计数分页的闭区间级别范围并保持整篇章节终点，`v0.44.0` 为终态叶子增加由最新完成事件派生的只读完成时间，`v0.45.0` 为只读大纲标题增加全篇父标题源行号，`v0.46.0` 为树总览增加按整棵子树近期活动的同级排序 `sort`，`v0.47.0` 为叶子工作队列增加按叶自身最近更新的排序 `sort`，`v0.48.0` 为同一队列增加按最近终态完成时间的 `sort=closed`、`v0.49.0` 为树总览节点增加整棵当前可见子树叶状态汇总 `subtree_leaf_status_counts`、`v0.50.0` 为树总览增加按整棵可见子树叶状态筛选的 `leaf_statuses`、`v0.51.0` 为叶子工作队列每项增加直接父分支标题 `parent_title`、`v0.52.0` 为树总览顶层增加整棵所选范围可见子树叶状态汇总 `scope_leaf_status_counts`、`v0.53.0` 为叶子工作队列增加按叶自身标题连续片段筛选 `title_contains`、`v0.54.0` 为叶子工作队列增加无有效认领筛选 `unclaimed`、`v0.55.0` 为同一队列增加规范化标题升序排序 `sort=title`、`v0.56.0` 为同一队列增加最早更新优先排序 `sort=updated_asc`；M4 其余候选待反馈评审）；`v0.57.0` 为工作队列增加半开更新时间窗筛选 `updated_since`/`updated_before` 已实装；`v0.58.0` 终端工作队列人读更新时间、`v0.59.0` 终端树总览可选活动时间行已实装、`v0.60.0` 终端节点上下文可选节点自身更新时间、`v0.61.0` 叶子工作队列按需返回存储详情已实装；`v0.62.0` 叶子工作队列当前可认领筛选已交付；`v0.63.0` 叶子工作队列匹配集五态状态分面计数已交付；`v0.64.0` 为只读叶子工作队列增加当前终态完成时间窗 `closed_since` / `closed_before` 已交付；`v0.65.0` 为只读叶子工作队列增加最早完成优先排序 `sort=closed_asc` 已交付；`v0.66.0` 为只读叶子工作队列增加按当前有效认领租约到期上界筛选 `lease_expires_before` 已交付；`v0.67.0` 为只读叶子工作队列增加按当前有效认领最早到期优先排序 `lease_expires_asc` 已交付；`v0.68.0` 为只读叶子队列增加当前有效认领筛选 `claimed`，与 `unclaimed` 互斥、绑定游标，仍 29 个 MCP 工具与 schema v3；`v0.69.0` 为只读叶子队列增加按直接父分支当前标题折叠值分组稳定排序 `sort=parent_title`，不改其他排序、筛选、计数或写入；`v0.70.0` 为只读叶队列增加直接父分支当前标题连续片段筛选 `parent_title_contains`，仅作为已知分支名称片段的窄化条件，复用折叠加 AND 筛选与游标绑定，不改持久化或其他行为和写入。 | `v0.71.0` 为只读叶队列每条目新增节点存储创建时间 `created_at`，默认与详情均返回，不改筛选、排序、其他字段、计数或写入；`v0.72.0` 为只读叶队列增加默认关闭的祖先分支路径投影 `include_ancestor_path`，仍只读、29 工具、schema v3；`v0.73.0` 仅将 CLI 人读 `path:` 改为 UTF-8 JSON 字符串数组以保留标题边界，JSON/MCP/领域与写入不变 | 本版 `v0.73.1` 为 CLI 祖先路径帮助文本一致性补丁，见 §1。 本版 `v0.74.0` 增加创建时间半开窗筛选，见 §1。 本版 `v0.75.0` 增加最新创建优先排序 `created_desc`，见 §1。
| 更新日期 | 2027-01-02 |
| 相关文档 | [需求文档](requirements.md) · [架构设计草案](architecture.md) |

> 本计划以**里程碑 + 退出标准**组织，不承诺具体日期。每个里程碑只有在退出标准有证据地满足后才算完成；未验证的项必须如实标注，不用“基本完成”代替。

## 1. 当前状态与计划原则

**`v0.1.0` 发布基线（历史状态）：** M0 文档与仓库基线已提交；M1 领域内核与持久化闭环已交付，提交 `9a2ced2` 上的四组合 CI（Windows/Linux × Python 3.10/3.14）[实际通过](https://github.com/ayukyo/task-tree/actions/runs/49981079561)。M2 的 MCP stdio 适配（官方 SDK `mcp 2.3.0`）、17 个 P0 工具、独立 SKILL 与参考文档、协议/契约测试已实装；本地完整套件 87 个用例在 WSL2 Linux + CPython 3.10.12 通过，Windows CPython 3.15.0 上的 79 项非 MCP 测试通过（该受限沙箱不能运行需要 loopback 的异步 MCP 测试），候选提交 `40cc74a` 的四组远端 CI[全部通过](https://github.com/ayukyo/task-tree/actions/runs/49988195084)。2026-12-17 在隔离工作区用 Cursor CLI `2026.11.22-e9042b2` 与 Codex CLI `0.167.0-alpha.3.2` 完成真实多会话验收：两家均完成独立交付与并发冲突；Codex 完整覆盖租约接手、旧凭证拒绝和恢复原会话后停止盲写；Cursor 的原会话恢复尝试被周配额阻断，明确标为未验证。Claude Code 与 DSH 未实测。验收范围、偏差与证据见[兼容性记录](compat.md)及[验收证据](evidence/v0.1.0-host-acceptance.md)。

**M3 已交付（`v0.2.0`，2026-12-17 发布）：** 第一切片包括 schema v3 迁移与 `idempotency_keys`、20 个 MCP 工具中的 3 个新增工具（`search`、`branch_archive`、`branch_restore`）、`tree_overview` 的归档过滤/休眠派生、`node_get.source_update`、`output_add`/`sediment_add` 可选幂等键；提交 `a3c39f7` 的四组远端 CI [全部通过](https://github.com/ayukyo/task-tree/actions/runs/50025100781)。第二切片新增仅 CLI/Python 提供的 JSON/Markdown 快照导出与非覆盖式导入、相应 SKILL、文档与 `tests/test_snapshot.py`；提交 `26b3635` 的[四组远端 CI 全部通过](https://github.com/ayukyo/task-tree/actions/runs/50038368867)，本地 WSL2 Linux + CPython 3.10.12 完整套件 **128 passed**（含真实 stdio MCP 协议层），Windows CPython 3.15.0 受限沙箱排除 MCP 测试后 **119 passed**。真实自举由两个独立 Codex CLI 会话在源码工作区完成：A 覆盖搜索/归档/恢复/幂等并沉淀，B 覆盖 JSON/Markdown 导出、全新目录恢复、重复导入拒绝并沉淀；详见[v0.2.0 自举与真实宿主复测证据](evidence/v0.2.0-selfhost-and-host-retest.md)。Cursor 的 M3 复测尝试被周配额阻断且没有工具调用，M3 新能力在 Cursor 上仍未验证；Claude Code、DSH 未实测。发布提交 `8cb4448` 同步版本号为 `0.2.0`、发布文档并修正一处测试夹具对随机 UUID 排序的隐式依赖（仅测试代码，不改领域、MCP、CLI 或快照生产代码）；该提交的[四组远端 CI 全部通过](https://github.com/ayukyo/task-tree/actions/runs/50046228763)。

**M4 分发基线已交付（`v0.3.0`，2026-12-17）：** 完成版本标签驱动的发布工作流、固定 commit SHA 的 Actions、先测试后构建的 sdist/wheel、全新 venv 与 `uvx --from <wheel>` 的真实 CLI/MCP stdio 安装冒烟、默认受仓库变量保护的 PyPI Trusted Publishing 配置，以及从 Git 标签 `uv tool install`/`uvx` 的可复现安装路径。本切片不增加 MCP 工具、不改变 schema/领域语义，也不新增宿主验收。WSL2 Ubuntu + CPython 3.10.12 完整套件 **132 passed**、Windows CPython 3.15.0 受限沙箱非 MCP **123 passed**，Ruff 与工作流 `actionlint` 通过；实现提交 `fc07846` 的[四组远端 CI 全部通过](https://github.com/ayukyo/task-tree/actions/runs/50076483322)。annotated tag `v0.3.0` 已推送，[Release run 50078223314](https://github.com/ayukyo/task-tree/actions/runs/50078223314) 的构建/安装冒烟 job 成功，PyPI job skipped；Windows 隔离环境从公开标签运行 `uvx` 与 `uv tool install` 均返回 `task-tree 0.3.0`，详见[v0.3.0 分发与安装验证记录](evidence/v0.3.0-distribution-verification.md)。**PyPI 上传开关保持关闭，未配置 PyPI Trusted Publisher，未执行任何包上传；`uvx --from task-tree` 在真实发布前仍不可用。**

**发布后 M3 宿主补测（`v0.3.0`，2026-12-17 文档补录）：** 按 m04717 的“M3 待验收项也要做”，在 `task-tree 0.3.0` 上补做了 Claude Code `2.1.351` 与 DSH `0.3.0-rc.1` 各一次真实 M3 单会话验收：两者均加载项目 SKILL，经 MCP 完成认领、产出、沉淀、检索、叶子完成闭环；DSH 另验证归档/恢复与可见性过滤，Claude Code 另验证 CLI JSON/Markdown 导出、全新目录恢复后 `data` 完全相等、重复导入与 Markdown 导入拒绝。独立只读回查数据库、原始 JSON 流与哈希，详见[v0.3.0 M3 真实宿主补测证据](evidence/v0.3.0-m3-host-retest.md)。这是发布后证据补录，不回改 `v0.3.0` 包或标签；**仅单会话**，没有双会话并发/租约接手/原会话恢复，不能据此宣称“已支持”；Cursor M3 仍被周配额阻断而未验证。

**`v0.4.0` 已发布（2026-12-18，自迭代增强）：** 用 `task-tree` 自己治理仓库时发现：`tree_overview` 只给节点与状态，协调者必须逐叶调用 `node_get` 才能看见谁正在执行。因此在总览节点条目增加只读 `active_claim`（`actor`、`expires_at` 或 `null`），不暴露 `claim_id`/fence；不改 schema、工具数或已有字段。功能实现提交 `66e126d` 的[四组远端 CI 全部通过](https://github.com/ayukyo/task-tree/actions/runs/50094020280)；`0.4.0` 版本回归为 WSL 完整套件 133 passed、Windows 非 MCP 124 passed、Ruff 与锁文件检查通过，本地 wheel 通过全新虚拟环境的 CLI + MCP stdio 冒烟。发布提交 `c0e5b3e` 的四组 CI [全部通过](https://github.com/ayukyo/task-tree/actions/runs/50096143806)；annotated tag `v0.4.0` 的[Release run 50096167455](https://github.com/ayukyo/task-tree/actions/runs/50096167455) 构建与安装冒烟成功，PyPI job skipped（仍未上传）。详见[v0.4.0 发布验证记录](evidence/v0.4.0-release-verification.md)。

**维护者本机全局宿主（`v0.3.0`，2026-12-17）：** 为让日常 Claude Code 与 Codex 会话不必每次配置项目级 MCP，已从稳定标签导出完整技能到两处用户级技能目录，用各自 CLI 注册用户级 stdio MCP，指向 WSL2 中持久安装的 `task-tree 0.3.0`。两套真实会话均经新注册的 MCP 调用 `tree_overview`，读到同一真实项目的 6 个可见节点；验证边界仅是安装与只读读取。后续约定是每个稳定里程碑（测试、证据与版本清晰后）同步更新两处全局环境，不安装开发工作树；步骤与证据见[v0.3.0 全局宿主安装验证](evidence/v0.3.0-global-host-install.md)。

**维护者本机全局宿主（`v0.4.0`，2026-12-18）：** 按上一项约定，从 annotated tag `v0.4.0` 干净导出并构建 wheel，在 WSL2 用 `uv tool install --force` 升到 `task-tree 0.4.0`；Claude Code 与 Codex 的两处用户级技能目录同步为该标签的完整三个文件，既有用户级 MCP 注册保留。实测 Claude Code `2.1.346` 与 Codex CLI `0.177.4` 各一次只读 `tree_overview` 均返回真实项目 `eb7b6e23-807e-49e0-a961-a2f8f44e7ac8`、5 个可见节点与 `meta.version=0.4.0`。该结果只证明安装落位和只读读取，不证明自动触发、写路径或并发；产物摘要、技能哈希与边界见[v0.4.0 全局宿主安装验证](evidence/v0.4.0-global-host-install.md)。

**`v0.4.1` 已发布（2026-12-18，自迭代契约校准）：** 用真实 MCP 客户端检查工具面时发现，`branch_archive`/`branch_restore` 对已归档/已恢复目标重复调用不产生新写入，却仍带保守的 `idempotentHint=false`；`leaf_promote` 单向不可降级并清空叶子专属字段，却仍声明非破坏。本版只修正这些注解与说明：前者设 `idempotentHint=true`，后者设 `destructiveHint=true`，其余写工具不变；工具数 20、schema v3、领域行为与已有字段不变。实现提交 `0df4f5d`、说明与 SKILL 提交 `046974a`；回归为 WSL 完整套件 133 passed、Windows 非 MCP 124 passed，Ruff、格式与锁文件检查通过，本地 wheel 在全新 WSL2 venv 中经真实 CLI + MCP stdio 冒烟。构建摘要、契约覆盖与发布边界见[v0.4.1 发布验证记录](evidence/v0.4.1-release-verification.md)。

**`v0.4.1` 远端与全局宿主验证（2026-12-18）：** 公开后实测：`046974a`（说明/SKILL 提交，含 `0df4f5d` 代码）[CI run 50100471547](https://github.com/ayukyo/task-tree/actions/runs/50100471547) 与发布提交 `1a48369` 的[CI run 50101778061](https://github.com/ayukyo/task-tree/actions/runs/50101778061) 四组均通过；按 `head_sha=0df4f5d` 无独立 run。annotated tag `v0.4.1` 的[Release run 50101817454](https://github.com/ayukyo/task-tree/actions/runs/50101817454) 构建/安装冒烟成功，PyPI job skipped（仍未上传）。维护者随后从该 tag 干净导出并构建 wheel，在 WSL2 用 `uv tool install --force` 安装 29 个包并确认 `task-tree 0.4.1`；完整 SKILL 从同一标签替换 `~/.claude/skills/task-tree` 与 `~/.agents/skills/task-tree`，保留用户级 MCP 注册。Claude Code `2.1.330` 与 Codex CLI `0.178.0-alpha.5` 最终各一次真实只读 `tree_overview` 返回同一项目与 7 个可见节点、`meta.version=0.4.1`；Codex 首次传入不支持的 `project_root` 失败，未计通过，新会话用 `{}` 重试成功。这只是安装落位与只读读取，不是自动触发、写路径或并发验收；标签构建摘要、技能哈希、会话与边界见[v0.4.1 全局宿主安装验证](evidence/v0.4.1-global-host-install.md)。

**`v0.5.0` 叶子工作队列（2026-12-18，自迭代读取增强）：** 在真实治理中，协调者需要逐叶调用 `node_get` 才能排查“哪些叶子进行中、由谁执行、某分支下还有什么待做”。本版新增第 21 个只读 MCP 工具 `leaf_list`，按有效状态、当前有效认领人、分支子树筛选（AND），提供稳定创建顺序分页与有界摘要；默认隐藏归档子树，不含文档历史或认领凭据。该值是读取时从现有租约与状态派生，不改变 schema v3、状态机、既有字段或写路径。功能提交 `1b5cd79`；`0.5.0` 本地回归为 WSL2 完整套件 **137 passed**、Windows 非 MCP **127 passed**，Ruff 格式/检查与锁文件检查通过。发布提交 `a16b333` 的四组 [CI run 50109589786](https://github.com/ayukyo/task-tree/actions/runs/50109589786) 全部通过；annotated tag `v0.5.0` 的 [Release run 50110105836](https://github.com/ayukyo/task-tree/actions/runs/50110105836) 构建/安装冒烟成功，PyPI job skipped（仍未上传）。维护者已从该标签干净构建并在 WSL2 安装 `task-tree 0.5.0`、把完整 SKILL 同步到 Claude Code 与 Codex 用户级目录，真实只读 `tree_overview {}` 与 `leaf_list {"status":"in_progress","limit":5}` 均成功；该证据只覆盖安装落位、连接与只读读取，不等同于自动触发、写路径或并发验收。完整摘要、会话、失败边界与产物见[v0.5.0 发布验证记录](evidence/v0.5.0-release-verification.md)。

**`v0.6.0` 只读工作区诊断（2026-12-18，自迭代运维增强）：** 当任务库打不开、schema 过旧或数据损坏时，直接启动 MCP 只返回笼统打开失败，维护者需要一个不写库、不迁移的检查入口。本版新增 CLI-only `task-tree doctor [path] [--json]`：只读打开已有 SQLite，核验目录、数据库、schema、完整性、外键与项目主干，并报告分支/叶子/归档节点计数；旧 schema 为 warning，过新/无 schema 为 error，有错误退出 1。它不初始化、不迁移、不修复、不修改任务状态，不是 MCP 工具；工具面仍为 21 个、schema 仍为 v3，写路径不变。活动 WAL 下只读连接可能更新 SQLite 共享内存边车，不承诺文件系统零副作用，但任务库内容不变。功能提交 `a681ee9`；`0.6.0` 本地回归为 WSL2 完整套件 **150 passed**、Windows 非 MCP **140 passed**，Ruff、格式与锁文件检查通过；本地 wheel 安装后 MCP 冒烟与用安装版诊断真实项目均通过。发布提交 `f439c2a` 的四组 [CI run 50120600773](https://github.com/ayukyo/task-tree/actions/runs/50120600773) 全部通过；annotated tag `v0.6.0` 的 [Release run 50121063866](https://github.com/ayukyo/task-tree/actions/runs/50121063866) 测试/构建/安装冒烟成功，PyPI job skipped。维护者已从标签干净构建并安装 `task-tree 0.6.0` 到 WSL2，将完整 SKILL 同步到 Claude Code/Codex 用户级目录；两宿主分别真实加载技能并用既有用户级 MCP 完成一次只读 `tree_overview`，均返回 `meta.version=0.6.0`、同一真实项目与 7 个可见叶子。该证据不等同于自动触发、写路径、租约或并发验收，详见[v0.6.0 发布验证记录](evidence/v0.6.0-release-verification.md)。

**`v0.7.0` 终端工作队列（2026-12-18，自迭代 CLI 增强）：** 领域工具 `leaf_list` 已支持筛选与分页，但人直接在终端查看待办时仍需记住 `--json` 的嵌套结构或调用 MCP。本版新增 CLI-only `task-tree leaves [path]`：复用 `leaf_list` 的有效状态、认领人、分支子树与归档边界，提供有限行的人读工作队列及单对象 JSON、稳定分页与错误信封；只查询不认领、不续租、不写事件，不是新的 MCP 工具。实现与发布准备提交 `79d417f` 的四组 [CI run 50127342131](https://github.com/ayukyo/task-tree/actions/runs/50127342131) 全部通过；`0.7.0` 本地回归为 WSL2 完整套件 **158 passed**、Windows 非 MCP **148 passed**，Ruff、格式与锁文件检查通过。annotated tag `v0.7.0` 的 [Release run 50127918865](https://github.com/ayukyo/task-tree/actions/runs/50127918865) 构建/安装冒烟成功，PyPI job skipped（仍未上传）。维护者已从该标签干净构建并在 WSL2 全局安装 `task-tree 0.7.0`，将完整 SKILL 同步至 Claude Code/Codex 用户级目录；两个宿主都真实加载技能并调用用户级 MCP，但技能参考没有说明 `leaves`，最终都报告 `cli_leaves_documented=no`，因此本版宿主文档同步不完整，详见[v0.7.0 发布验证记录](evidence/v0.7.0-release-verification.md)。

**`v0.7.1` 宿主可见技能文档补齐（2026-12-18，发布后文档补丁）：** 承接 `v0.7.0` 双宿主只读复测发现的缺口，在 `SKILL.md` 与 `references/tools.md` 说明只读 CLI `leaves` 的命令、筛选、分页、JSON 信封、缺库和不认领/不写入边界，并新增会先失败后通过的技能文档契约测试；`SKILL.md` 11992 字节，低于既有 12000 字节上限。本补丁不改运行时代码、MCP 工具面（21 个）、schema v3、状态机或写路径，也不改写 `v0.7.0` 标签。`0.7.1` 本地回归为 WSL2 完整套件 **159 passed**、Windows 非 MCP **149 passed**，Ruff、格式与锁文件检查通过；发布与双宿主文档复测见[v0.7.1 发布验证记录](evidence/v0.7.1-release-verification.md)。

**`v0.8.0` 终端只读树总览（2026-12-18，自迭代 CLI 增强）：** MCP 的 `tree_overview` 已提供可见节点骨架、归档/休眠、活动认领摘要与稳定分页，但终端直接查看仍需读 JSON 或调用宿主。本版新增 CLI-only `task-tree overview [path]`：复用领域 `tree_overview`，默认按真实父子关系缩进输出人读树并标出归档/休眠、活动认领、阻塞、截断原因与下一页游标；`--json` 返回领域结果并补充 `command`/`version`/`workspace`。它只查询，不认领、不续租、不写任务或事件；缺库返回 `NOT_FOUND` 而不初始化，已有库仍执行正常迁移检查（与 `doctor` 的只读连接不同）。MCP 工具面保持 21 个且不新增工具，schema 仍为 v3，既有字段、状态机与写路径不变。`SKILL.md` 与 `references/tools.md` 同步说明该命令及边界；`0.8.0` 本地回归为 WSL2 完整套件 **170 passed**、Windows 非 MCP **160 passed**，Ruff、格式与锁文件检查通过；发布与双宿主只读同步结果见[v0.8.0 发布验证记录](evidence/v0.8.0-release-verification.md)。

**`v0.9.0` 终端只读知识检索（2026-12-18，自迭代 CLI 增强）：** MCP 已有 `search`，但终端维护者不打开宿主时无法直接检索节点、文档、产出与沉淀。本版新增 CLI-only `task-tree search "<query>" [path]`：复用 `TaskTree.search` 的不区分大小写 Unicode 匹配、有界摘要、命中类型/所属节点与稳定游标分页，支持 `--limit`（默认 20、范围 1–50）、`--cursor`、`--include-archived` 与 `--json`；`--json` 补充 `command`/`version`/`workspace`。默认隐藏归档内容，查询非空且最多 200 字符。它只查询，不认领、不续租、不写任务或事件；缺库返回 `NOT_FOUND` 而不初始化，已有库仍执行正常迁移检查，也不替代 `doc_get` 阅读全文。MCP 工具面保持 21 个且不新增工具，schema 仍为 v3，既有字段、状态机与写路径不变。`SKILL.md` 与 `references/tools.md` 同步说明该命令及边界；`0.9.0` 本地回归为 WSL2 完整套件 **182 passed**、Windows 非 MCP **172 passed**，Ruff、格式与锁文件检查通过；发布与双宿主只读同步结果见[v0.9.0 发布验证记录](evidence/v0.9.0-release-verification.md)。

**`v0.9.1` 技能参考示例版本契约（2026-12-18，发布后文档补丁）：** `v0.9.0` 证据已披露 `references/tools.md` 的通用成功响应示例仍写 `0.8.0`，与运行时 `0.9.0` 不一致。本版把示例改为当前版本，并在 `tests/test_skill.py` 新增契约测试：解析 `references/*.md` 中所有 `ok: true` 且 `meta.server="task-tree"` 的 JSON 示例，要求其 `meta.version` 集合等于运行时 `task_tree.__version__`。先复现旧示例导致的失败，再以版本号与示例修正使其通过。仅改技能参考、包版本和测试，不新增依赖、不改领域行为、MCP 注册表（21 工具）、schema v3、CLI 或写路径；`0.9.1` 本地回归为 WSL2 完整套件 **183 passed**、Windows 非 MCP **173 passed**，Ruff、格式与 `uv lock --check` 通过。发布与双宿主同步见[v0.9.1 发布验证记录](evidence/v0.9.1-release-verification.md)。

**`v0.10.0` 终端只读节点上下文（2026-12-18，自迭代 CLI 增强）：** 终端已有 `overview`、`leaves` 与 `search`，但查看一个分支或叶子的状态、文档元数据、产出与沉淀仍必须调用 MCP 或自行读库。本版新增 CLI-only `task-tree show <node_id> [path]`：复用领域 `node_get`，输出单个可见节点的字段、有效状态、活动认领人/到期时间（不含凭据）、来源更新、子节点、文档元数据、产出与沉淀；四节各有独立上限（默认 50/50/20/20、范围 1–100）和不透明游标，支持 `--include-archived` 与 `--json`。它只查询，不认领、不续租、不写任务或事件，不返回文档正文、不替代 `doc_get`；缺库返回 `NOT_FOUND` 而不初始化。MCP 工具面保持 21 个且不新增工具，schema 仍为 v3，服务层、MCP 注册表、既有字段、状态机与写路径不变。`SKILL.md` 与 `references/tools.md` 同步说明该命令及边界；CLI 与技能文档契约测试先失败后通过。`0.10.0` 本地回归为 WSL2 完整套件 **189 passed**、Windows 非 MCP **179 passed**，Ruff、格式与 `uv lock --check` 通过；发布与双宿主只读同步见[v0.10.0 发布验证记录](evidence/v0.10.0-release-verification.md)。

**`v0.12.0` 终端只读修订目录（2026-12-18，自迭代 CLI 增强）：** `doc` 已能按修订号读取正文，但终端先要依赖其他入口才能发现一篇文档有多少修订、每条修订的标题/创建时间/备注/摘要。本版新增 CLI-only `task-tree revisions <document_id> [path]`：复用只读领域查询 `doc_revisions`，默认按修订号从新到旧，每页默认 20 条（1–100），`--before N` 只取严格小于 N 的修订；输出文档/节点/角色、最新修订号及每条修订的 Revision ID、修订号、创建标题、创建者/时间、正文 SHA-256 和可选备注，字段白名单不返回正文。归档文档默认返回 `ARCHIVED`，显式 `--include-archived` 才可读取；支持 `--json`，缺库返回 `NOT_FOUND` 且不初始化。只查询，不认领、不创建或修改修订、不写任务或事件。MCP 工具面保持 21 个，schema 仍为 v3，写路径未改。`SKILL.md` 与 `references/tools.md` 同步说明该命令及边界；技能文档契约先失败后通过。`0.12.0` 本地回归为 WSL2 完整套件 **198 passed**、Windows 非 MCP **188 passed**，Ruff、格式与 `uv lock --check` 通过；标签构建与双宿主同步结果见[v0.12.0 发布验证记录](evidence/v0.12.0-release-verification.md)。

**`v0.14.0` 终端工作队列多状态筛选（2026-12-18，自迭代终端增强）：** 协调者常需同时看待做与阻塞叶子，旧 `leaves --status` 一次只能选一个状态，多次调用无法共享分页与筛选。本版领域/MCP 的 `leaf_list` 新增可选 `statuses` 列表，CLI `--status` 可重复；合法值去重按固定顺序规范化，与 `claimed_by`、`branch_id` 按 AND 组合并在分页前过滤。单 `status` 和既有 JSON 兼容，二者并用、空/未知值返回 `INVALID_ARGUMENT`。MCP 仍 21 个工具，schema v3、只读语义和写路径未改。代码、技能/文档契约、本地回归、发布及双宿主验证见[v0.14.0 发布验证记录](evidence/v0.14.0-release-verification.md)。本地回归为 WSL2 完整套件 **211 passed**、Windows 非 MCP **201 passed**，Ruff 与锁检查通过。

**`v0.13.0` 搜索类型分面（2026-12-18，自迭代查询增强）：** 混合搜索已经支持关键词和归档过滤，但知道只想看文档或沉淀时仍要翻过其它类型的命中。领域 `TaskTree.search` 新增可选 `types`；MCP 同一 `search` 工具增可选 `types` 数组，CLI `task-tree search` 增可重复 `--type`。仅接受 `node`、`document`、`output`、`sediment`，去重后按固定类型顺序规范化；省略/`null` 为四类全选，空集合、未知值或错误类型返回 `INVALID_ARGUMENT`。过滤在分页之前，`total_matches`、`truncated`、`next_cursor` 只针对选定类型；归档过滤、大小写不敏感匹配、有界片段与只读边界不变。默认 CLI 人读格式不变，有过滤时输出 `Filters`；JSON 增加规范化 `types`。不新增 MCP 工具（仍 21）、表、schema（v3）、事件或写路径。`0.13.0` 本地回归为 WSL2 完整套件 **211 passed**、Windows 非 MCP **201 passed**，Ruff、格式与 `uv lock --check` 通过；标签构建、远端 CI 与双宿主只读同步结果见[v0.13.0 发布验证记录](evidence/v0.13.0-release-verification.md)。

**`v0.11.0` 终端只读文档正文（2026-12-18，自迭代 CLI 增强）：** 终端已能定位节点并通过 `show` 看见文档元数据，但读取主干/分支资料的正文仍需 MCP 宿主或读库脚本。本版新增 CLI-only `task-tree doc <document_id> [path]`：复用领域 `doc_get`，默认读取最新修订，`--revision N` 读取指定历史修订；人读输出文档/节点/角色、修订号与是否最新、标题、创建者/时间、正文 SHA-256、可选备注与完整正文。归档分支中的文档默认返回 `ARCHIVED`，显式 `--include-archived` 才可读取；缺库返回 `NOT_FOUND` 而不初始化，未知文档/修订与非法参数的领域错误沿用错误信封。支持 `--json`；只读取一个已存在修订，不认领、不创建或改写文档、不写任务或事件。MCP 工具面保持 21 个且不新增工具，schema 仍为 v3，服务层、MCP 注册表、既有字段、状态机与写路径不变。`SKILL.md` 与 `references/tools.md` 同步说明该命令及边界；技能文档契约测试先失败后通过。`0.11.0` 本地回归为 WSL2 完整套件 **193 passed**、Windows 非 MCP **183 passed**，Ruff、格式与 `uv lock --check` 通过；发布与双宿主只读同步见[v0.11.0 发布验证记录](evidence/v0.11.0-release-verification.md)。

**`v0.15.0` 终端只读审计时间线（2026-12-18，自迭代可审计性增强）：** 维护者过去核对谁在何时认领、完成或写入产出，仍需直接读事件表或调用非终端入口。本版新增 CLI-only `task-tree history [path]` 与只读领域查询 `event_list`，按事件序号倒序输出已记录元数据，支持 `--limit`/`--before`/精确 `--type`/`--actor`/`--json`。载荷被视为不可公开投影：认领事件仅规范化为叶子引用，输出不含 `claim_id`、fence 或载荷原文；actor 是声称标签，不代表认证或实时在线。它不修改领域状态、schema v3、MCP 工具面（仍 21 个）或写路径。验收覆盖事件脱敏、类型/actor过滤与分页、归档节点历史仍可见、缺库不初始化、CLI错误信封及真实 SQLite 写入后回查；先失败后通过。本地回归与发布见[v0.15.0 发布验证记录](evidence/v0.15.0-release-verification.md)。

**`v0.16.0` 历史审计多值筛选（2026-12-18，契约修复）：** 自用核对发现 `v0.15.0` 技能参考已声明 `history --type/--actor` 可重复，但 CLI 只保留最后一项且领域 `event_list` 只有单值参数，重复传参会静默漏事件。本版先补红测，再让领域 `event_list` 接受可选 `event_types`/`actors`（与旧单值互斥），CLI 两个标志可重复；同维多值 OR、类型与 actor 两维 AND，先去重再过滤分页。旧单值与 `filters.type`/`filters.actor` 保持兼容，`filters.types`/`filters.actors` 始终为规范化数组。只读/脱敏/归档/缺库/游标边界不变，不新增 MCP 工具（仍 21）、表、schema v3 或写路径。验收、本地回归与发布证据见[v0.16.0 发布验证记录](evidence/v0.16.0-release-verification.md)。

**`v0.16.1` 文档真实性校准（2026-12-18，文档契约修复）：** 发布后自用核对发现当前安装说明、开发计划推进重点和事件历史架构说明仍停留在旧版本，AGENTS 当前阶段重复了一句搜索分面历史说明，且文档把“响应不含 `payload_json`”误写成“SQL 不读取该列”。本版只修文档、版本元数据与契约测试：当前文档统一指向 `v0.16.1`，明确 SQL 读取 `payload_json` 仅用于提取认领事件的非秘密叶子 ID、响应白名单永不返回该列；保留历史版本事实与旧证据。先行的契约测试真实失败后通过，运行时代码、MCP 21 个工具、schema v3 与写路径未改。验证见[v0.16.1 文档校准记录](evidence/v0.16.1-doc-truth-verification.md)。

**`v0.16.2` 标准包许可证元数据（2026-12-19，分发元数据补丁）：** 下载包的用户和合规工具此前只能从旧式 `License` 字段读到许可证，无法获得标准 SPDX 表达式或显式许可证文件清单。本版将 `pyproject.toml` 迁移到 PEP 639，删除重复的旧 classifier，提升 Hatchling 下限到 1.26，并用轻量契约测试固定声明。没有运行时、MCP 工具面（仍 21 个）、schema v3 或写路径变化；验证见[v0.16.2 发布验证记录](evidence/v0.16.2-release-verification.md)。

**`v0.19.0` 审计历史实体过滤（2026-12-19，只读查询增强）：** 按实体追查一个分支、叶子或产出的审计轨迹，不再需要外部过滤有限页。领域 `TaskTree.event_list` 与 CLI `history` 新增 `entity_type`/`entity_id`（`--entity-type`/`--entity-id`），按响应中脱敏后的类型和 UUID 精确过滤；认领事件只显示规范化的 `leaf`/叶子 UUID，原始 `claim_id` 绝不作为可筛选凭据。与既有事件类型/actor 条件按 AND 组合，先过滤再分页；`filters` 兼容追加两个键。不新增 MCP 工具（仍 21 个）、表、schema v3 或写路径；待标签、远端验证和宿主同步后发布。

**`v0.19.1` 技能按需加载（2026-12-19，文档补丁）：** 常驻 `SKILL.md` 之前超过 11,990 字节，把每个错误码的恢复动作、完整返回信封和快照命令语法都留在每轮加载的提示中。本版只改技能文档、版本元数据与契约测试：主文压到 9,876 字节，错误矩阵按需读既有 `references/recovery.md`，快照导出/导入的命令与恢复限制按需读 `references/tools.md`；主文仍保留读写主流程、明确授权与敏感文件边界、提交重试规则及 `CLAIM_EXPIRED`/`FENCE_STALE`/`INVALID_CLAIM` 停写红线。体积预算与错误入口契约先红后绿，另以测试固定迁移后的快照命令位置和敏感信息提示。没有运行时、MCP 工具面（21 个）、CLI、schema v3 或写路径变化；本地与发布证据见[v0.19.1 发布验证记录](evidence/v0.19.1-release-verification.md)。

**`v0.20.0` 只读审计时间窗（2026-12-19，只读查询增强）：** 按时间范围核对事件仍要拉取有限页、由调用方自行筛选，可能漏掉窗口外记录或混淆时区。领域 `TaskTree.event_list` 与 CLI `history` 新增可选 `since`/`until`（`--since`/`--until`），只接受带显式 UTC 偏移的 ISO 8601，归一到 UTC 毫秒精度并截断更细精度；窗口左闭右开，单边窗口合法，反向返回 `INVALID_ARGUMENT`，等值为合法空窗口。时间条件与序号、类型、actor 在 SQL 按 AND 收窄，流式实体过滤与分页边界保持，`filters` 追加两个规范化键。它只读，不新增 MCP 工具（仍 21 个）、表、schema v3、事件或写路径。

**`v0.21.0` 增量审计续读（2026-12-19，只读查询增强）：** 已记住最大已读序号的维护者只需核对新事件，但旧 `before_seq` 只表达上界。领域 `TaskTree.event_list` 与 CLI `history` 新增可选 `after_seq`/`--after SEQ`，只返回序号严格大于下界的事件；最小合法值为 `0`。与 `before_seq`、类型、actor、实体及时间条件在分页前按 AND 组合，向更早翻页时保持同一下界，读完新切片后才推进游标。负值、非整数或反向窗口拒绝，相等为合法空窗；`filters` 追加 `after_seq` 或 `null`。仍只读，无新 MCP 工具（21 个）、表、schema v3、事件或写路径。

**`v0.22.0` 审计正序回放（2026-12-19，只读查询增强）：** 增量消费者已有下界，但默认倒序仍要求先取尾页再反排，无法按序号从旧到新自然流式消费。领域 `TaskTree.event_list` 与 CLI `history` 新增可选 `order`/`--order`，只接受字符串 `desc`（默认）或 `asc`，其他输入返回 `INVALID_ARGUMENT`。既有 `after_seq`/`before_seq`、脱敏实体、类型、actor 与时间窗仍在分页前组合。响应顶层回显 `order`；`next_before` 只用于倒序且还有匹配，`next_after` 只用于正序且还有匹配；`filters` 不变。消费者复用筛选边界并保存最高已返回序号，末页游标为 `null` 不等于清空检查点。仍只读，无新 MCP 工具（21 个）、表、schema v3、迁移、事件或写路径；先失败后通过的证据见[v0.22.0 发布验证记录](evidence/v0.22.0-release-verification.md)。

**`v0.23.0` 审计过滤回执（2026-12-20，自用缺陷修复）：** 真实按分支正序读取审计时发现，接口已按 `after_seq` 与 `before_seq` 过滤，但 `filters` 只回显下界，人读 `Filters` 也漏掉上界，复用切片的回执不完整。本版始终在 `filters` 返回整数上界或 `null`，设置 `--before` 时人读同时显示两个边界；并为双向分页的边界保留、回显更新和无界情况补契约测试。不改变过滤、排序、游标、脱敏、只读事务或写路径，不新增 MCP 工具（21 个）、表、schema v3 或迁移；证据见[v0.23.0 发布验证记录](evidence/v0.23.0-release-verification.md)。

**`v0.24.0` 终端分页续读指引（2026-12-20，终端自用摩擦修复）：** 人读游标已列出，但调用者仍需猜出下一轮应使用的是 `--cursor` 还是各分区专用参数，且容易只传游标而遗漏原筛选条件。`leaves`、`overview`、`search` 截断时说明复用筛选/查询与其他选项并以 `--cursor` 继续；`show` 四节给出各 `--*-cursor`；`revisions` 的 `--before` 行提醒复用其他选项。只有存在下一页才追加，旧行保留，JSON/分页/参数校验/领域及 MCP 接口/脱敏/只读语义、21 个工具、schema v3 与写路径均不变。证据见[v0.24.0 发布验证记录](evidence/v0.24.0-release-verification.md)。

**`v0.25.0` 终端领域错误可操作提示（2026-12-20，终端自用摩擦修复）：** 真实终端把两个 `--status` 值写成逗号分隔参数时，领域只返回 `status must be one of: ...` 与通用重试 hint，未说明这些选项需要逐值重复。`leaves --status` 与 `search --type` 的非法枚举现在在人读错误后追加精确示例，JSON 错误对象同步携带该 hint；`history` 的自由文本标签不误报，其他错误沿用原 hint（若有）。这是 CLI 错误呈现增量，不改变领域和 MCP 校验、退出码、输出/分页、21 个工具、schema v3、只读或写路径。证据见[v0.25.0 发布验证记录](evidence/v0.25.0-release-verification.md)。

**`v0.26.0` 文档修订正序回放与定向续读（2026-12-20，维护者自用摩擦修复）：** 只读 `revisions` 原先只能从新到旧翻阅，审计某个版本区间仍需读取并本地重排。领域 `TaskTree.doc_revisions` 与 CLI `revisions` 新增 `order`/`--order`（仅字符串 `desc`/`asc`）、严格下界 `after`/`--after`，与 `before` 组合并在分页前应用；非法方向、负下界与 `after > before` 拒绝，相等为合法空窗。响应回显 `order` 并新增 `next_after`；倒序 `next_before` 保持，末页 `null` 游标不清除调用方最高已读检查点。只读事务、归档可见性、正文边界、21 个 MCP 工具、schema v3 与写路径不变。证据见[v0.26.0 发布验证记录](evidence/v0.26.0-release-verification.md)。

**`v0.27.0` MCP 修订目录（2026-12-20，客户端自用摩擦修复）：** 修订目录的定向查询此前仅 CLI 可调用，MCP 客户端只能起子进程或使用返回正文的 `doc_get`。新增第 22 个只读 MCP 工具 `doc_revisions`，薄适配既有领域方法；提供 `document_id`、`limit`、`before`/`after`、`order`、`include_archived`，返回含标题与内容 SHA-256 的修订元数据，不读取或返回正文、正文片段。保留归档边界、方向化游标、合法空窗、只读快照与结构化错误；领域、CLI、表、schema v3、写路径不变。原标签的安装冒烟清单漏列新工具，Release 工作流失败；由 `v0.27.1` 修复，详见[v0.27.1 发布验证记录](evidence/v0.27.1-release-verification.md)。

**`v0.27.1` 发布一致性修复（2026-12-20，发布自检缺陷修复）：** `v0.27.0` 的真实 CI 全量测试通过，但三平台 Release 的安装 wheel 冒烟都因 `scripts/smoke_installed.py` 的 `EXPECTED_TOOLS` 仍停在上版本 21 个工具而失败。补丁只把 `doc_revisions` 加入安装冒烟的预期清单，并在发布契约测试中从 MCP 注册源码提取工具名对账；不移动已推送的 `v0.27.0` 标签，不改运行时行为。新增回归先真实失败再通过，完整本地/远端/安装/宿主证据见[v0.27.1 发布验证记录](evidence/v0.27.1-release-verification.md)。

**`v0.28.0` MCP 脱敏审计时间线（2026-12-20，客户端自用摩擦修复）：** MCP 可读树、节点、文档与修订，却仍要另起终端或 Python 才能核对变更来源。新增第 23 个只读 MCP 工具 `event_list`，薄适配既有领域方法；提供 `limit`、严格排他 `before_seq`/`after_seq`、`order`、时间窗、实体过滤、单值/多值事件类型，以及显式命名 `event_actor`/`event_actors` 的历史标签过滤。后者仅匹配写入方自述标签，不切换或认证调用身份；响应保持原领域脱敏白名单，认领事件只引用叶子，不返回原始认领 ID、fence、载荷或正文。方向化续页、末页游标、合法空窗、归档实体历史和只读快照沿用领域；不改 SQL 能力、字段、schema v3、表、迁移、CLI 或写路径。验证与分发边界见[v0.28.0 发布验证记录](evidence/v0.28.0-release-verification.md)。

**`v0.29.0` 分支焦点与有界子树（2026-12-20，真实 MCP 使用摩擦）：** 长寿命项目有多个中等分支，整树总览的分页仍迫使调用者枚举不相关范围。为既有只读 `tree_overview` 增加可选 `branch_id`：指定未归档分支后只返回焦点及其后代，`max_depth` 相对焦点计算，计数、深度截断与游标只覆盖所选子树，响应顶层返回实际焦点。默认主干模式兼容；缺失/非分支焦点与隐式读取归档焦点明确拒绝；脱敏认领摘要、项目级历史派生与只读事务不变。同名 MCP 工具增可选参数，CLI `overview --branch` 透传；仍 23 个工具、schema v3，不增表、迁移、CLI 写路径或其它工具。**`v0.29.1` 契约补丁：** 安装版实测暴露原标签 `max_depth=0` 被拒、通用游标只有偏移，不能按上述说明验收。补丁仅在焦点模式接受深度 0（只读分支头，不展开后代），主干仍至少 1；概览专用游标绑定规范化焦点或全项目模式，跨范围/旧格式拒绝并需从头分页；CLI/MCP 帮助同步，仍 23 工具、schema v3、只读。原标签保留，验证与分发边界见[v0.29.0 发布验证记录](evidence/v0.29.0-release-verification.md)及[v0.29.1 发布验证记录](evidence/v0.29.1-release-verification.md)。

**`v0.30.0` 续页游标范围绑定（2026-12-20，复核只读续页契约）：** 概览之外的不透明列表游标原先只记录偏移；换筛选、查询、分支或节点后复用旧游标可能在新序列静默错页。为 `leaf_list`、`search` 与 `node_get` 四个分节绑定规范化查询范围，保留等价参数与 `limit` 调整，改变范围、跨节点/分节或旧游标明确拒绝须从头分页；不扩展写入口或权限，仍 23 工具、schema v3。领域/CLI/MCP 回归、分发、安装、宿主与真实树回填见[v0.30.0 发布验证记录](evidence/v0.30.0-release-verification.md)。

**`v0.31.0` 树总览续页上下文绑定（2026-12-20，继续复核渲染选项）：** 概览游标原只验规范化焦点，变更深度、归档可见性或休眠阈值仍可能复用旧偏移。改为统一绑定焦点或全项目模式以及三项渲染选项；等价焦点写法与调整 `limit` 可续读，改上下文、跨入口或旧格式明确拒绝，须从第一页重读；不新增工具、表、schema 或写入口。回归、发布与真实树回填见[v0.31.0 发布验证记录](evidence/v0.31.0-release-verification.md)。

**`v0.32.0` 不可变修订 UUID 直读（2026-12-20，来源追踪摩擦）：** 沉淀只保存 `source_doc_revision_id`，原先仍需先找所属文档再枚举修订才能阅读。现让 `doc_get` 接受 `revision_id` 直接定位并返回当时正文，与 `document_id` 同用须匹配，和 `revision_no` 互斥；CLI 新增只读 `revision`，保持归档门禁、响应形状和旧入口。不增工具、表、schema 或写入口；领域先红后绿，CLI/MCP 随后补齐，发布与回填见[v0.32.0 发布验证记录](evidence/v0.32.0-release-verification.md)。

**`v0.33.0` 节点祖先上下文（2026-12-20，归属导航摩擦）：** 新会话只有叶子 ID，原先要逐级读 `parent_id` 才知道路径。`node_get`、CLI `show` 与 MCP 现在同时返回根到直接父节点的轻量 `ancestors`，每项只含 `id`/`kind`/`title`/自身归档标记；归档目标门禁、四节分页、工具数与 schema 不变。领域与 CLI 回归在实现后通过，随后补齐 MCP 断言与技能契约，未记录到先红后绿，发布与回填见[v0.33.0 发布验证记录](evidence/v0.33.0-release-verification.md)。

**`v0.34.0` 祖先摘要文档导航（2026-12-20，共享资料发现摩擦）：** 仅拿叶子 ID 的协作者可从 `ancestors` 知道归属，但仍需逐祖先读节点文档列表才能找到共享摘要。现在每个祖先附 `summary_document`：唯一当前 `summary` 文档最新修订的元数据，或 `null`；不选 `material`、不返回正文，须拿元数据 ID 再调 `doc_get`。元数据与节点文档列表同源；归档祖先只报告路径和元数据，读取摘要正文仍受归档门禁约束。CLI JSON 同增，人读对带摘要的祖先逐行打印仅元数据的 `Ancestor summary:`。仍 23 个 MCP 工具、schema v3，不增表、迁移、分页或写入口。领域和 CLI 先红后绿，MCP 正例实现后补齐；发布与回填见[v0.34.0 发布验证记录](evidence/v0.34.0-release-verification.md)。

**`v0.35.0` 文档修订只读文本差异（2026-12-20，修订对照摩擦）：** 修订目录与定点读取只解决定位和取全文，核对两版改动仍要另存两份正文再手动比较。领域 `doc_diff`、MCP 第 24 个只读工具与 CLI `diff` 因此接受同一文档的两个修订，返回有界统一格式逐行文本差异和总数/省略/截断信息；方向可指定但不要求旧到新，同文异号为空差异不代表元数据相同。归档默认拒绝且不泄漏正文，未知修订和越界参数走既定错误；不是语义判断、审查、合并、回滚或写入入口。领域与 CLI 先红后绿，MCP 和技能在实现后补齐；仍 schema v3，无新表、迁移或写入口。发布与回填见[v0.35.0 发布验证记录](evidence/v0.35.0-release-verification.md)。

**`v0.36.0` 完整产出与沉淀直读（2026-12-20，记录回读摩擦）：** 搜索/节点列表只给有界摘要，拿到产出或沉淀 ID 后仍需逐叶翻查或读父节点。领域新增 `output_get`/`sediment_get`，MCP 第 25/26 个只读工具与 CLI `output`/`sediment` 按 ID 返回完整摘要和引用，不加载父节点或来源正文、不泄漏认领凭据。产出按所属叶子归档门禁，沉淀仅按目标分支、来源归档或升格不隐藏；仍 schema v3，无新表、迁移或写入口。领域和 CLI 先红后绿，MCP/技能实现后补齐，发布与回填见[v0.36.0 发布验证记录](evidence/v0.36.0-release-verification.md)。

**`v0.37.0` 文档正文有界行窗口（2026-12-20，记录全文取回摩擦）：** 需要定位大文档中的一段时，完整 `doc_get` 会取回整篇正文。新增 `doc_excerpt`/CLI `excerpt`，从 1 起始的逻辑行位置返回有界窗口、总数和 `next_start_line`；LF 归一且省末尾换行，不替代精确原文读取。领域与 CLI 先红后绿，MCP 在实现后补齐；仍 schema v3、27 个工具、无新表、迁移或写入口。发布与回填见[v0.37.0 发布验证记录](evidence/v0.37.0-release-verification.md)。
**`v0.38.0` 文档修订有界行定位（2026-12-20，记录整篇读取摩擦）：** 需要确认术语出现在哪一行时，完整 `doc_get` 会取回整篇。新增 `doc_find`/CLI `find`，在单个修订的逻辑行中不区分大小写定位，只返回行号、有界片段、计数和下一检索起点，不替代相邻正文或精确原文。领域、CLI 与技能文档契约先红后绿，MCP 在实现后补齐；仍 schema v3、28 个工具、无新表、迁移或写入口。发布与回填见[v0.38.0 发布验证记录](evidence/v0.38.0-release-verification.md)。

**`v0.39.0` 文档定位邻接上下文预览（2026-12-20，记录命中后仍需猜测正文窗口的摩擦）：** 为大文档按词句定位后，可选的 `context_lines`（0–5，默认 0）让 `doc_find`/CLI `find --context` 直接返回每个当页命中的独立有界前后片段，不增加匹配、不改变计数与续页起点，不替代精确相邻行或全文。仍 schema v3、28 个工具、无新表/迁移/写入口。领域、CLI 与技能文档契约先红后绿，MCP 正例回归在实现后补齐；发布、安装、宿主与真实树回填见[v0.39.0 发布验证记录](evidence/v0.39.0-release-verification.md)。

**`v0.40.0` 有界只读 Markdown 文档大纲（2026-12-20，记录长文档定位后仍需读正文找结构的摩擦）：** 新增 `TaskTree.doc_outline`、MCP 第 29 个只读工具 `doc_outline` 与 CLI `task-tree outline`，从指定逻辑行返回给定修订的有界 ATX 标题列表（一基行号/1–6 级/规范化至多 200 字符单行标题，默认 20、1–100、可固定历史修订或显式包括归档）。跳过缩进/围栏代码、引用、HTML 和 Setext，不返回正文；`next_start_line` 只是下一检索起点，续读保留修订号，不宣称完整 Markdown 解析或签名快照。领域、CLI 与技能契约先红后绿，MCP 接入后补协议正例；布尔校验误判只修测试，不放宽接口。仍 schema v3、29 工具、无写入。发布与回填见[v0.40.0 发布验证记录](evidence/v0.40.0-release-verification.md)。

**`v0.41.0` 文档大纲补齐单行 Setext（2026-12-20，记录真实 Markdown 结构预览漏标题的摩擦）：** 在既有 `doc_outline`/CLI `outline` 的轻量识别中加入紧跟普通文本行的单行 `===`/`---` 下划线，分别返回 1/2 级，文本行号作为 `line_no`；ATX 优先，段落后合法下划线不按分隔线处理。保留 ATX 优先、分页和只读契约，明确多行 Setext、列表/引用、HTML 不专门解析，仍 29 工具、schema v3。实现与发布边界见[v0.41.0 发布验证记录](evidence/v0.41.0-release-verification.md)。

**`v0.42.0` 大纲返回章节闭区间末行（2026-12-20，记录知道标题起点却仍要猜章节终点的摩擦）：** 在既有 `doc_outline`/CLI `outline` 每项增加 `section_end_line`，为后续第一个同级或更高级标题的前一行，无则最后逻辑行；父节包含更深子节，范围由整篇已识别标题决定、分页不截断，CLI 人读也展示闭区间。不增加字段参数、工具、表或写入路径，保留 ATX/单行 Setext 的保守识别边界，仍 29 工具、schema v3。实现与发布边界见[v0.42.0 发布验证记录](evidence/v0.42.0-release-verification.md)。

**`v0.43.0` 大纲按标题级别范围筛选（2026-12-20，记录只要总览或某一层结构时仍需全取后自行过滤的摩擦）：** 在既有 `doc_outline`/CLI `outline` 增加可选 `min_level`/`max_level`（1–6 严格整数，默认 1/6，min 不大于 max）。筛选先于计数与分页并回显边界，`section_end_line` 仍按完整未筛选标题结构计算，因此过滤不截断父章节；CLI 非默认范围显示级别并在续读提示保留两个边界。不增入口、工具、表或写入路径，仍 29 工具、schema v3，保留 ATX/单行 Setext 的保守边界。实现与发布边界见[v0.43.0 发布验证记录](evidence/v0.43.0-release-verification.md)。


**`v0.44.0` 终态叶子完成时间读模型（2026-12-20，记录队列能看状态却要另查事件或误用更新时间的摩擦）：** 在既有 `leaf_list` 每项和 `node_get` 顶层增加可空 `closed_at`，并同步 MCP 与 CLI `leaves`/`show`。它只在当前 `done`/`dropped` 时投影该叶最新 `leaf.finished` 事件按最大追加序号的 `created_at`（UTC）；不解析载荷、不暴露凭据或关闭备注；重开/升格、非终态及无事件历史为 `null`，再次完成取新值。它是可隐藏后重现的派生读模型，不改 `updated_at` 或旧库，不新增表、迁移、事件、写入口、工具或参数；仍 29 工具、schema v3，筛选、计数、分页与归档不变。实现与发布边界见[v0.44.0 发布验证记录](evidence/v0.44.0-release-verification.md)。

**`v0.45.0` 文档大纲父标题导航（2026-12-20，查看章节层次时要靠缩进猜父级、隐藏父项后关系丢失的摩擦）：** 在既有 `doc_outline` 每项补上可空 `parent_line_no`，即全篇结构上最近的先前更低级标题源行号（无更低级祖先为 `null`）；完整标题栈先计算父指针和 `section_end_line`，再按起点、标题级别与预算过滤分页，故父项未返回时子项仍指向真实源行，同级/更高级关闭旧分支，跳级挂到最近仍更低的祖先。CLI 人读显示 `(parent none; lines a-b)` 或 `(parent N; lines a-b)`，JSON/MCP 透传字段；复用保守 ATX/单行 Setext 识别，仍只读、29 工具、schema v3，无新参数、表、迁移、事件或写入。实现与发布边界见[v0.45.0 发布验证记录](evidence/v0.45.0-release-verification.md)。

**`v0.46.0` 树总览近期活动排序（2026-12-20，分支多时固定创建顺序不突出最近推进工作的摩擦）：** 为既有只读 `tree_overview` 增加可选 `sort`（CLI `overview --sort`、MCP `tree_overview.sort`）：默认 `created` 保持稳定创建顺序，`recent` 让同级兄弟按整棵子树最新活动降序，时间相同保留原创建顺序。只改变各层兄弟入队次序，仍父先于子 BFS，深度、计数、分页、休眠/归档派生不变；项目总览与分支焦点均支持。响应回显 `sort` 并绑定续读游标，换模式或旧游标被拒。仍只读、29 工具、schema v3，无新表、迁移、事件或写入；发布事实见[v0.46.0 发布验证记录](evidence/v0.46.0-release-verification.md)。

**`v0.47.0` 叶子工作队列最近更新排序（2026-12-20，固定创建顺序难以先看刚更新的叶子）：** 为既有只读 `leaf_list` 增加可选 `sort`（CLI `leaves --sort`、MCP `leaf_list.sort`）：默认 `created` 保持稳定创建顺序，`updated` 在全部 AND 过滤后、分页前按每个叶自身 `updated_at` 降序，时间相同保留创建顺序。它不使用总览的整棵子树活动，不重算或写回时间，筛选集合、总数、分页预算、状态/认领/归档语义与既有字段不变。响应回显 `sort`，仅非默认时人读显示 `Filters: sort=updated`；续页游标绑定排序，换模式或旧游标被拒。仍只读、29 工具、schema v3，无新表、迁移、事件或写入；发布事实见[v0.47.0 发布验证记录](evidence/v0.47.0-release-verification.md)。

**`v0.48.0` 叶子工作队列最近完成排序（2026-12-20，回顾近期交付或只筛终态时只能看更新时间，无法先看实际完成先后）：** 为既有只读 `leaf_list` 的 `sort`（CLI `leaves --sort`、MCP `leaf_list.sort`）新增 `closed`：在全部 AND 过滤后、分页前，把当前 `done`/`dropped` 且派生 `closed_at` 非空的叶按完成时间降序置前，再把没有 `closed_at` 的项按原创建顺序列后；并列项与后一组保留创建顺序。它不拿 `updated_at` 推断完成、不使用已重开或升格的历史完成、不汇总子树、不写回时间；默认 `created`、`updated` 与筛选/计数/分页/旧字段不变。响应回显 `sort`，仅非默认时人读显示 `Filters: sort=closed`；续页游标绑定排序，换模式或旧游标被拒。仍只读、29 工具、schema v3，无新表、迁移、事件或写入；发布事实见[v0.48.0 发布验证记录](evidence/v0.48.0-release-verification.md)。

**`v0.49.0` 树总览节点级子树进度（2026-12-20，记录需要逐分支查询才能知道各子树还有多少待办/完成工作的摩擦）：** 为既有只读 `tree_overview` 的每个返回节点（含叶）增加五键 `subtree_leaf_status_counts`，按当前有效状态汇总整棵当前可见子树的叶。独立于 `max_depth`、分页、排序与截断；默认排除归档整棵，`include_archived=true` 时纳入，叶自身计一。顶层既有 `leaf_status_counts` 只描述本次可见节点，保持原义；无新请求参数、工具、表、迁移、事件或写入路径，仍只读、29 工具、schema v3。发布事实见[v0.49.0 发布验证记录](evidence/v0.49.0-release-verification.md)。


**`v0.50.0` 树总览按整棵可见子树叶状态筛选（2026-12-21，真实树进度汇总已就绪但浅层总览仍只能逐分支查询待办/阻塞/完成）：** 为只读 `tree_overview` 增加可选 `leaf_statuses`（CLI 重复 `--leaf-status`）：保留整棵当前可见子树含所选有效叶状态的节点，候选项在深度/分页前判定，未匹配分支与后代不返回；规范化去重并按固定五态顺序回显，空/未知/大小写/非字符串被拒，游标绑定筛选并保留等价重复与 `limit` 调整。顶层旧计数和截断描述筛选后视图，节点 `subtree_leaf_status_counts` 仍是完整可见子树；`child_count` 等元数据不被筛选改变。只读、29 工具、schema v3，无新表/迁移/写入。

**`v0.75.0`（叶子队列最新创建优先排序，2027-01-02）**：只读 `TaskTree.leaf_list`、CLI `leaves --sort` 与 MCP `leaf_list` 的 `sort` 新增 `created_desc`：先按既有条件 AND 筛选，再把匹配叶按其自身存储的 `created_at` 降序排列，最新创建的叶先；相等创建时间保持稳定创建正序而非反转并列，不按 `updated_at`、完成时间或子树活动代替。默认 `created` 仍按创建顺序从旧到新，其他排序、筛选、字段、匹配集计数、分页与投影不变。排序值绑定续页游标；它不改写任何时间、认领租约或写路径，仍只读、**29 个 MCP 工具**、schema v3，无新表、迁移、事件或写入。

**`v0.74.0`（叶子队列创建时间半开窗筛选，2027-01-02）**：只读 `TaskTree.leaf_list`、CLI `leaves` 与 MCP `leaf_list` 新增可选 `created_since` / `created_before`（CLI `--created-since` / `--created-before`），按叶节点存储的 `created_at` 以半开窗 `created_since <= created_at < created_before` 筛选；任一侧可省略，相等为空，下界晚于上界拒绝。边界须为带显式 UTC 偏移或 `Z` 的 ISO 8601 并截断至毫秒、规范化为 UTC，`filters` 回显 UTC 或 `null`，规范化边界绑定游标；与其他筛选为 AND，先筛选后计数分页，可与既有排序、投影组合。它不改写创建、更新或完成时间，不汇总父分支活动，也不读取或改变认领租约。仍只读、**29 个 MCP 工具**、schema v3，无新表、迁移、事件或写入。

**`v0.73.1`（终端帮助与祖先路径格式一致，2027-01-01）**：只同步 CLI `leaves --include-ancestor-path` 帮助，明确启用投影时人读 `path:` 行为根到直接父分支当前标题的 UTF-8 JSON 字符串数组，并提醒需要结构化数据时使用 `--json`；新增真实 `--help` 回归。输出本身、领域、JSON、MCP、参数、筛选、排序、计数、分页、游标及写入不变，仍只读、29 工具、schema v3。

**`v0.73.0`（终端祖先路径人读可无歧义解析，2026-12-31）**：CLI `leaves --include-ancestor-path` 的人读 `path:` 行改以 UTF-8 JSON 字符串数组展示祖先分支当前标题，如 `path: ["根项目", "Top / 顶层"]`；编码保留原文，转义引号、反斜杠与控制字符，不转义非 ASCII。标题自身含斜杠或引号不再改变可解析的标题段数。该改动只影响启用投影时的人读文本行，不改变领域 `leaf_list` 的 `ancestor_path`、JSON 输出、MCP、参数、筛选、排序、计数、分页、游标、只读性或任何写路径；依赖旧 ` / ` 人读拼接的脚本应改用 `--json` 或解码 `path:` 后的 JSON 数组。仍只读、29 个 MCP 工具、schema v3，无新表、迁移、事件或写入。验收扩展现有 CLI 祖先路径用例，设置含 ` / `、双引号与反斜杠的标题，按 `path: ` 后 JSON 解码核对有序全文，同时保留默认关闭、JSON、分页切换、详情组合与只读断言；领域/MCP 未改，由既有全量回归保持。

**`v0.72.0`（叶子工作队列当前页投影祖先分支路径，2026-12-31）**：只读 `TaskTree.leaf_list`、CLI `leaves --include-ancestor-path` 与 MCP `leaf_list` 新增可选布尔值 `include_ancestor_path`，默认 `false`。为 `true` 时仅为当前页每项增加 `ancestor_path`：同一只读快照中从根主干到直接父分支的 `{"id", "title"}` 有序数组，按分支当前标题由根向叶排列，不含叶自身，不内联 `brief`、完成标准或文档。它是筛选、排序、计数与分页之后的返回投影，不是筛选或游标选项；不改变匹配、顺序、状态计数、预算、归档可见性或其他字段，同一续读切换该开关仍使用原游标。领域严格校验布尔值，CLI 人读仅在启用时于 `branch:` 后显示 `path:`，JSON 与 MCP 原样透传。仍只读、29 个 MCP 工具、schema v3，无新表、迁移、事件或写入。验收为领域、CLI、MCP 服务调用层回归；领域验证嵌套与 Unicode 标题、归档祖先、仅当前页、投影切换续页、与存储详情组合、非法值与逐表只读；CLI 验证默认/投影 JSON 与人读、分页切换、归档与只读性；MCP 验证 schema、默认/显式关闭、投影路径、详情组合、续页、归档与凭据不泄露。未穷举所有字段、改名或错误类型；由实现边界与既有回归保持。

**`v0.71.0`（叶子工作队列返回存储创建时间，2026-12-30）**：只读 `TaskTree.leaf_list`、CLI `leaves` 与 MCP `leaf_list` 的每个叶条目新增 `created_at`，返回该叶节点存储的创建时间（UTC 毫秒 `Z` 文本），默认及 `include_details` 均返回；编辑、认领、续租、完成、阻塞和重开不改写它，它与可变的 `updated_at`、终态派生的 `closed_at` 独立。不新增筛选或排序，不改其他字段、状态计数、分页预算或写入；CLI 人读在 `branch:` 后显示 `created:`，JSON/MCP 原样透传。仍只读、29 个 MCP 工具、schema v3，无新表、迁移、事件或写入。验收为领域、CLI、MCP 服务调用层回归，真实时钟与冻结时钟契约、公开生命周期、默认/详情投影、只读性与既有全量回归，文档与真实宿主同步。

**`v0.70.0`（按直接父分支当前标题连续片段筛选叶子，2026-12-29）**：为只读 `leaf_list`、CLI `leaves --parent-title-contains TEXT` 与 MCP `leaf_list` 增加可选 `parent_title_contains`。它在全部既有 AND 条件之后，仅保留直接父分支当前标题经 NFKC→casefold→NFKC 折叠后连续包含给定折叠片段的叶；不匹配叶标题、祖父或更高祖先、`brief` 或子树活动，不裁剪或改写标题。去首尾空白后的可打印单行非空原输入至多 500 字符，回显于 `filters.parent_title_contains`，规范化值绑定游标。先筛选再排序、计数、分页，已有 `branch_id` 子树范围与其他排序、字段、状态计数、预算、当前页详情投影及写入不变；仍只读、29 工具、schema v3。验收为领域/CLI/MCP 新回归、严格输入与规范化/原值边界、AND 筛选/排序/计数/分页/游标、文档与真实宿主文件同步、独立只读复核、隔离标签构建安装、真实树回填与主干保鲜。

**`v0.69.0`（按直接父分支当前标题分组稳定排序叶子）**：为只读 `leaf_list`、CLI `leaves --sort parent_title` 与 MCP `leaf_list` 的 `sort` 增加 `parent_title`。先应用全部既有 AND 筛选，再按每个匹配叶的直接父分支当前标题经 NFKC→casefold→NFKC 折叠后的 Unicode 码点升序稳定分组；不按叶标题排序，不用祖父或更高祖先、`brief` 或子树活动，不裁剪标题，不使用 locale、拼音或数字自然排序。同一父分支折叠值的叶同组保留创建顺序，不同直接父分支的折叠值并列也稳定保序；无单独尾组、不反转。`parent_title` 仍返回原文，不写回父分支；其他排序、筛选、字段、状态计数、分页、投影和写入不变，排序绑定游标，仍 29 个 MCP 工具、schema v3。验收为领域/CLI/MCP 回归、嵌套父分支与折叠并列、筛选/计数/分页/游标绑定、文档/技能同步、独立只读复核、隔离构建安装、宿主同步、真实树回填与主干保鲜。

**`v0.68.0`（筛选当前有有效认领的叶子）**：在既有只读 `leaf_list`、CLI `leaves --claimed` 与 MCP `leaf_list` 增加可选布尔值 `claimed`，默认 `false`。`true` 只保留本次快照中认领未释放且 `expires_at` 晚于快照当前时刻的叶；已释放、已到期、从未认领及终态释放认领的叶不命中。`false` 只关闭筛选，不表示无有效认领；与 `unclaimed=true` 互斥并返回 `INVALID_ARGUMENT`、`details.field=claimed`。与其他筛选按 AND 组合，在排序、计数和分页前生效，布尔值绑定游标，只读不改租约或时钟。验收为领域/CLI/MCP 回归、互斥与领域层严格布尔校验、当前有效租约边界与真实终态释放、筛选/排序/计数/分页/游标绑定、文档/技能同步、独立只读复核、隔离构建安装、宿主同步、真实树回填与主干保鲜。

**`v0.67.0`（按当前有效认领最早到期优先排序叶子）**：在既有只读 `leaf_list`、CLI `leaves --sort` 与 MCP `leaf_list` 的 `sort` 增加 `lease_expires_asc`。先应用全部既有筛选，再把当前有有效认领的叶按该认领的 `expires_at` 升序置前，最早到期先；从未认领、已释放或已到期的叶没有当前有效认领，统一以创建顺序列后；到期并列和尾组都保留创建顺序，尾组不反转。只读已有租约，不认领、不续租、不释放或延长租约、不调时或写回时钟，也不保证对端会在到期前完成。验收为领域/CLI/MCP 回归、当前有效认领优先与尾组稳定、筛选/计数/分页/游标绑定、文档/技能同步、独立只读复核、隔离构建安装、宿主同步、真实树回填与主干保鲜。

**`v0.66.0`（按当前有效认领租约到期上界筛选叶子）**：在既有只读 `leaf_list`、CLI `leaves` 与 MCP `leaf_list` 增加可选 `lease_expires_before`。值为带显式 UTC 偏移或 `Z` 的 ISO 8601 时间，先截断到毫秒再规范化为 UTC；只保留当前有效认领且 `expires_at < boundary` 的叶，等于边界、从未认领、已释放或已到期不命中；省略/`null` 不筛选。验收为领域/CLI/MCP 回归、当前有效租约边界与只读快照、规范化/错误拒绝/回显、筛选/排序/计数/分页与游标绑定、文档/技能同步、独立只读复核、隔离构建安装、宿主同步、真实树回填与主干保鲜。

**`v0.65.0`（叶子工作队列最早完成优先排序）**：在既有只读 `leaf_list`、CLI `leaves` 与 MCP `leaf_list` 的 `sort` 新增 `closed_asc`。全部既有筛选按 AND 应用后，把当前 `done`/`dropped` 且叶自身派生 `closed_at` 非空的叶按完成时间升序置前，其余叶按创建顺序列后；同值与尾组保留稳定创建顺序，是独立排序而非反转 `closed`。验收为领域/CLI/MCP 回归、筛选/计数/分页与游标绑定、无完成时间及非终态边界、只读快照、文档/技能同步、独立只读复核、隔离构建安装、宿主同步、真实树回填与主干保鲜。

**`v0.64.0`（只读叶子工作队列当前终态完成时间窗）**：为 `leaf_list`、CLI `leaves` 与 MCP `leaf_list` 增加可选 `closed_since` / `closed_before`（CLI `--closed-since` / `--closed-before`）。要求以显式 UTC 偏移或 `Z` 的 ISO 8601 严格解析并截断到毫秒、回显规范化 UTC 值；只对当前 `done`/`dropped` 叶的派生 `closed_at` 应用半开窗，`closed_since <= closed_at < closed_before`，任一侧可省略、相等为空、下界晚于上界拒绝；不命中原非终态、重开、升格或仅历史完成的叶，不改写时间或认领，不改变默认行为。验收为领域/CLI/MCP 红转绿与全量回归、筛选排序计数预算和游标绑定、文档/技能同步、独立只读复核、候选制品隔离安装、真实树回填与主干保鲜。

**`v0.63.0` 叶子工作队列匹配集五态状态分面计数（2026-12-25，`total_matches` 只给出筛选总数，浏览待办/进行中/阻塞/终态构成仍需多次状态查询）：** 为只读 `leaf_list`/MCP `leaf_list`/CLI `leaves` 的响应顶层增加始终返回的 `status_counts`。固定 `open`、`in_progress`、`blocked`、`done`、`dropped` 五键和顺序，零值保留；按同一只读快照的有效状态统计全部 AND 过滤后、排序切片前的匹配集，五值之和恒等于 `total_matches`，不受 `limit`、页码、排序或 `include_details` 影响。CLI 默认人读在叶列表前增加固定顺序的 `Matched leaf status:` 行，JSON/MCP 始终透传。不是整树/子树汇总、不是可认领保证；不改变叶项、总数、顺序、预算、游标与写入，仍只读、29 工具、schema v3，无新表、迁移、事件或写入。

**`v0.62.0` 叶子工作队列当前可认领筛选（2026-12-25，共享队列中想只看现在能接手的叶，仍需手写状态组合且无认领筛选可能包含阻塞/终态）：** 为只读 `leaf_list`/MCP `leaf_list`/CLI `leaves` 增加可选 `claimable`/`--claimable`。为 `true` 时只保留未归档且当前有效状态为 `open` 的叶，与 `leaf_claim` 所需状态一致但不认领、不预占、不续租；即使 `include_archived=true` 也不包含归档叶。省略/false 只是不启用，不要求 open，也不等于 `unclaimed`（后者可含 blocked/终态）。`filters.claimable` 始终回显布尔值并绑定游标，与既有条件 AND，先筛选再排序分页；领域严格校验，CLI/MCP 透传。仍只读、29 工具、schema v3，无新表、迁移、事件或写入。
**`v0.61.0` 叶子工作队列按需返回存储详情（2026-12-24，`leaf_list` 默认摘要省略 `brief` 与 `done_criteria`，按需核对须逐叶调用 `node_get`）：** 为只读 `TaskTree.leaf_list`、MCP `leaf_list` 与 CLI `leaves` 增加可选 `include_details`/`--include-details`。默认输出不变；启用后仅当前页返回项各加原样存储的 `brief` 与 `done_criteria`，空 brief 保留空字符串，缺省完成标准为 `null`，不裁剪、折叠或截断，不加载文档、产出或沉淀。先按原规则筛选、排序与分页，再加投影；它不是筛选、搜索、排序、计数或游标选项，切换布尔值不改变匹配、顺序、续读或写入。CLI 人读仅对非空文本缩进展示，JSON/MCP 保留空值与缺省区别；仍只读、29 工具、schema v3，无新表、迁移或事件。

**`v0.60.0` 终端节点上下文可选显示节点自身更新时间（2026-12-24，`node_get` 与 `show --json` 已返回节点自身 `updated_at`，但默认人读不直接显示，核对更新时间仍需切换机器输出）：** 为只读 CLI `show` 增加 opt-in `--show-updated`，启用时对实际返回节点在 `Revision:` 行后追加 `Updated at: <updated_at>`，直接使用同一结果已有的节点自身存储 UTC 时间，不取子树活动、来源更新或派生完成时间，不重新查询、聚合或写回。活动认领、阻塞、终态、普通与显式归档节点均适用；不续租、不检查认领有效性、不筛选或重排、不改变各节分页和游标。默认人读、`--json`、MCP、领域字段、筛选、计数、归档与只读语义均不变；仍只读、29 工具、schema v3，无新表、迁移或事件。

**`v0.59.0` 终端树总览可选显示最近活动时间（2026-12-23，领域与 JSON 已为每个节点提供聚合完整子树（含未显示及已归档后代）的最近活动字段，但人读总览看不到排序与休眠依据）：** 为只读 CLI `overview` 增加 opt-in `--show-activity`，只在人读的每个返回节点标题下追加 `  last activity: <last_activity_at>`（字段值为 `null` 时显示 `none`），直接使用同一结果已有值，不重新查询或计算。明确它是节点所在完整子树（含未显示及已归档后代）的既有活动汇总，不是仅节点自身更新时间，不表示有效认领、可接手性、阻塞、完成或可安全跳过。默认人读、`--json`、MCP、领域字段、筛选、`sort=recent`、分页、游标、计数、归档、认领与写入路径均不变；仍只读、29 工具、schema v3，无新表、迁移或事件。

**`v0.58.0` 终端工作队列人读显示更新时间（2026-12-23，JSON 已返回每叶自身 `updated_at`，但人读视图看不到更新时间筛选和排序的依据）：** 在只读 CLI `task-tree leaves` 每个叶标题的 `branch:` 行后、可空 `closed:` 行前显示 `  updated: <updated_at>`，直接使用同一次领域结果中的叶自身 UTC 时间。活动认领、未认领与终态叶均显示，不重算或改写时间，不把租约到期或父分支活动混入，不推断完成时间。`--json`、MCP、领域字段及筛选、排序、分页、游标、计数、归档、认领和写入路径均不变；仍只读、29 工具、schema v3，无新表、迁移或事件。

**`v0.57.0` 叶子工作队列更新时间窗筛选（2026-12-22，想回看某段更新时间内动过的叶时，单一排序不能在服务端裁出半开时间窗）：** 为只读 `leaf_list`/CLI `leaves`/MCP `leaf_list` 增加可选 `updated_since`（含）与 `updated_before`（不含）。边界须为带显式 UTC 偏移的 ISO 8601 时间，先截断到毫秒再规范化为 UTC；只比较叶自身 `updated_at`，在全部既有 AND 过滤后、排序计数分页前应用 `updated_since <= updated_at < updated_before`。任一边界可省略，相等为空区间，下界晚于上界拒绝；`filters` 恒回显规范化 UTC 边界或 `null`，游标绑定边界，同一时刻不同偏移写法等价。它不检查认领到期、不汇总父分支活动、不改写时间；仍只读、29 工具、schema v3，无新表、迁移、事件或写入。

**`v0.56.0` 叶子工作队列最早更新优先排序（2026-12-21，需要找久未更新叶时只能按最近更新倒序浏览再翻页反转）：** 为只读 `leaf_list`/CLI `leaves`/MCP `leaf_list` 的 `sort`/`--sort` 新增 `updated_asc`：先应用状态、多状态、认领人、无有效认领、分支、标题片段与归档等全部 AND 过滤，再按每个叶自身的 `updated_at` 升序稳定排序，最后计数分页。时间并列项保留创建顺序；它只是久未更新优先的浏览顺序，不筛选状态或有效认领，不判断阻塞或是否可接手，不汇总父分支活动，也不改写时间或返回字段。默认 `created` 与 `updated`、`title`、`closed` 规则不变，响应回显排序名，CLI 仅非默认时显示 `Filters: sort=updated_asc`，游标绑定 `sort`。非法值在领域、MCP schema 和 CLI choices 拒绝；仍只读、29 工具、schema v3，无新表、迁移、事件或写入。

**`v0.55.0` 叶子工作队列规范化标题排序（2026-12-21，跨分支队列按创建、更新或完成时间浏览，记得任务名时仍难有稳定可预期的位置）：** 为只读 `leaf_list`/CLI `leaves`/MCP `leaf_list` 的 `sort`/`--sort` 新增 `title`：先应用状态、多状态、认领人、无有效认领、分支、标题片段与归档等全部 AND 过滤，再按叶自身标题经 NFKC→casefold→NFKC 折叠后的码点升序稳定排序，最后计数分页。折叠等价的并列项保留创建顺序；不使用 locale、拼音或数字自然排序，不按分支分组，不将父分支标题或 `brief` 混入排序，返回原文。默认 `created` 与 `updated`、`closed` 规则不变，响应回显排序名，CLI 仅非默认时显示 `Filters: sort=title`，游标绑定 `sort`。非法值在领域、MCP schema 和 CLI choices 拒绝；仍只读、29 工具、schema v3，无新表、迁移、事件或写入。

**`v0.54.0` 叶子工作队列无有效认领筛选（2026-12-21，共享队列里知道谁在做，却要逐项看 `active_claim` 才能找出可以接手的叶）：** 只读 `leaf_list`/CLI `leaves` 增加可选 `unclaimed`/`--unclaimed`，`true` 只保留未认领、租约过期或活动凭证已释放的叶，仍被有效租约占用的叶不出现；它筛当前有效租约而非历史，省略或 `false` 不要求有认领。与状态、多状态、认领人、分支、标题、归档及排序 AND，先过滤再排序分页；`filters.unclaimed` 始终为布尔值，游标绑定它。仍只读、29 工具、schema v3，无新表、迁移、事件或写入。

**`v0.53.0` 叶子工作队列标题片段筛选（2026-12-21，长队列里记得标题的一个词，却要忍受大小写/兼容字符差异并拉回全部摘要再人工筛）：** 只读 `leaf_list`/CLI `leaves` 增加可选 `title_contains`/`--title-contains`，去首尾空白后须为 1–500 字符的单个非空行且不含控制或行/段分隔字符；查询与叶自身标题分别做 NFKC→casefold→NFKC 折叠后再判一个连续子串，只匹配折叠结果中包含该片段的标题，不拆词、不折叠内部空白、不支持正则，不搜父分支标题、`brief` 或其他字段。与状态、认领人、分支范围、归档门禁与排序 AND，先过滤再排序分页；回显去除首尾空白后的原查询写法，游标绑定最终折叠字符串并保留折叠结果相同的写法续页。仍只读、29 工具、schema v3，无新表、迁移、事件或写入。

**`v0.52.0` 树总览顶层整棵范围叶状态汇总（2026-12-21，旧顶层计数只覆盖本次浅层视图，多分支项目总览顶部看不到全范围进度）：** `tree_overview` 顶层新增 `scope_leaf_status_counts`，固定五键汇总所选范围整棵当前可见子树叶，独立于深度、分页、排序与 `leaf_statuses`，归档口径沿用 `include_archived`。旧顶层计数、节点汇总、CLI 分支 `leaves:`、请求参数与游标不变；CLI 人读区分 `Visible leaf status:` 与 `Scope leaf status:`。仍只读、29 工具、schema v3，无新表、迁移、事件或写入。

**`v0.51.0` 工作队列直接父分支标题（2026-12-21，跨分支队列只显示不透明 `parent_id`，选择任务前要逐项查分支的摩擦）：** `leaf_list` 每项新增同一读取快照中直接父分支的当前标题 `parent_title`，与 `parent_id` 并存；CLI `leaves` 在叶标题下一行显示 `branch: <title>`，JSON/MCP 透传。它不改变任何筛选、`sort=created|updated|closed`、分页、归档/认领、`closed_at` 或游标，不内联整条祖先路径；仍只读、29 工具、schema v3，无新参数、表、迁移、事件或写入。

计划原则：

- **先打通可靠内核，再接宿主。** 并发与持久化语义不放进 MCP handler 或提示词里碰运气。
- **垂直切片、尽早自用。** M2 后即用 task-tree 管理自己的下一阶段工作，用真实使用决定 P1/P2 优先级。
- **少即是多。** P0 工具面保持精简；新能力必须对应明确场景，不主动扩张成项目管理或工作流平台。
- **文档与代码同步。** 行为、错误码、工具 schema 变更必须在同一次变更中更新文档与测试。
- **证据优先。** 跨宿主“支持”、并发安全、分发可用，都以可复现命令、测试结果或实测记录为准。

## 2. 里程碑总览

| 里程碑 | 目标版本 | 主题 | 核心结果 | 状态 |
| --- | --- | --- | --- | --- |
| M0 | — | 初始化与文档基线 | 需求、架构、计划、仓库治理文件；暂定决策 | 基线已提交，暂定决议按授权实施 |
| M1 | 内部基线 | 领域内核与持久化闭环 | 无 MCP 情况下，核心 P0 语义与并发保证通过测试 | 已交付验证（CI 成功） |
| M2 | v0.1.0 | MCP Server、SKILL 与多宿主接入 | Agent 可经 MCP + SKILL 完成真实双会话协作闭环 | 已交付并发布；Cursor 与 Codex 实测，覆盖边界见兼容性记录 |
| M3 | v0.2.0 | 长期使用与知识沉淀增强 | 搜索/归档/休眠/幂等与导出等 P1 能力就绪；task-tree 自举验证 | 已交付并发布：20 工具、schema v3、快照导出/导入、128 项本地自动化、四组 CI、Codex 双会话自举复测；Cursor M3 复测受配额阻断未验证；`v0.3.0` 发布后 Claude Code 与 DSH 各完成一次 M3 单会话补测 |
| M4 | v0.3.0+ | 分发、生态与按需增强 | 便捷安装分发；远程/依赖/写范围等由反馈决定 | 第一切片（可信分发与安装验证）已作为 `v0.3.0` 交付；`v0.4.x` 至 `v0.16.2` 交付只读视图、工作队列、审计筛选与许可证元数据；`v0.18.0` 增加搜索分支范围；`v0.19.0` 增加审计实体过滤；`v0.19.1` 技能按需加载；`v0.20.0` 增加只读审计时间窗；`v0.21.0` 增加增量审计续读下界。历史版本的远端 CI、标签发布与维护者本机全局只读验证见本页 §1；PyPI 实际上传、叶子依赖、写范围、宿主插件/注册表等其余候选未开始，待反馈逐项评审 |

## 3. 里程碑详情

### M0 初始化与文档基线（基线已提交）

**交付物**

- 仓库治理：README、LICENSE（暂定 Apache-2.0）、CONTRIBUTING、AGENTS.md、`.gitignore`、文档索引。
- 产品文档：需求文档、架构设计草案、本开发计划。
- 暂定决议清单（OD-01…OD-07）与待确认问题。

**退出标准**

- 三份核心文档对定位、概念、不变量、范围与里程碑的表述一致，无失效链接或把规划写成现状的表述。
- 维护者评审并确认（或修改）M1 前必须确定的暂定项：许可证/版权声明、实现语言与分发基线。
- 将方案提交到远端，由维护者按仓库流程合入（Agent 不擅自 push 到受保护分支）。

### M1 领域内核与持久化闭环（内部基线，已交付验证）

**目标：** 在没有 MCP、没有宿主的情况下，用一个可测试的 Python 包实现全部领域 P0 语义；证明并发认领、租约、fencing、修订 CAS 与不可变历史可靠。

**范围**

1. **工程骨架**：`pyproject.toml`、`src/task_tree/`、`tests/`、开发/测试说明；Python ≥ 3.10；核心仅标准库 + `sqlite3`；开发依赖 `pytest` 与 `ruff`；建立 Windows + Linux CI。
2. **存储与迁移**：
   - 实现 `projects/nodes/claims/documents/document_revisions/outputs/sediments/events/schema_migrations` 表、唯一约束与外键。
   - 不可变表（修订、产出、沉淀、事件）不给更新/删除路径，并用触发器兜底；实现迁移执行器、schema 版本过高时拒绝打开、数据库锁等待与 `STORE_BUSY` 映射。
   - 打开数据库时配置 WAL、foreign keys、busy_timeout、synchronous；验证崩溃/重启后的可打开性与已提交数据。
3. **领域核心（P0）**：
   - 项目初始化与主干、`tree_overview` 对应的有界读取、`node_get` 对应读取、文档创建/修订/读取与 CAS、分支与叶子创建/编辑、叶子阻塞/解除/重新打开/完成/放弃。
   - 认领、续租、释放、完成、fencing、过期接手；仅交付性写入校验凭证；状态由 claim 派生。
   - 产出追加、沉淀追加（产出或文档修订来源）、升格叶子为分支；全部写操作记录事件与 actor。
   - 稳定领域错误码与提示；可注入 `Clock` 供测试控制租约边界。
4. **最小 CLI**：`task-tree init` 与版本信息，用于创建/初始化工作区数据库；其余调试入口保持最少，不提前做导出/服务。
5. **测试与文档**：见第 4 节；在 README/开发说明中写入真实可运行的开发、测试、初始化命令；更新架构文档中的最终表结构、错误码与工具 schema 依据。

**退出标准**

- 第 6 节追踪表中 M1 负责的 P0 功能需求全部实现并有对应自动化测试；INV-1…INV-10（除仅涉及 M2/M3 的部分如归档外）均有测试覆盖。
- 至少 8 个独立进程（以 16 个为目标）同时认领同一叶子，多轮重复，每轮恰好一个成功、其余均收到 `CLAIM_HELD`；并发认领不同叶子全部成功。
- 假时钟推进使租约过期后，新认领获得更大 fence；旧凭证对续租、释放、写产出、完成叶子的所有尝试均被拒绝，数据与状态不变（过期矩阵测试 100% 通过）。
- 真实子进程在持锁期间被终止后，等待租约到期可由新进程接手；无需原进程配合；重启后已提交数据与历史完整。
- 文档修订并发冲突测试：两个相同基准的修订恰好一个成功，另一个得到 `REVISION_CONFLICT`，旧修订内容不变且不可改删。
- 升格保持 ID、文档、产出、沉淀来源与事件历史；升格后不能按叶子认领；带有效认领时升格被拒。
- Linux 与 Windows CI 全绿；从空库和已有旧迁移版本升级均有测试。
- 暂定决议 OD-01/OD-02/OD-03 中影响实现的部分已由维护者确认，或明确接受按暂定值实施。

### M2 MCP Server、SKILL 与多宿主接入（v0.1.0）

**目标：** 把内核包装成 Agent 可用的 MCP stdio 服务，提供独立 SKILL，并在真实宿主、真实双会话场景中完成“读树 → 认领 → 执行记录 → 沉淀 → 完成”。

**完成情况（`v0.1.0`）：** 范围 1–3 已落地：`task-tree mcp`、17 个 P0 工具、结构化成功/错误信封、actor/workspace 服务端解析、`skills/task-tree/` 三份文件；自动化覆盖 17 工具 schema、真实 stdio 子进程握手/调用、错误与凭证保护、跨工具闭环、SKILL 链接与覆盖，发布前 WSL 完整套件 87 个用例通过，候选提交 `40cc74a` 的四组 Linux/Windows CI 已通过。范围 4–5 的结果：真实宿主使用 **Cursor CLI 与 Codex CLI** 在 Windows 宿主 + WSL2 MCP Server 路径上完成验收；精确版本、已实测配置、叶子/认领/产出/沉淀 ID 与边界见[兼容性记录](compat.md)和[验收证据](evidence/v0.1.0-host-acceptance.md)。范围 6 已完成：README、已知限制、变更记录与 `v0.1.0` 标签。

**交付偏差与边界：** 原范围 4 列出 Claude Code、Codex、DSH；本轮实测的两家是 Cursor 与 Codex，Claude Code/DSH 保持“未验证”，仅有通用接入指引，没有虚构配置实测结果。M2 以“至少两家真实宿主完成多会话验收”为依据交付；Cursor 的原会话恢复尝试受周配额限制，未把该子场景算作 Cursor 已验证，它的旧凭证拒绝由新开的 Codex 会话补证，真正的原会话恢复拒绝写入在 Codex 上完成。该边界不阻断已实测范围，但继续作为后续宿主核查项保留。

**范围**

1. **MCP 适配层**：官方 Python MCP SDK、stdio；`task-tree mcp` 启动；`--workspace`/`TASK_TREE_WORKSPACE` 与 `--actor`/`TASK_TREE_ACTOR`；工具 schema、结构化结果、截断/分页、错误码映射、actor 注入、协议/schema 版本信息。
2. **P0 工具面**：实现架构文档第 7 节列出的 17 个 P0 工具（读取 3、结构 4、状态 2、文档 2、认领 4、知识 2）；工具名称或输出字段若调整，同步修订架构、需求追踪与 SKILL 参考文档。
3. **SKILL 包**：`skills/task-tree/SKILL.md` + 必要参考文档。覆盖触发条件、读树顺序、创建/认领/续租/记录/沉淀/完成、冲突与凭证失效处理、非目标提示；SKILL 保持薄，不复制内核规则作为唯一保障。可用 `skill-creator`/`create-skill` 等技能编写规范做校验（不改变本仓库产品需求）。
4. **接入文档与示例**：Claude Code、Codex、DSH 的 MCP 配置与 SKILL 安装说明；给出双会话示例；说明配置细节须按宿主版本实测。
5. **验证**：MCP 协议自动化测试 + 真实宿主端到端验收；至少两家不同宿主完成双会话协作，所有宣称已验证的宿主都有版本与调用证据；第三家尽可能实测，未测则明确标注。是否同步发布到 PyPI 由维护者决定；若发布，必须在干净环境验证 `uvx --from task-tree task-tree mcp`。
6. **发布 v0.1.0**：整理 README 快速开始、已知限制（本地单机、协作信任模型、未实装 P1 项）、变更记录；打 tag/发布按维护者流程执行。

**退出标准**

- 需求文档第 9 节 MVP 验收 1–9 条全部满足并有测试/实测记录支撑。
- 通过标准 MCP 客户端完成所有 P0 工具调用；错误映射为稳定错误码，不靠解析文本；大结果被截断时明确标记。
- 两个独立 Agent 会话在真实宿主中：分别认领不同叶子并记录产出；并发抢同一叶子时恰好一个成功；租约到期由另一方接手，旧会话恢复后无法再用旧凭证写入。**实测记录：Cursor 与 Codex 覆盖独立交付与跨宿主争抢；租约接手与旧凭证拒绝由 Cursor 短租约会话 + Codex 接手覆盖；原会话恢复后的拒绝写入在 Codex 上完成，Cursor 的恢复尝试因配额受阻而保留为未验证。**
- SKILL 在脱离任务作者的会话中能让 Agent 正确完成闭环，并在 `CLAIM_EXPIRED`/`FENCE_STALE` 后停止盲写、重新读树；SKILL 不依赖宿主私有工具名。
- 至少两家不同宿主完成双会话验收；按实测情况准确标注支持状态。**结果：Cursor + Codex 两家已完成；Claude Code 与 DSH 未验证，仅保留通用说明，未声称已支持。**
- 新用户按 README 可以从零初始化工作区并接入宿主；文档中不出现尚未实装却被写成可用的命令。
- 所有 P0 工具说明与实际 schema 一致；测试覆盖跨 Windows/Linux 的核心与协议层。

### M3 长期使用与知识沉淀增强（v0.2.0，已交付）

**目标：** 让树在“持续生长”下仍可检索、可归档、可携带；开始用 task-tree 管理 task-tree 自身的下一阶段工作，用真实使用校正 P1/P2 优先级。

**第一切片（已交付）：** 搜索、分支归档/恢复、休眠与最近活动派生、来源更新提示、`output_add`/`sediment_add` 可选幂等键均已在主分支实装并有内核、MCP 协议层与迁移测试（提交 `a3c39f7` 的四组远端 CI 通过，当时本地 WSL 完整套件 115 个用例）；SKILL/参考文档、需求/架构/计划与 CHANGELOG 已同步。新增 3 个工具后共 20 个 MCP 工具，schema v3 支持 v2 数据库向前迁移。真实宿主的 M3 新能力复测见下方验收记录。

**第二切片（已交付）：** `task-tree export` 可在单个读事务导出 JSON 快照 v1（完整表与历史、SHA-256 摘要）或只读 Markdown 审阅稿；`task-tree import` 校验后恢复全部记录，只接受全新工作区，先在临时数据库构建再原子发布，失败不留下半成品。能力仅 CLI / Python，不扩充 MCP 工具面（仍 20 个）。新增 `src/task_tree/snapshot.py`、`tests/test_snapshot.py`，SKILL 加入“导出、审阅与恢复（仅按明确请求）”行为规范；提交 `26b3635` 本地 WSL 完整套件 128 个用例、Windows 非 MCP 119 个用例与四组远端 CI 通过。导出/导入不提供覆盖、合并、远端同步或实时热备份。

**范围（P1 主批）**

- 搜索节点、文档、产出与沉淀摘要（中文可用、有界片段、定位到节点）。
- 分支归档/恢复、有效认领约束、休眠显示（派生状态）、来源文档更新提示。
- 导出 Markdown/JSON 快照与受控导入/恢复；明确其与实时备份的差异。
- 可选幂等键（`FR-CLAIM-07`），用于产出/沉淀重试防护；接口细节此时定稿。
- **自举试运行**：维护者在本地工作区用 task-tree 建立自己的任务树（`.task-tree/` 仍不纳入 Git），以其管理 v0.2 的真实拆分与执行；至少由两个独立会话分别认领不同叶子、完成并沉淀，记录问题与改进项。是否提交导出的只读快照作为示例由维护者决定。
- 发布 v0.2.0 与更新后的限制/迁移说明。

**退出标准**

- 搜索、归档/恢复、休眠提示、来源提示、导出/导入、幂等键按需求与设计完成并测试通过；归档不隐藏活动认领、恢复保持状态。
- 导出后可在新环境恢复并保持结构、当前文档修订、叶子状态与历史引用；导入不静默覆盖已有项目。
- 完成至少一个真实自举迭代：有任务树内的分支/叶子记录、两个独立会话的执行与沉淀证据；复盘产出问题清单及处置结论。
- 关于是否保留/提交树快照、是否增加依赖与写范围能力的决定有记录（对应 OD-03/OD-04/OD-05）。
- 文档同步更新；升级路径与迁移测试通过。

**交付验收与复盘（2026-12-17）：**

- **已验证：** 搜索、归档/恢复、休眠/来源提示、幂等键、JSON/Markdown 导出与全新目录导入均由自动化覆盖；两个独立 Codex CLI 会话从 SKILL 出发在源码工作区自举，实际调用新增工具（A）或 CLI 快照操作（B），各自认领不同叶子、记录产出、完成并沉淀；`v0.2.0` 版本同步、发布提交和标签已完成。证据见[v0.2.0 自举与复测证据](evidence/v0.2.0-selfhost-and-host-retest.md)与[兼容性记录](compat.md)。
- **未验证/偏差：** 真实宿主复测由同一宿主 Codex CLI 的两个独立会话完成，不是两家不同宿主；Cursor CLI 的 M3 复测被周配额阻断且未发生工具调用，M3 新能力在 Cursor 上仍未验证；Claude Code、DSH 与其它宿主未实测。v0.1.0 的 Cursor + Codex 多会话/租约结果不外推到 v0.2 新能力或新增宿主。
- **发布后补测（`v0.3.0`，2026-12-17 文档补录）：** Claude Code `2.1.351` 与 DSH `0.3.0-rc.1` 各完成一次 M3 单会话实测，覆盖 MCP 执行闭环、检索、沉淀幂等，并分别在 DSH 上覆盖归档/恢复、在 Claude Code 上覆盖 JSON/Markdown 快照导出与恢复拒绝；证据见[v0.3.0 M3 真实宿主补测证据](evidence/v0.3.0-m3-host-retest.md)。两者仍无多会话并发/租约接手/原会话恢复证据，不能写成“已支持”；Cursor 的 M3 复测仍受配额阻断。
- **开放决议处置：** OD-03 保持 `.task-tree/` 与运行数据库不入 Git、默认不提交树快照（快照含完整历史与活动凭证，需分享时另行导出并审阅）；OD-04 叶子依赖仍推迟到 M4，只有出现真实多叶互阻反馈才增内核依赖模型；OD-05 写范围提示仍为 M4 候选，当前只用认领独占与文档说明，不改造为权限系统；OD-06 保持本地 SQLite 与离线快照，不引入远端实时合并；OD-07 actor 仍是协作标签，不扩张为身份认证。
- **自举暴露的摩擦：** Windows/PowerShell 默认编码读取中文 SKILL 可能乱码，需显式 UTF-8；幂等写入首次提交时摘要已定稿，重放只能返回原结果，不能补写摘要。两项均记录在证据中，未据此改变 v0.2 协议；后续若再次出现，应评估宿主文档提示或幂等接口体验改进。
- **范围纪律：** 本次自举没有证据要求立即引入依赖图、写范围锁、宿主插件或远端服务，故 M3 按约定范围关闭，不把这些 M4 候选项伪装成本版能力。

### M4 分发、生态与按需增强（v0.3.0+）

**目标：** 降低安装门槛并验证外部采用；只做有真实反馈的增强，不预设全部都要实现。

**候选工作（按价值排序，进入前逐项评审）**

1. **分发**：PyPI 可信发布/自动构建；`uvx` 干净环境验证；Claude Code 插件或同类打包（重分发 SKILL 与 MCP 配置）；MCPB 单文件包可行性；MCP Registry 的 `server.json` 元数据发布（先核实当时规范、命名空间与验证方式）。
2. **Host 兼容性**：维护已验证宿主/版本矩阵，纳入发布检查；明确未验证宿主。
3. **按自举反馈决定的功能**：叶子依赖（`FR-TREE-08`，含硬/软阻塞决策 OD-04）、可选写范围重叠提示（OD-05）、更丰富的树导航、搜索过滤、文档锚点校验等。
4. **远端与安全**：仅当出现明确跨机协作需求时，评估 Streamable HTTP、鉴权、数据保护与审计；在此之前不默认开放网络端口。
5. **生态集成**：评估与 ICODE 等外部工作流的适配器；适配器放在独立扩展/宿主侧，内核保持零绑定。

**进入标准**：M3 退出、自举问题清单评审完成、维护者确认下一批范围。每项功能仍须满足 Definition of Done，不以“路线图写了”为由强行实现。

**第一切片交付记录（`v0.3.0`，2026-12-17）：**

- **已实装并验证：** `.github/workflows/release.yml` 由 `v*` 标签触发：完整测试与 Ruff → `uv build` 生成 sdist/wheel → 全新 venv 安装 wheel 并用 `scripts/smoke_installed.py` 走通 CLI 版本/初始化及真实 MCP stdio 握手、20 工具校验、写入分支后回读 → 独立缓存的 `uvx --from <wheel>` 临时环境重跑同冒烟 → 上传构建产物。`publish` job 使用受保护的 `pypi` environment 与 OIDC `id-token: write`，仅在 tag 且仓库变量 `PYPI_PUBLISH_ENABLED == 'true'` 时运行，无密码或长期 token。所有 CI/发布第三方 Actions 固定完整 commit SHA；CI 保持 Ubuntu/Windows × Python 3.10/3.14 四组。新增 `tests/test_release_contract.py`（发布契约静态测试）并把 `pyyaml` 纳入开发依赖。版本升至 `0.3.0`。
- **安装路径：** Git 标签可通过 `uv tool install --from "git+https://github.com/ayukyo/task-tree.git@v0.3.0" task-tree` 或 `uvx --from "...@v0.3.0" task-tree ...` 安装/运行；README 明确 PyPI 尚未发布。两命令语法先在 `v0.2.0` 验证，`v0.3.0` 标签上的实际结果记录在证据文件中。
- **未验证/未启用：** 没有配置 PyPI Trusted Publisher 或开启上传变量，真实 PyPI 上传、发布后 `uvx --from task-tree`、MCP Registry、MCPB、宿主插件均未执行；不把“配置存在”写成“已发布”。本切片发布时不新增宿主实测；发布后另以文档补录 Claude Code 与 DSH 的 M3 单会话验收（见上文及[v0.3.0 M3 真实宿主补测证据](evidence/v0.3.0-m3-host-retest.md)）。M3 验收边界仍然有效：Cursor 的 M3 新能力未验证，Claude Code、DSH 未完成多会话支持性验收。

## 4. 测试与质量策略

### 4.1 测试层次

| 层次 | 关注点 | 主要阶段 | 自动化 |
| --- | --- | --- | --- |
| 领域单元测试 | 状态推导与转换、父子约束、升格、归档、错误码、文档修订 CAS、沉淀来源校验。 | M1 起 | 是，快速、隔离。 |
| 存储/迁移测试 | 约束与触发器、事务回滚、WAL 配置、重启持久化、从空库/旧版本迁移、过高 schema 拒绝打开、`STORE_BUSY`。 | M1 起 | 是，使用临时工作区（含中文/空格路径）。 |
| 并发/崩溃测试 | 多进程竞争认领、不同叶子并行、续租/过期/接手、旧 fence 矩阵、持有者进程被杀后接手、写锁竞争。 | M1 起 | 是，多进程 + 假时钟，关键用例多轮重复。 |
| MCP 协议测试 | stdio 启动与握手、tools/list schema、tools/call 成功/错误、截断与分页、actor/workspace 配置、异常隔离。 | M2 起 | 是，通过真实 stdio 客户端进程。 |
| M3 增强与迁移测试 | 中文/Unicode 搜索、归档隐藏与恢复的祖先/后代边界、有效认领与归档事务、休眠阈值与活动汇总、来源更新提示、幂等重放/冲突/并发/失败不占键、v2→v3 迁移与幂等记录不可改删。 | M3 第一切片 | 是，接入完整内核与 MCP 协议层。 |
| 工作队列读取测试（v0.5.0） | 有效状态与活动认领在续租/过期后的读取派生、按 actor 精确过滤、分支自身与后代范围、AND 过滤、稳定分页与归档/凭据边界。 | M4 自迭代增量 | 是，内核与真实 stdio MCP 契约层。 |
| 只读诊断测试（v0.6.0） | 健康库、缺失数据库、未初始化、旧/无/过高 schema、损坏库、完整性/外键/项目异常报告、不初始化不迁移且不改变业务数据、CLI 人类可读/JSON 输出与退出码。 | M4 自迭代增量 | 是，真实临时数据库、SQLite 损坏夹具与 CLI 子进程。 |
| 终端工作队列测试（v0.7.0） | 复用 `leaf_list` 的状态/认领人/分支筛选、归档过滤、稳定分页、有限人读输出与截断提示、JSON 单对象与错误信封、缺库不初始化、只读不改数据。 | M4 自迭代增量 | 是，真实临时数据库与安装版 CLI 子进程。 |
| 终端只读节点上下文测试（v0.10.0） | 复用 `node_get` 的主干/叶子字段、文档元数据、活动认领摘要、来源更新与四节独立上限/游标；归档默认隐藏与显式包含、人读与单对象 JSON、错误信封、缺库不初始化、不写业务数据、不泄漏认领凭据。 | M4 自迭代增量 | 是，真实临时数据库与 CLI 子进程。 |
| 终端只读文档正文测试（v0.11.0） | 复用 `doc_get` 读取最新与指定历史修订；JSON 与领域结果逐字段一致、人读标题/正文/备注/摘要、归档默认拒绝与显式包含、未知文档/修订与非法参数错误、缺库不初始化、读取前后业务数据不变。 | M4 自迭代增量 | 是，真实临时数据库与 CLI 子进程。 |
| 终端只读修订目录测试（v0.12.0） | 复用 `doc_revisions` 的修订号倒序、最新修订号、limit/before 分页与末页；字段白名单不含正文；归档默认拒绝与显式包含；未知文档与非法参数；人读不显示正文；缺库不初始化与业务数据不变。 | M4 自迭代增量 | 是，真实临时数据库与 CLI 子进程。 |
| 文档修订回放与有界续读测试（v0.26.0） | `order`/`after`/`before` 的组合与严格校验、默认倒序兼容、正序完整回放、固定上界切片、末页游标与检查点、归档边界、CLI JSON/人读输出及只读前后快照。 | M4 自迭代增量 | 是，真实临时数据库与 CLI 子进程。 |
| MCP 修订目录测试（v0.27.0） | 工具注册、仅只读生成式注解与必填/可选参数；默认倒序兼容、正序与固定上界切片、排他边界与空窗、末页游标；归档拒绝与显式包含；非法方向/边界/长度错误；元数据字段白名单与不泄漏正文、业务表快照不变；真实 stdio 写入修订后经 MCP 正序续读。 | M4 自迭代增量 | 是，真实临时数据库、MCP 协议层与 stdio 子进程。 |
| 发布冒烟工具面对账（v0.27.1） | 从 MCP 注册源码提取工具名并与 `scripts/smoke_installed.py` 的预期工具清单逐项相等；新增工具漏入发布验收入口时在纯静态测试中失败，不依赖远端 CI。 | M4 自迭代增量 | 是，真实源码 AST 与发布脚本常量；安装版冒烟另见发布证据。 |
| MCP 审计时间线测试（v0.28.0） | 参数注册、只读生成式注解、`event_actor(s)` 不改变调用身份；默认倒序兼容、正序与固定边界切片、严格排他与空窗、时间窗与多值过滤；元数据白名单与认领脱敏、不泄漏载荷或正文、业务表快照不变；真实 stdio 见证变更事件后正序续读。 | M4 自迭代增量 | 是，真实临时数据库、MCP 协议层与 stdio 子进程。 |
| 列表续页范围绑定测试（v0.30.0） | `leaf_list` 绑定规范化状态、认领人、分支与归档选项；`search` 绑定查询词大小写归一、规范化类型、分支与归档；`node_get` 四节绑定节点、分节与归档。等价单值/多值或重复类型可续读，换筛选/查询/分支/节点/分节/归档、跨入口与旧通用游标被 `INVALID_ARGUMENT` 拒绝，`limit` 可变；只读快照与边界不变。 | M4 自迭代增量 | 是，真实临时数据库、CLI 与 MCP 协议层/stdio。 |
| 树总览续页上下文绑定测试（v0.31.0） | 概览游标绑定规范化焦点或全项目模式、`max_depth`、`include_archived` 与 `dormant_after_days`；同上下文调整 `limit` 与等价 UUID 可续页，改变焦点、深度、归档、休眠选项、跨入口或旧概览/通用游标被 `INVALID_ARGUMENT`/`cursor` 拒绝。领域先红后绿，CLI 与 MCP 回归；节点顺序、深度零、脱敏与只读快照不变。 | M4 自迭代增量 | 是，真实临时数据库、CLI 与 MCP 协议层/stdio。 |
| 不可变修订 UUID 直读测试（v0.32.0） | `doc_get` 与 CLI `revision` 可按修订 UUID 单独读取历史/最新正文，匹配双 ID 仍通过；缺选择器、互斥、错配、非法与未知 ID、非法修订号结构化拒绝；归档默认拒绝与显式包含、缺库不初始化、只读前后快照不变。领域先红后绿，CLI/MCP 随后补齐。 | M4 自迭代增量 | 是，真实临时数据库、CLI 子进程、MCP 协议层/stdio。 |
| 节点祖先路径测试（v0.33.0） | `node_get` 返回根到直接父节点的有序轻量摘要，根为空、目标不在路径中；归档祖先按自身标记，目标归档默认拒绝与显式包含保持；只读快照与四节续页保持。设计与回归测试在同一增量内完成；最终领域、CLI、MCP/技能均通过，未把初次测试的语法与预期错误记作有效红测。 | M4 自迭代增量 | 是，真实临时数据库、CLI 子进程、MCP 协议层/stdio。 |
| 祖先摘要文档导航测试（v0.34.0） | 每个祖先的固定字段集合、`summary_document` 只取当前 `summary` 最新修订元数据并与节点文档列表同源，根/无摘要/仅 `material` 为 `null`，不含正文；摘要改版取最新标题与修订号；归档祖先可报告路径与元数据、归档正文默认拒绝且显式包含可读；CLI JSON 同步，人读逐行仅元数据；MCP 真实协议按指针再读正文。领域与 CLI 先红后绿，MCP 正例实现后补齐。 | M4 自迭代增量 | 是，真实临时数据库、CLI 子进程、MCP 协议层/stdio。 |
| 修订文本差异测试（v0.35.0） | 同一文档定向与反向比较、增删行和上下文、同文异号与相同修订、未知修订/越界参数/归档默认拒绝与显式包含；`max_lines` 截断只影响差异页，完整总数与省略计数一致；领域、CLI 人读/JSON/错误信封、MCP 注册/参数/真实 stdio 与只读快照。领域与 CLI 先红后绿，MCP 和技能实现后补齐。 | M4 自迭代增量 | 是，真实临时数据库、CLI 子进程、MCP 协议层/stdio。 |

| 完整产出与沉淀直读测试（v0.36.0） | 按 ID 返回固定完整字段和未截断多行摘要、空摘要与可空来源；产出按所属叶/沉淀仅按目标分支判断归档，默认隐藏且拒绝不泄漏，显式包含可读；来源归档或升格后目标活跃的沉淀仍可见；非法/未知 ID、只读快照、CLI 人读/JSON/缺库不初始化；MCP 注册、参数、真实 stdio 与技能工具面。领域和 CLI 先红后绿，MCP/技能实现后补齐。 | M4 自迭代增量 | 是，真实临时数据库、CLI 子进程与 MCP 协议层/stdio。 |
| 文档正文有界行窗口测试（v0.37.0） | 最新与历史修订的窗口、空文档起点 1 空窗、非空越界起点、行预算边界、跨空行/换行归一、末换行省略、窗口外总省略数、`has_more`/`next_start_line`、归档默认拒绝与显式包含、非法 ID/修订与参数、只读快照；CLI 人读/JSON/错误信封/缺库不初始化、MCP 注册/参数/真实 stdio 与技能工具面。领域/CLI 先红后绿，MCP/技能实现后补齐。 | M4 自迭代增量 | 是，真实临时数据库、CLI 子进程与 MCP 协议层/stdio。 |
| 文档定位邻接上下文预览测试（v0.39.0） | 默认关闭及空预算；命中前后窗口互不包含命中行，数量至多 N 且受文档首尾限制；跨匹配重复邻行、空行、规范化与长行有界片段、多行查询仍只在命中行发现；不同匹配/分页中 `total_matches`、`omitted_matches`、`has_more`、`next_start_line` 不变；0、5 合法及负数、6、布尔、浮点、字符串拒绝并指向 `context_lines`；归档门禁、历史修订、只读快照；CLI `--context` 人读/JSON/错误与 MCP 参数/真实 stdio；技能工具参考与版本契约。 | M4 自迭代增量 | 是，真实临时数据库、CLI 子进程、MCP 协议层/stdio 与文档契约检查。 |
| 文档大纲测试（v0.40.0） | 空文档/末尾之后零命中；ATX 1–6 级、缩进至多3、闭合#、长标题规范化与有界片段、围栏/缩进代码/引用与原始 v0.40 的排除边界、起点含边界与预算、计数省略续读、历史修订与归档；非法布尔/浮点/字符串/越界与错误字段；CLI 人读/JSON/缺库不初始化、MCP 29工具参数与真实stdio、技能契约。领域/CLI/技能先红后绿，MCP 接入后补正例；v0.41 起识别规则由下一行替代。 | M4 自迭代增量 | 是，真实临时数据库、CLI 子进程、MCP 协议层/stdio 与文档契约。 |
| 文档大纲 Setext 补全测试（v0.41.0） | 单行 Setext 的 `=`/`-` 分别返回 1/2 级，文本行号而非下划线行号；最多缩进三个空格、长标题规范化、ATX 优先与段落后下划线不作分隔线；空行、缩进/围栏代码、引用、列表项及多行段落不误报，原 ATX 与归档/修订/分页契约保持；CLI tail 续读与真实 MCP/stdio 返回一致；技能参考与版本契约同步。 | M4 自迭代增量 | 是，真实临时数据库、CLI 子进程、MCP 协议层/stdio 与文档契约。 |
| 文档大纲章节范围测试（v0.42.0） | 每个 ATX/Setext 标题带闭区间 `section_end_line`；父节包含更深子节，同级/更高级标题在前一行关闭，文末最后逻辑行收口；范围由整篇标题计算，指定起点和预算分页不截断；领域、CLI JSON/人读与真实 MCP/stdio 一致，历史修订、归档与只读快照保持；技能参考与版本契约同步。 | M4 自迭代增量 | 是，真实临时数据库、CLI 子进程、MCP 协议层/stdio 与文档契约。 |
| 终态叶子完成时间读模型测试（v0.44.0） | `closed_at` 仅当前 `done`/`dropped` 非空，UTC `Z` 格式并与回执时间相同；非终态、重开与升格为空，重开后再完成取新值，归档后显式回读仍保持；`leaf_list` 每项、`node_get` 顶层、CLI JSON/人读与真实 MCP/stdio 一致；同页混合状态、不泄漏 `claim_id`/fence/备注，只读快照不增事件且无节点列，严格字段回归与文档契约；既有筛选、分页与归档全量回归通过。 | M4 自迭代增量 | 是，真实临时数据库、CLI 子进程、MCP 协议层/stdio 与技能/文档契约。 |
| 树总览近期活动排序测试（v0.46.0） | 默认 `created` 与显式 `created` 保持原顺序并回显；`recent` 以整棵子树而非仅可见层计算，深层叶子、认领、文档等新活动提升祖先兄弟组，时间相同保留创建顺序；项目与分支焦点均支持，父先于子 BFS、深度、状态计数、总节点和页预算不变；分页续读保持排序，换排序或省略已绑定 `sort` 的游标、旧游标被拒并指出来源；空/未知/大小写变体/`null`/整数/布尔排序在领域严格拒绝，MCP 枚举在入口校验；CLI 参数、JSON 回显、人读仅非默认显示筛选、错误信封及真实 MCP/stdio；只读快照无新增存储/事件，技能与文档契约同步。 | M4 自迭代增量 | 是，真实临时数据库、CLI 子进程、MCP 协议层/stdio 与技能/文档契约。 |
| 叶子工作队列最近更新排序测试（v0.47.0） | 默认 `created` 与显式值等价并回显；`updated` 在状态/认领/分支/归档 AND 过滤后、分页前按叶自身 `updated_at` 降序，同时间保留创建顺序；仅看叶自身而非更新子叶、文档、认领或产出，结果集合与计数不变且不写库；项目与分布在不同父下的叶、混合状态与 `closed_at` 保持；续页保留排序并支持改 `limit`，换排序、省略绑定值、旧游标被拒；空/未知/大小写变体/`null`/整数/布尔严格拒绝，MCP 枚举与 CLI choices 先校验；CLI JSON/人读与真实 MCP/stdio 一致；只读快照无新事件，技能与文档契约同步。 | M4 自迭代增量 | 是，真实临时数据库、CLI 子进程、MCP 协议层/stdio 与技能/文档契约。 |
| 叶子工作队列最近完成排序测试（v0.48.0） | 默认 `created`、`updated` 语义与回显保持；`closed` 在状态/认领/分支/归档 AND 过滤后、分页前仅按当前终态叶的派生 `closed_at` 降序置前，没有 `closed_at` 的项排后，终态并列、后一组均保留创建顺序；`done` 与 `dropped` 同场，重开后的历史完成不参与排序，`updated_at` 紧邻的旧值不替代完成时间，匹配集合/计数/旧字段与只读快照不变；跨不同父与筛选先于分页、领域与 CLI/MCP 续页保留排序及改 `limit`、换排序/省略绑定值/旧游标拒绝；`closed` 专属非法值与旧游标拒绝，MCP 枚举与 CLI choices 先校验；CLI JSON/人读、MCP 协议层完整排序与真实 stdio 排序/空值读回一致，技能与文档契约同步。 | M4 自迭代增量 | 是，真实临时数据库、CLI 子进程、MCP 协议层/stdio 与技能/文档契约。 |
| 树总览节点级子树进度汇总测试（v0.49.0） | `subtree_leaf_status_counts` 固定五键完整；叶自身计数、混合状态与有效认领、过期租约/释放/重开/升格后的计数变化、嵌套后代和隐藏更深层均累加；`max_depth=0/1` 时顶层旧计数保持本次可见语义而节点汇总仍完整；默认整棵排除归档（含继承归档）与 `include_archived=true` 纳入；焦点、分页、`sort=recent` 各页同一节点计数一致；只读事件数不变；CLI JSON/人读（含空叶 `leaves: none`）与 MCP 服务调用层（含后续页字段）透传一致。 |
| 树总览按整棵可见子树叶状态筛选测试（v0.50.0） | `leaf_statuses` 省略保持旧视图，单值/多值/重复按固定顺序规范化并回显，空/未知/大小写/非字符串严格拒绝；候选按整棵可见子树判定且先于深度、计数和分页，未匹配分支和后代都不返回；匹配层/旧计数/截断/页预算一致，节点完整子树计数不被缩窄，`child_count`/归档/休眠/认领元数据不回归；叶自身、多种有效状态、隐藏后代与分页一致；领域、CLI 重复参数（逗号不拆分）/JSON/人读/错误信封与 MCP 服务调用层，游标绑定白名单并接受等价重复、调整 `limit`，省略/更换/旧游标拒绝；既有真实 stdio 套件整体回归，本轮未新增筛选的 stdio 子进程场景；只读快照无新事件，技能与文档契约同步。 | M4 自迭代增量 | 是，真实临时数据库、CLI 子进程、MCP 协议层及既有 stdio 回归与技能/文档契约。 |
| 叶子工作队列直接父分支标题测试（v0.51.0） | 每个叶项 `parent_title` 来自同一读取快照的直接父分支当前标题，直接分支与嵌套分支取值不同，与 `parent_id` 对应；全局、分支范围、分页与会话上下文下字段一致且只读事件数不变；CLI 人读显示 `branch:` 行而 JSON/MCP 透传，既有筛选、排序、归档/认领与 `closed_at` 不回归；技能与文档契约同步。 | M4 自迭代增量 | 是，真实临时数据库、CLI 子进程、MCP 服务调用层与技能/文档契约。 |
| 叶子队列最新创建优先稳定排序测试（v0.75.0） | 领域、CLI 与 MCP 验证按存储 `created_at` 降序、并列保留创建正序、与其他筛选 AND、匹配集计数与分页、游标绑定、真实生命周期与只读；WSL 完整套件保留既有排序/投影/MCP 回归。 | M4 自迭代增量 | 是，真实临时数据与真实协议入口 |
| 叶子队列创建时间半开窗筛选测试（v0.74.0） | 领域、CLI 与 MCP 各自验证 `created_since` 含、`created_before` 严格不含、偏移/毫秒规范化、等值空窗、非法/倒置边界、组合筛选、计数分页、稳定顺序与游标绑定；真实 `leaf_finish` 释放认领后仍以创建时间命中，逐表计数保持不变。WSL 完整套件保留既有排序/投影/MCP 回归。 | M4 自迭代增量 | 是，真实临时数据与真实协议入口 |
| 终端帮助与祖先路径格式一致测试（v0.73.1） | 新增 `test_leaves_help_describes_current_ancestor_path_rendering`，经真实 CLI `main(["leaves", "--help"])` 捕获输出，验证选项存在、按行说明祖先路径为 JSON 字符串数组及 `--json` 指引；运行时输出不修改，完整 WSL 套件保留既有投影/JSON/MCP 回归。 | M4 自迭代增量 | 是，真实临时数据/帮助入口 |
| 终端祖先路径人读边界测试（v0.73.0） | 扩展现有 CLI `test_leaves_include_ancestor_path_json_human_cursor_and_read_only`：祖先标题含 ` / `、双引号与反斜杠，按 `path: ` 行标准 JSON 解码核对完整有序标题数组，核对 Unicode 原文与转义；既有默认/投影 JSON 同值、行位置、仅当前页、详情组合、游标切换与逐表只读断言保留。领域/MCP 无运行时修改；完整 WSL 套件保留既有 MCP/stdio 回归。 | M4 自迭代增量 | 是，真实临时数据库、公开 CLI、既有领域/MCP、完整 WSL 套件及文档/技能契约。 |
| 叶子工作队列当前页祖先分支路径测试（v0.72.0） | 真实临时数据库经公开 `TaskTree.leaf_list`、CLI `leaves` 与 MCP `leaf_list` 服务调用层验证：默认关闭与显式关闭、根到直接父分支有序 `id`/`title`、嵌套与 Unicode 标题、当前快照归档祖先路径、顶层字段与计数不变；仅当前页且同一游标可切换投影/详情开关续页，`include_details` 独立；分支筛选沿用既有范围；领域拒绝非布尔并验证逐表只读，CLI 核对 JSON、人读 `path:` 行位置及顶层键，MCP 核对 schema/说明、无凭据与逐表只读。未新增改名、历史标题快照、独立 stdio 专项或全字段组合断言；完整 WSL 套件保留既有真实 MCP/stdio 回归。 | M4 自迭代增量 | 是，真实临时数据库、公开领域/CLI、MCP 服务调用层、完整 WSL 套件及文档/技能契约。 |
| 叶子工作队列存储创建时间测试（v0.71.0） | 真实临时数据库经公开 `TaskTree.leaf_list`、CLI `leaves` 与 MCP `leaf_list` 服务调用层验证：新叶默认及详情条目的 `created_at` 等于节点表存储 UTC 时间；领域与 CLI 用冻结时钟经编辑、认领、完成及领域阻塞后检查原值，领域验证创建时刻与后续更新时间独立；CLI 检查 JSON、人读行序、完成状态子集与逐表计数只读；MCP 用默认时钟检查默认/详情及完成状态原值、五张表行数只读；新增用例未穷举其他字段、状态计数、预算或游标断言；这些契约由实现边界及既有全量回归保持，说明同步。新增用例不断言续租或重开，不声称时钟回拨或未来时间。完整 WSL 套件保持既有真实 MCP/stdio 回归，本版未新增独立 stdio 专项用例。 | M4 自迭代增量 | 是，真实临时数据库、公开领域/CLI、MCP 服务调用层及完整 WSL 套件中的既有真实 MCP/stdio 回归、文档/技能契约。 |
| 叶子工作队列直接父分支标题片段筛选测试（v0.70.0） | 真实临时数据库经公开 `TaskTree.leaf_list`、CLI `leaves` 与 MCP `leaf_list` 服务调用层验证：直接父分支当前标题的 NFKC→casefold→NFKC 折叠连续子串命中，叶自身标题与祖父/高层祖先不参与；实现只读直接父标题数据，不读 `brief` 或子树活动，但现有新用例未为这两项设置独立可命中的反例；空/纯空白/多行、无匹配与默认 `null` 边界（嵌入控制字符、非字符串和501字符超长由领域新增用例直接断言，CLI/MCP按各自入口验证适用的非法文本）；与其他条件 AND、显式归档与 `branch_id` 既有范围、先筛选后稳定排序与精确总数/五键 `status_counts`、默认分页预算；`include_details` 当前页投影及改详情开关续页仅由领域新增用例直接断言，CLI 新用例未开启详情、MCP 新用例传 `include_details=True` 但未断言投影字段；响应回显去首尾空白后的原输入，与等价规范化片段绑定同一游标上下文，改 `limit` 可续页（领域另验证改详情开关续页），换片段/旧上下文错误、非法值由各入口拒绝；CLI 人读与 JSON、MCP schema 与说明同步，逐表快照和行数只读。 | M4 自迭代增量 | 是，真实临时数据库、公开领域/CLI、MCP 服务调用层及完整 WSL 套件中的既有真实 MCP/stdio 回归、文档/技能契约；未新增独立 stdio 专项用例，未验证非 BMP 或分词/拼音语义。 |
| 叶子工作队列直接父分支标题排序测试（v0.69.0） | 真实临时数据库经公开领域 `leaf_list`、CLI `leaves` 与 MCP `leaf_list` 验证：先应用全部既有 AND 筛选，再按直接父分支当前标题的 NFKC→casefold→NFKC 折叠值升序稳定分组，祖父标题不参与，叶自身标题不决定组序，同一父分支组内保留创建顺序；不同父分支折叠值并列保留相互创建顺序，无单独尾组、不反转；样例为 BMP 字符（全角 ASCII、ASCII、中文等），验证规范化等价与原 `parent_title` 不改写；领域/MCP 按 `status=open`、CLI 按公开认领完成生命周期筛出混合状态后，以 `limit` 和游标读取父分支分组排序的两页并精确核对总数与五键 `status_counts`（仅匹配的 open 非零、其余四键为零），未宣称覆盖全部既有过滤；`include_details` 投影续读、默认分页预算、游标绑定，改排序/省略旧排序/错配或旧上下文游标被拒；未知值/错误类型由领域/CLI/MCP 入口校验；逐表快照与表行数只读；CLI 人读/JSON 与 MCP schema 说明及服务调用层同步。 | M4 自迭代增量 | 是，真实临时数据库、公开领域/CLI、MCP 服务调用层与文档/技能契约；未验证父分支重命名或非 BMP 字符。 |
| 叶子工作队列当前有效认领筛选测试（v0.68.0） | 真实临时数据库验证：领域 `leaf_list` 的 `claimed=true/false` 当前有效认领判定、从未认领/已释放/已到期/精确到期边界不命中、`done`/`dropped` 经公开 `leaf_finish` 释放认领后不命中、与 `unclaimed` 冲突的错误和字段、严格拒绝非布尔值、与状态/认领人/claimable/排序 AND、先筛选后排序计数分页、`include_details` 当前页与续页投影、游标绑定及逐表快照只读；CLI 覆盖 `--claimed` JSON/人读、冲突错误、分页续页、遗漏 `claimed` 游标拒绝和表行数只读；MCP 服务调用层覆盖默认/false/true、`claimed_by` 组合、冲突错误、分页续页、遗漏 `claimed` 游标拒绝、凭据不泄露和表行数只读，schema 说明同步。真实 MCP/stdio 由完整 WSL 套件既有回归保持，本版未新增专门 stdio 用例。 | M4 自迭代增量 | 是，真实临时数据库、公开领域/CLI、MCP 服务调用层及文档/技能契约；真实 MCP/stdio 由完整 WSL 套件既有回归保持。 |
| 叶子工作队列最早到期优先排序测试（v0.67.0） | 真实临时数据库经公开 `leaf_list`、CLI `leaves` 与 MCP `leaf_list` 验证：当前有效认领按 `expires_at` 升序置前、最早到期先；到期并列保留创建顺序，尾组按创建顺序且不反转；从未认领、已释放、已到期均无当前有效认领；另经真实公开生命周期（认领后 `leaf_finish`）验证 `done`/`dropped` 释放当前认领并统一进入尾组，领域/CLI/MCP 均覆盖终态无有效认领与计数；全部既有筛选先应用，`status_counts`、总数、分页、预算不变；领域测试另覆盖 `include_details` 投影切换与续页，CLI/MCP 覆盖各自入口的分页、参数校验与只读性；只读快照不改租约/节点/事件；排序绑定游标，改 `limit`/`include_details` 可续页，改排序或旧游标拒绝；领域、CLI 人读/JSON、MCP schema 说明与服务调用层同步。 | M4 自迭代增量 | 是，真实临时数据库、公开领域/CLI、MCP 服务调用层与文档/技能契约。 |
| 叶子工作队列租约到期上界筛选测试（v0.66.0） | 真实临时数据库经公开 `leaf_list`、CLI `leaves` 与 MCP `leaf_list` 验证：显式偏移/`Z` 解析、毫秒截断与规范化回显；仅当前有效认领且 `expires_at < boundary` 命中，等于边界、从未认领、已释放或已到期不命中；省略/`null` 不作为，错误类型/时间/越界严格拒绝；筛选在排序计数分页前且与既有条件 AND，详情投影和只读快照不变；规范化边界绑定游标，等价写法/改 `limit` 可续页，改值或旧游标拒绝；CLI 人读/JSON、MCP schema 说明与服务调用层同步，并覆盖既有真实 stdio 回归与文档/技能契约。 | M4 自迭代增量 | 是，真实临时数据库、公开领域/CLI、MCP 服务调用层、既有真实 stdio 回归与文档契约。 |
| 叶子工作队列最早完成优先排序测试（v0.65.0） | 真实临时数据库经公开 `leaf_list`、CLI `leaves` 与 MCP `leaf_list` 的既有关闭完成排序用例扩展验证：`closed_asc` 在全部筛选后最早完成先、`done`/`dropped` 同场且无 `closed_at` 尾组保持创建顺序；同完成时间与尾组稳定，不反转 `closed`，不从 `updated_at` 或历史完成推断，不改其他排序、状态计数、分页预算、当前页详情投影或只读快照；游标绑定排序值、续页保序且改排序/旧游标拒绝；领域、CLI choices、MCP schema/description 与非法值边界同步，覆盖既有真实 stdio 回归与文档/技能契约。 | M4 自迭代增量 | 是，真实临时数据库、公开领域/CLI、MCP 服务调用层、既有真实 stdio 回归与文档契约。 |
| 叶子工作队列当前终态完成时间窗（v0.64.0） | `leaf_list`、CLI `leaves`、MCP；领域/CLI/MCP 参数校验与当前页过滤、规范化边界与游标、排序分页计数、说明/技能/发布证据 | 单元、CLI、MCP、WSL/Windows 全量、只读复核、真实树回填 | 已随 v0.64.0 交付并验证 |
| 叶子工作队列匹配集五态状态分面计数测试（v0.63.0） | 真实临时数据库经公开 `leaf_list`、CLI `leaves` 与 MCP `leaf_list` 服务调用层验证：返回顶层始终包含固定顺序的 `open`/`in_progress`/`blocked`/`done`/`dropped` 五个非负整数，零值不省略；混合状态与真实认领夹具的五值之和等于 `total_matches`，计的是完整过滤匹配集而非当前页，`limit`、排序、游标翻页与 `include_details` 不改同一匹配集计数；单状态、多状态、认领人、`unclaimed`、`claimable`、分支、标题、更新时间与归档等条件按 AND 筛选后计数，无匹配仍五项为零并符合只读快照；默认叶项投影与既有 CRUD/列表字段不变。CLI JSON/人读（默认与空匹配）及 MCP 服务调用层透传一致，并在既有真实 stdio 用例中补充工具说明、默认/显式关闭/启用详情与续页的 `status_counts` 断言。技能、文档与证据同步。 | M4 自迭代增量 | 是，真实临时数据库、公开领域/CLI、MCP 服务调用层、既有真实 stdio 回归与文档契约。 |
| 叶子工作队列当前可认领筛选测试（v0.62.0） | 公开 `leaf_list` 在真实临时数据库仅返回未归档且当前有效 `open` 的叶：未认领、过期/释放后仍为 open、重开后再可认领等路径；排除 in_progress、blocked、done、dropped、归档/继承归档，显式 `include_archived=true` 也不纳入归档；与状态、多状态、claimed_by、unclaimed、branch、title、updated 窗和归档 AND，确认 `claimable=true & unclaimed=true` 是当前无有效认领的 open 叶；先过滤再排序计数分页、默认 created 保持，`filters.claimable` 恒回显、省略/false 等价且续页切换 true/false 或缺少该绑定的旧游标被拒，改 limit 可续页，include_details 投影与只读快照不变；领域严格拒非布尔，CLI JSON/筛选行/错误信封，MCP 服务调用层参数与返回，既有真实 stdio 全量回归。技能参考、文档与证据同步。 | M4 自迭代增量 | 是，真实临时数据库、公开领域/CLI、MCP 服务调用层、既有真实 stdio 回归与文档契约。 |
| 叶子工作队列可选存储详情测试（v0.61.0） | 真实临时数据库经公开 `leaf_list`、CLI `leaves`、MCP `leaf_list` 服务调用层与独立真实 stdio 子进程验证：默认页叶项省略两个字段；启用后当前页各项带存储的 brief 与完成标准（外层规范空白后不裁剪内部空白与多行内容），空 brief 保留空字符串、缺省标准为 `null`；只在选页后投影，不改变匹配、顺序、总数、预算与归档；切换 `include_details` 前后相同游标等价且能续页，显式 false 与默认一致，领域严格拒非布尔，CLI 人读仅打印非空区块且全文可读，前后只读快照不变；技能参考、文档与证据同步。 | M4 自迭代增量 | 是，真实临时数据库、公开领域/CLI/MCP 服务调用层、真实 stdio 子进程、文档契约与全量回归。 |
| 终端节点上下文可选自身更新时间测试（v0.60.0） | 在真实临时数据库用公开接口准备带活动认领的叶、阻塞叶、已完成叶、分支与显式归档节点；默认人读（以活动叶为例）不含新增行，活动叶和分支第一页对应 `--json` 带/不带选项结果一致；启用 `--show-updated` 时每个返回节点在 `Revision:` 之后紧邻显示 `Updated at: <updated_at>`，等于同一 `node_get` 的节点自身存储时间并先于 `Archived at:`、`Closed at:` 或 `Active claim:`；核对子节点第二页与游标、来源陈旧标记仍正常，完整 `export_snapshot` 前后相等（含任务、认领、事件等），不续租、不写时间；技能参考、文档与证据同步。 | M4 自迭代增量 | 是，真实临时数据库、CLI 入口、既有领域/MCP/文档契约与全量回归。 |
| 终端总览活动时间可见性测试（v0.59.0） | 在真实临时数据库复用概览夹具（根、活动认领叶、阻塞叶、归档子树与休眠活动），比较带/不带 `--show-activity` 的 `--json` 完全等价并验证默认人读不含活动行；启用时按 `--include-archived` 返回的全部节点逐个断言标题后紧邻 `  last activity: <last_activity_at>`，值等于同一结果已有字段；另将渲染输入的一个节点 `last_activity_at` 设为 `null` 并断言输出 `  last activity: none`，不把合成渲染检查称为数据库活动计算；前后数据库各表计数一致；另取带 `next_cursor` 的第二页，核对带选项的人读逐节点渲染、JSON 严格不变、游标链与计数不变。既有筛选、深度、只读事件断言保持；不新增工具、参数到领域/MCP、表或迁移。技能参考、文档与证据同步。 | M4 自迭代增量 | 是，真实临时数据库、CLI 入口、既有领域/MCP/文档契约与全量回归。 |
| 终端工作队列更新时间可见性测试（v0.58.0） | 在既有更新排序与最近完成排序的人读断言中验证每个叶标题下有 `  updated: <updated_at>` 且值等于同一结果中该叶的 `updated_at`；活动认领叶和终态叶都显示，终态叶仍保留可空 `closed:`，其行位于 `updated:` 之后。既有 JSON/MCP/领域断言确认返回字段、筛选、排序、分页、游标、计数、归档和只读事件不变；仅展示增量，不新增工具、参数、表、迁移或写入路径。技能参考与文档契约同步。 | M4 自迭代增量 | 是，真实临时数据库、CLI 子进程、既有 MCP 与全量回归、技能/文档契约。 |
| 叶子队列更新时间窗测试（v0.57.0） | 新增断言验证半开区间：`updated_since` 含等值、`updated_before` 排等值、相等为空，缺少边界的单侧窗口正确，下界晚于上界以 `INVALID_ARGUMENT`/`details.field=updated_before` 拒绝；只比较叶自身 `updated_at`，与分支、状态、无有效认领、认领人、标题片段和不同排序 AND，过滤先于排序计数分页；边界必须带显式偏移，响应 `filters` 规范化 UTC 或 `null`，`+08:00` 等价时刻可续页、换边界或旧游标拒绝、改 `limit` 接受；租约到期不移动叶更新时间，只读事件与各表行数不变；CLI JSON/人读/Filters/错误信封与真实 MCP schema 默认/可空与透传/分页覆盖，保留既有真实 stdio 整体回归，本轮未单独新增时间窗 stdio 场景；技能与文档契约同步。 | M4 自迭代增量 | 是，真实临时数据库、CLI 子进程、MCP 服务调用层与既有 Linux 真实 stdio 回归、技能/文档契约。 |
| 叶子队列最早更新优先排序测试（v0.56.0） | 新增断言验证 `sort=updated_asc` 与既有排序并存路径；按每个叶自身 `updated_at` 升序、时间并列保留创建顺序，过滤先于排序分页，认领或完成后的叶按自身 `updated_at` 参与排序且读取不改写时间；覆盖分支、单状态、多状态、无有效认领、认领人、标题片段的 AND 过滤结果及分页，游标绑定 `sort`、换排序或旧游标拒绝、改 `limit` 接受；领域/CLI/MCP schema 拒绝非法值，CLI JSON/人读/分页与 MCP 服务调用层结果正确（MCP 用例的更新顺序不同于创建顺序）；只读事件数不变且不改变默认 `created`、`updated` 规则。其余筛选排序组合与既有真实 MCP/stdio 场景由完整套件回归，本轮未单独新增 `updated_asc` 的 stdio 断言；技能与文档契约同步。 | M4 自迭代增量 | 是，真实临时数据库、CLI 子进程、MCP 服务调用层、完整 Linux 套件的既有真实 stdio 回归与技能/文档契约。 |
| 叶子队列规范化标题排序测试（v0.55.0） | 新增断言验证 `sort=title` 与既有排序并存路径；标题以 NFKC→casefold→NFKC 折叠后的码点升序，折叠等价并列保留创建顺序，不按数字自然、locale、拼音、父分支标题或 `brief` 排序，返回原文且活动更新时间不改顺序；覆盖分支、单状态、无有效认领、标题片段的 AND 过滤结果及按标题分页，游标绑定 `sort`、换排序或旧游标拒绝、改 `limit` 接受；领域/CLI/MCP schema 拒绝非法值，CLI JSON/人读/分页与 MCP 服务调用层结果正确；只读事件数不变。其余筛选排序组合与既有真实 MCP/stdio 场景由完整套件回归，本轮未单独新增 `title` 的 stdio 断言；技能与文档契约同步。 | M4 自迭代增量 | 是，真实临时数据库、CLI 子进程、MCP 服务调用层、完整 Linux 套件的既有真实 stdio 回归与技能/文档契约。 |
| 叶子队列无有效认领筛选测试（v0.54.0） | `unclaimed` 只排除仍被未过期且未释放租约占用的叶，覆盖未认领、过期、已释放与三态叶；与状态、多状态、认领人、分支、标题、归档及排序 AND，矛盾条件为空，先过滤再分页；`filters.unclaimed` 恒为布尔值，省略与 false 等价且可互相续页，切换 true/false 拒绝旧游标，非法非布尔值拒绝；CLI 人读/JSON/续页/只读与真实 MCP 参数 schema、透传、分页和拒绝契约，文档技能同步。 | M4 自迭代增量 | 是，真实临时数据库、CLI 子进程、MCP 内存调用与文档契约；Linux 环境覆盖真实 MCP async 测试。 |
| 叶子队列标题片段筛选测试（v0.53.0） | `title_contains` 对叶自身标题做 NFKC→casefold→NFKC 连续子串匹配：覆盖两步折叠后相同的全/半角、连字、大小写与重音组合实例，及仅折叠后相同才等价、非分词、严格单行/控制与分隔符/字符数边界和仅叶自身标题，不搜父分支/`brief`，与状态、认领人、分支、归档和排序 AND，过滤后分页，原文回显与折叠等价游标续页、换语义拒绝和读事件数不变；CLI 人读/JSON/游标及真实 MCP/stdio schema 与结果，文档技能同步。 | M4 自迭代增量 | 是，真实临时数据库、CLI 子进程、MCP 服务/协议调用层与文档契约。 |
| 树总览顶层范围进度汇总测试（v0.52.0） | 顶层 `scope_leaf_status_counts` 按全项目与分支焦点汇总整棵可见子树的五态，深度浅、节点隐藏/分页及 `leaf_statuses` 筛选不缩小它，`include_archived` 口径与节点汇总一致；旧顶层计数、节点汇总、分类排序、游标与事件数不变；CLI 两行区分人读、JSON 与 MCP 透传，文档与技能同步。 | M4 自迭代增量 | 是，真实临时数据库、CLI 子进程、MCP 服务/协议调用层与文档契约。 |
| 文档大纲父标题导航测试（v0.45.0） | 多级标题的父指针指向最近先前更低级标题；同级/更高级切换分支、跳级仍挂最近更低级祖先、开头多根为 `null`；完整结构先计算，`min_level`/`max_level` 隐藏父、`start_line` 跨父、分页与续读都不改变父源行；空文档、归档、历史修订和只读快照不回归；严格字段、CLI JSON/人读、真实 MCP/stdio、技能与文档契约同步。 | M4 自迭代增量 | 是，真实临时数据库、CLI 子进程、MCP 协议层/stdio 与技能/文档契约。 |
| 文档大纲标题级别筛选测试（v0.43.0） | `min_level`/`max_level` 默认 1/6、严格 1–6 且 min 不大于 max、布尔/浮点/字符串/越界/倒置拒绝并指出来源；范围先筛选再计数分页并回显，空文档/范围无匹配/零命中为空，续读保留同一修订与两边界；`section_end_line` 仍由完整未筛选整篇标题计算且不被级别、起点、分页截断；历史修订、归档与只读快照；CLI 参数、JSON/人读 `Levels:` 与续读提示、真实 MCP/stdio 及技能契约。 | M4 自迭代增量 | 是，真实临时数据库、CLI 子进程、MCP 协议层/stdio 与文档契约。 |
| 文档修订有界行定位测试（v0.38.0） | 最新与历史修订、大小写折叠、首尾空白、行内重复命中、200 字符有界片段、起点与 limit 分页、总数/省略数/下一检索起点、空文档/空匹配、非法查询与预算、非空越界起点、归档默认拒绝与显式包含、只读快照；CLI 人读/JSON/错误信封/缺库不初始化、MCP 注册/参数/真实 stdio 与技能文档契约。领域/CLI先红后绿，MCP/技能描述实现后补齐。 | M4 自迭代增量 | 是，真实临时数据库、CLI 子进程与 MCP 协议层/stdio。 |
| 分支焦点树总览测试（v0.29.0；v0.29.1 补全） | 默认主干兼容；分支焦点仅返回焦点及后代、相对深度与局部计数；`v0.29.1` 专项验证焦点 `max_depth=0` 仅返回分支头且计数为零、主干 0 拒绝、焦点/全项目/它分支游标跨用拒绝、规范化 UUID 续页、旧格式拒绝，CLI JSON/错误与真实 MCP 同契约。既有用例覆盖缺失/非分支/归档、显式包含、活动认领脱敏、只读快照和人读；不把原标签未实现的深度零/绑定记入 v0.29.0。 | M4 自迭代增量 | 是，真实临时数据库、MCP 协议层、stdio 与 CLI 子进程。 |
| 搜索类型分面测试（v0.13.0） | 领域、MCP 与 CLI 对四类结果的单选/多选、去重与固定顺序规范、空集合/未知值/错误类型拒绝；先过滤再分页以确认 total_matches/next_cursor/truncated；默认全选与归档过滤兼容；人读 Filters 与 JSON types；只读不写。 | M4 自迭代增量 | 是，内核、真实 stdio MCP 与 CLI 子进程。 |
| 端到端宿主验收 | 两个真实 Agent 会话在不同宿主/进程中的读树、认领、执行记录、沉淀、完成；冲突与失效 token 恢复。 | M2 起 | 半自动/人工记录；保留宿主版本、配置与调用证据。 |
| 分发与安装冒烟 | 干净环境使用发布包/`uvx` 启动 MCP；README 命令逐条验证；技能包可被目标宿主加载。 | M2/M4 | 发布前人工 + 可自动化部分纳入 CI。 |

### 4.2 关键测试用例设计要点

- **并发认领**：用进程池/子进程在同一个临时工作区同时启动，使用同步屏障尽量同时发起 `leaf_claim`；汇总结果断言恰好 1 个成功、其余 `CLAIM_HELD`；数据库最终恰好 1 条有效 claim、fence 只递增一次；重复多轮。另测 N 个叶子被 N 个进程各自认领全部成功。
- **过期与接手**：注入假时钟，认领（fence=1）→ 推进至过期 → 第二方认领成功（fence=2）→ 回拨/保持时间让旧凭证尝试 `leaf_renew`、`leaf_release`、`output_add`、`leaf_finish`，全部被拒且无副作用；新持有者对应操作成功。边界值：到期前一刻可续租/交付，恰在到期时刻按过期处理（统一约定并测试）。
- **过期但未接手**：旧持有者过期后尝试续租/交付应得到 `CLAIM_EXPIRED`；此时无持有者，任意合格参与者可重新认领（更大 fence）。
- **释放/完成后的旧凭证**：`leaf_release` 或 `leaf_finish` 后旧 token 的所有操作均被拒；重新认领后旧 token 仍无效（`FENCE_STALE`/`INVALID_CLAIM`，按最终错误码表断言稳定映射）。
- **事务原子性**：多步操作（接手、完成、升格、归档检查、沉淀）制造中途校验失败，断言无部分写入、无半更新事件。
- **文档 CAS**：两个并发修订基于同一基准，断言 1 成功 1 冲突；历史修订不可见任何更新路径；节点摘要唯一约束（含并发创建摘要）。
- **不可变历史**：对修订/产出/沉淀/事件直接尝试 UPDATE/DELETE（测试中通过 SQL）被触发器拒绝；应用层无对应工具。
- **CRASH/重启**：子进程持锁时强制终止，数据库仍可打开且无损坏；等租约过期由新进程接手。WAL 模式下已提交数据重启可见。
- **MCP 契约**：工具清单与 schema 快照；所有领域错误映射为稳定错误码；无效参数、未知工具、截断大结果、服务内部异常不泄露堆栈/绝对路径；两个 server 进程共享同一工作区。
- **跨平台**：CI 阻断覆盖 `ubuntu-latest`、`windows-latest` 与 `macos-latest`，Python 3.10 与 3.14；release 构建矩阵同样覆盖三系统，各自安装并冒烟后上传平台命名产物，Linux 产物是条件式发布的唯一输入；路径含空格、中文、Unicode 标题作为常规用例。发布前以真实 MCP 客户端核对工具注解与现有行为是否一致，新增幂等/破坏性声明必须有对应回归，不用注解代替权限控制。

### 4.3 执行与证据

- 自动化测试在每次合并前必须全绿；并发/崩溃用例即使耗时较长也纳入 CI（可分组并行），不允许以“本地偶现”跳过。
- 宿主端到端验收记录放入 `docs/compat.md` 或 README 的验证矩阵：宿主与版本、OS、安装方式、执行场景、结果、日期、证据位置；未验证不写“支持”。
- 每个里程碑结束做一次简短复盘：已验证/未验证、偏差、文档更新、下一阶段调整写入对应里程碑记录或 issue。

## 5. 需求到里程碑追踪（摘要）

| 需求 | 优先级 | 主要里程碑 | 备注 |
| --- | --- | --- | --- |
| FR-TREE-01…06 | P0 | M1（M2 暴露接口） | 结构与元数据、升格。 |
| FR-TREE-07 / 08 | P1 | M3 / M4 | 归档/恢复/休眠已随 `0.2.0` 交付并验证；叶子依赖仍在 M4 按反馈，当前未实装。 |
| FR-DOC-01…05 | P0 | M1（M2 暴露接口） | 修订、摘要唯一、CAS、来源固定修订。 |
| FR-DOC-06 | P1 | M3 | 来源更新提示已随 `0.2.0` 交付并验证。 |
| FR-LEAF-01…04 | P0 | M1（M2 暴露接口） | 五态展示、显式状态操作、完成校验。 |
| FR-CLAIM-01…06 | P0 | M1 | 并发/租约/fencing 核心。 |
| FR-CLAIM-07 | P1 | M3 | 幂等键已随 `0.2.0` 交付于 `output_add`/`sediment_add`，由自动化与 Codex 自举复测验证。 |
| FR-KNOW-01…04 | P0 | M1（M2 暴露接口） | 产出与沉淀。 |
| FR-QUERY-01…02 | P0 | M1（M2 暴露接口） | 有界详情与清晰错误。 |
| FR-QUERY-03…04 | P1 | M3 | 搜索与快照导出/受控导入已随 `0.2.0` 交付；快照由 CLI/Python 提供，不在 MCP 工具面。 |
| FR-QUERY-05 | P1 | M4 自迭代增量 | 只读叶子工作队列 `leaf_list` 随 `0.5.0` 交付；由内核与 MCP 自动化覆盖，属于读取派生，不新增持久状态。 |
| FR-IF-01…05 | P0 | M2 | MCP、SKILL、宿主说明、错误/schema、actor。 |
| FR-IF-06 | P2 | M4+ | 远程传输仅按需求评估。 |
| FR-DATA-01…03 | P0 | M1 | 本地 SQLite/迁移/离线。 |
| FR-DATA-04 | P1 | M3 | 可携带导出/导入已随 `0.2.0` 交付并覆盖摘要、篡改、非覆盖与全表恢复；真实自举由 Codex 会话验证。 |
| NFR-01/02/05/07 | 跨阶段 | M1 起建立并持续验证 | 并发正确性、上下文经济、可维护、性能基准随实现补测。 |
| NFR-03/04/06/08 | 跨阶段 | M1/M2/M4 | 跨平台、易安装、可审计、开源治理。 |

## 6. 风险与应对

| 风险 | 表现 | 应对 |
| --- | --- | --- |
| 范围蔓延成 PM/工作流/Git 工具 | 加排期、完成度、自动合并、CI 状态同步等需求不断出现。 | 以非目标（NG1–NG7）和“无法落回知识—任务树概念”为拒绝依据；外部流程以产出引用或独立适配器对接，不进内核。 |
| 树无限生长导致难用 | 分支与历史叶子过多、摘要过期、Agent 读不到重点。 | 摘要修订、沉淀、归档、搜索、有界输出；M2 后立即自举，按真实检索痛点调整导航，而非预设复杂治理。 |
| 并发/租约边界 bug（时钟回拨、续租与接手竞态） | 两个执行者都认为持有、旧执行者覆盖结果或状态卡在进行中。 | 单库事务 + 状态派生 + fencing + 过期矩阵测试与多进程压力测试；本地墙钟假设写入文档；若发现时钟跳变风险，再评估以数据库时间/单调策略增强。 |
| 上下文过载或工具面过碎 | 工具结果过大、Agent 不知道何时用哪个工具。 | 有界读取、摘要与参考文档；17 个 P0 工具保持精简，M3 新增工具仅围绕检索、归档与幂等场景，继续扩张需自举证据；SKILL 给清晰工作流而非逐工具长文。 |
| MCP SDK/协议演进 | SDK 升级破坏启动或 schema 行为。 | 薄适配层隔离；锁定并记录版本；协议自动化测试；升级作为独立变更验证。 |
| 宿主差异与配置漂移 | 文档命令在某个宿主版本失效。 | 兼容矩阵记录实测版本；未测标“未验证”；每次发布前重跑接入冒烟。 |
| 本地信任模型被误当安全机制 | 用户以为 actor/fence 能防恶意用户或 Agent。 | README 与 SKILL 明示边界；actor/claim 是协作协调而非认证；远程/权限能力不得悄悄扩大范围。 |
| 分发与打包摩擦（Windows、Python 环境） | 用户无法用 `uvx` 启动或路径失败。 | M1 起 Windows CI；M2/M4 干净环境验证；README 只写已测命令；MCPB 等作为候选而非前提。 |
| 文档漂移与维护负担 | 需求/架构/计划/SKILL 互相矛盾。 | 同变更更新文档；里程碑检查清单；保留暂定决议表与更新日期；避免重复大段内容，引用真源。 |
| 单人维护与优先级过载 | 同时推进三个宿主、注册表、远程、生态。 | 里程碑顺序交付；P1/P2 明确不承诺；M4 逐项按反馈进入；自动化优先覆盖内核与并发。 |

## 7. 完成定义（Definition of Done）

一项功能只有同时满足以下条件才算完成：

- 关联的需求编号/优先级明确，行为与非目标一致，不破坏不变量。
- 实现位于正确层次（领域逻辑在 `core`，MCP 层只做适配），错误码稳定且映射明确。
- 有自动化测试覆盖正常、失败、边界与并发相关路径（适用时）；跨平台 CI 通过。
- 工具 schema/说明、SKILL 参考、需求/架构文档与变更日志（发布时）同步更新。
- 在干净环境按 README 可复现；宣称支持的宿主有实测记录。
- 无密钥、无来源不明内容、无未声明的网络依赖；新增暂定决策已记录。

## 8. 当前推进重点

1. M0、M1、M2、M3 已交付；`v0.1.0`、`v0.2.0` 已打标签发布；M4 第一切片（分发基线）已作为 `v0.3.0` 交付，`v0.4.x` 与当前 `v0.75.0` 的增量见 §1，其中 `v0.19.0` 为审计实体过滤，`v0.19.1` 为技能按需加载补丁，`v0.20.0` 为只读审计时间窗，`v0.21.0` 为增量续读下界，`v0.22.0` 为审计正序回放与方向化续读游标，`v0.23.0` 为审计过滤回执补齐上界，`v0.24.0` 为终端分页人读续读指引，`v0.25.0` 为终端领域错误可操作提示，`v0.26.0` 为文档修订正序回放与定向续读，`v0.27.0` 为 MCP 修订目录，`v0.27.1` 修复发布冒烟的清单遗漏（不改运行时），`v0.28.0` 增加 MCP 脱敏审计时间线，`v0.29.0` 为树总览增加分支焦点与有界子树，`v0.29.1` 补齐深度零和焦点绑定游标，`v0.30.0` 将叶子队列、检索与节点分节的续页游标绑定到原查询范围，避免换筛选后误拼接旧页，`v0.31.0` 让树总览游标绑定焦点、深度、归档与休眠选项，避免换渲染上下文后误接偏移，`v0.32.0` 支持按不可变修订 UUID 直接读取历史正文并新增终端只读 `revision`，`v0.33.0` 让 `node_get` 返回从根到直接父节点的轻量祖先路径，`v0.34.0` 让每个祖先返回当前摘要文档的元数据指针但不内联正文，`v0.35.0` 让领域、MCP 与终端只读比较同一文档两个修订的统一格式文本差异，`v0.36.0` 让领域、MCP 与终端按 ID 完整读取产出与沉淀且不加载父节点或来源正文，`v0.37.0` 让领域、MCP 与终端只读读取文档正文的有界逻辑行窗口并新增终端 `excerpt`，`v0.38.0` 让领域、MCP 与终端按修订逻辑行有界定位匹配文本并新增终端 `find`。`v0.39.0` 为文档定位增加可选的有界邻接上下文预览，不改变匹配计数与续读起点；`v0.40.0` 增加有界只读 Markdown ATX 文档大纲，不返回正文、不写修订；`v0.41.0` 为同一大纲补齐单行 Setext 标题；`v0.42.0` 为每个大纲标题增加整篇计算的闭区间 `section_end_line`，不增加工具或写入口。`v0.43.0` 为文档大纲增加标题级别闭区间筛选，仍按整篇完整结构计算章节终点、无新工具或写入路径；`v0.44.0` 为终态叶子增加派生完成时间 `closed_at`，`v0.45.0` 为只读大纲标题增加父标题源行号 `parent_line_no`，`v0.46.0` 为树总览增加同级近期活动排序 `sort`，`v0.47.0` 为叶子队列增加叶自身最近更新排序，`v0.48.0` 为同一队列增加最近终态完成排序 `closed`，`v0.49.0` 为树总览每个返回节点增加整棵可见子树叶状态汇总 `subtree_leaf_status_counts`，`v0.50.0` 为同一总览增加按整棵可见子树叶状态筛选的可选 `leaf_statuses`（CLI 重复 `--leaf-status`），仍无新工具或写入路径；`v0.51.0` 为 `leaf_list` 每项增加直接父分支当前标题 `parent_title`；`v0.52.0` 为 `tree_overview` 顶层增加整棵所选范围可见子树五态计数 `scope_leaf_status_counts`，独立于深度、分页与叶状态筛选，旧顶层计数与节点汇总保持原义；`v0.53.0` 为 `leaf_list`/CLI `leaves` 增加只读标题片段筛选 `title_contains`，以 NFKC→casefold→NFKC 的连续子串匹配叶自身标题并与其余过滤条件组合；`v0.54.0` 为 `leaf_list`/CLI `leaves` 增加无有效认领筛选 `unclaimed`，按当前未过期且未释放的租约判定；`v0.55.0` 为 `leaf_list`/CLI `leaves` 增加规范化标题升序排序 `sort=title`，先过滤再按 NFKC→casefold→NFKC 折叠后的码点稳定排序，并列保留创建顺序；`v0.56.0` 为 `leaf_list`/CLI `leaves` 增加最早更新优先排序 `sort=updated_asc`，先过滤再按每个叶自身 `updated_at` 升序稳定排序，时间并列保留创建顺序，仅作久未更新优先的浏览视图。当前阶段增量集中在只读范围读取、稳定续页、来源/记录直读、归属/资料导航、修订对照、分段正文与有界行定位，不新增表、schema 或写路径。当前可用安装渠道为源码、Git 标签 `uv tool install`/`uvx` 与本地构建 wheel，PyPI 可信发布通道已配置但默认关闭、未上传。许可证、版权主体与 Python/uv 基线的后续调整仍需显式记录。 `v0.62.0` 为叶子工作队列增加可选 `claimable`，仅保留未归档且当前有效状态为 `open` 的叶，不认领、不预占；仍只读、29 工具、schema v3，无新表、迁移、事件或写入。`v0.63.0` 为叶子工作队列响应顶层增加始终返回的匹配集五态状态计数 `status_counts`，按全部 AND 过滤后、分页前的完整匹配集计算并与 `total_matches` 同口径；CLI 人读增加固定顺序状态行，JSON/MCP 透传，不改叶项、排序、分页、游标、详情投影或只读性。`v0.64.0` 另为叶队列增加可选当前终态完成时间窗 `closed_since` / `closed_before`（CLI `--closed-since` / `--closed-before`），以严格解析并规范化到 UTC 毫秒的边界筛选当前 `done`/`dropped` 叶自身派生 `closed_at` 的半开区间；任一侧可省略，规范化边界绑定游标，不改写时间、不将历史完成或租约到期当当前完成，也不扩大查询/写入权限。`v0.65.0` 为只读叶子工作队列的 `sort` 增加 `closed_asc`，先应用全部既有筛选，再将当前 `done`/`dropped` 且自身派生 `closed_at` 非空的叶按完成时间升序置前、无完成时间的叶按原创建顺序列后；同值与尾组保留稳定创建顺序，不改写时间、其他排序、计数分页或写入边界。`v0.66.0` 为只读叶子工作队列增加可选的当前有效认领租约到期上界筛选 `lease_expires_before`：规范化为 UTC 毫秒边界后，仅当前有效认领的到期时刻严格早于边界才命中，无有效认领或恰在边界不命中；省略/`null` 不作为，不认领、不续租、不修改租约；当前有效性沿用只读快照的当前时钟判断，不调时或写回时钟。在排序、状态计数和分页前与其他条件 AND，并绑定续页游标。`v0.67.0` 为只读 `leaf_list`、CLI `leaves --sort` 与 MCP `leaf_list` 的 `sort` 增加 `lease_expires_asc`：全部既有筛选后，当前有有效认领的叶按该认领的 `expires_at` 升序置前，最早到期先；无有效认领的叶统一列后并保留创建顺序，到期并列与尾组稳定、尾组不反转。只读已有租约，不认领、不续租、不释放或延长租约、不调时或写回时钟，不改变既有筛选、计数、分页预算、投影或写入。 `v0.71.0` 为只读叶子队列条目新增节点存储的 `created_at`，默认与详情均返回，不改其他字段、筛选、排序、计数、分页或写入。`v0.72.0` 为只读叶子队列条目增加默认关闭的祖先分支路径投影 `include_ancestor_path`，仅为当前页提供从根到直接父分支的有序 ID/标题，不改筛选、排序、计数、分页预算或写入；`v0.73.0` 仅把该投影的 CLI 人读 `path:` 行改为可转义的 JSON 字符串数组，解决含分隔符标题的展示歧义，领域、JSON、MCP 与写入不变。
2. **M4 其余候选未开始，按反馈逐项评审：** 真实 PyPI 上传及发布后验证、宿主插件/MCPB/注册表、叶子依赖（FR-TREE-08）、写范围提示等；进入前确认实际采用阻碍、兼容策略与验证方式，不预先扩张成 PM、Git 或通用工作流平台。
3. **持续保留的验证项：** 按维护者要求继续补齐此前待验收项。2026-12-17 已完成 Claude Code `2.1.351` 与 DSH `0.3.0-rc.1` 各一次 M3 单会话真实宿主补测（证据见[v0.3.0 M3 真实宿主补测证据](evidence/v0.3.0-m3-host-retest.md)），但它们都**没有**完成多会话并发、租约接手、旧凭证拒绝或原会话恢复，故不记为“已支持”。仍未验证/待执行：Cursor 的 M3 新能力复测与原会话恢复（本轮仍被周配额阻断）、Claude Code 与 DSH 的多会话支持性验收、其它平台/原生 Windows 启动路径；只有真实执行并留证后才改为已验证，受配额、安装或权限限制时如实记录阻塞。稳定版本的本地全局安装/只读验证也不替代这些宿主验收。
4. **发布后维护：** 通过真实使用决定后续优先级；出现任务树自身缺陷或文档漂移时先修正并补测试，不回改已发布标签。每次稳定版发布收尾都核对真实项目树的共享主干摘要：若仍将旧版本写成现状，经授权以 `base_revision` 做 `doc_revise` CAS 更新并保留旧修订，读取新旧修订和历史目录留证；它属于知识维护，不触发新版本、重装宿主或 PyPI 上传。
