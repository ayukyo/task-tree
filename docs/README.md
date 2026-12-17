# 文档索引

本目录保存 task-tree 的长期设计、计划与开发说明。M1 与 M2（MCP/SKILL）已作为 `v0.1.0` 交付；M3 的搜索、归档/恢复、休眠/来源提示、追加写入幂等，以及仅 CLI/Python 提供的 JSON/Markdown 快照导出与非覆盖式导入已作为 `v0.2.0` 交付；M4 的可信分发与安装验证基线已作为 `v0.3.0` 交付（发布工作流、干净 venv 与 `uvx` 的 CLI/MCP 冒烟、默认关闭的 PyPI Trusted Publishing 配置；尚未上传 PyPI）；**`v0.4.1` 已发布**：校准 MCP 工具安全注解，`branch_archive`/`branch_restore` 声明幂等、`leaf_promote` 声明破坏性并在说明中写明单向不可逆与字段清理，工具面仍为 20 个、schema 仍为 v3，见[v0.4.1 发布验证记录](evidence/v0.4.1-release-verification.md)；**`v0.4.0`（历史版本）** 已发布 `tree_overview` 节点条目的只读 `active_claim`，让协调者直接看到有效叶子认领的执行者与过期时间，不暴露认领凭据，[v0.4.0 发布验证记录](evidence/v0.4.0-release-verification.md)保存其本地回归、构建摘要与发布结果。真实用法见[开发与测试说明](development.md)，宿主实测状态与边界见[兼容性记录](compat.md)。`v0.2.0` 的新工具与快照已由两个独立 Codex CLI 会话完成自举复测；Cursor CLI 的 M3 复测尝试被周配额阻断，Cursor 的 M3 新能力仍未验证。`v0.3.0` 发布后另补录了 Claude Code `2.1.351` 与 DSH `0.3.0-rc.1` 各一次 M3 单会话实测（各有边界，未完成多会话支持性验收），见[v0.3.0 M3 真实宿主补测证据](evidence/v0.3.0-m3-host-retest.md)；另把稳定 `v0.3.0` 安装到维护者本机 Claude Code 与 Codex 的用户级全局环境，见[v0.3.0 全局宿主安装验证](evidence/v0.3.0-global-host-install.md)。发布稳定 `v0.4.0` 后，又按稳定里程碑约定把本机 WSL2 CLI 与两处全局技能/MCP 同步到 `0.4.0`，见[v0.4.0 全局宿主安装验证](evidence/v0.4.0-global-host-install.md)。`v0.4.1` 的[四组远端 CI run 50100471547](https://github.com/ayukyo/task-tree/actions/runs/50100471547)（`046974a`，含 `0df4f5d` 代码）与[run 50101778061](https://github.com/ayukyo/task-tree/actions/runs/50101778061)（`1a48369`）均通过，标签[Release run 50101817454](https://github.com/ayukyo/task-tree/actions/runs/50101817454)构建/冒烟成功、PyPI job skipped；维护者本机随后从该 tag 构建安装 `task-tree 0.4.1`，同步两处用户级全局 SKILL，并经 Claude Code `2.1.330` 与 Codex CLI `0.178.0-alpha.5` 各一次成功只读调用核对 `meta.version=0.4.1`，见[v0.4.1 全局宿主安装验证](evidence/v0.4.1-global-host-install.md)。M4 的其余候选（PyPI 实际上传、叶子依赖、写范围提示、宿主插件/MCPB/注册表等）只列在计划中，当前不提供。

## 建议阅读顺序

1. [README](../README.md) —— 项目是什么、核心模型、当前状态。
2. [需求文档](requirements.md) —— 为什么做、做什么、不做什么、如何算完成。
3. [架构设计草案](architecture.md) —— 由哪些部分组成、数据怎样存放、并发如何保证、接口草案。
4. [开发计划](development-plan.md) —— 先做什么后做什么、每阶段的退出标准与验证方式。
5. [开发与测试说明](development.md) —— 当前可用的环境、安装、测试、CLI/MCP/SKILL 接入、Python 用法与 CI。
6. [兼容性记录](compat.md) —— 已实际验证的宿主/平台、未验证项与维护规则。
7. [v0.1.0 真实宿主验收证据](evidence/v0.1.0-host-acceptance.md) —— 环境、叶子/认领/产出 ID、场景边界与原始记录 SHA-256 清单。
8. [v0.2.0 自举与真实宿主复测证据](evidence/v0.2.0-selfhost-and-host-retest.md) —— 两个 Codex 会话的调用、结果、Cursor 配额阻断与留档哈希。
9. [v0.3.0 分发与安装验证记录](evidence/v0.3.0-distribution-verification.md) —— 发布工作流、全新 venv 与 `uvx` 冒烟、CI、PyPI 开关状态与留档哈希。
10. [v0.3.0 M3 真实宿主补测证据](evidence/v0.3.0-m3-host-retest.md) —— Claude Code 与 DSH 各一次 M3 单会话验收、快照往返、数据库回查、边界与留档哈希。
11. [v0.3.0 全局宿主安装验证](evidence/v0.3.0-global-host-install.md) —— 稳定版本安装到维护者本机 Claude Code 与 Codex 全局 SKILL/MCP 的产物摘要、只读实测与边界。
12. [v0.4.0 发布验证记录](evidence/v0.4.0-release-verification.md) —— 树总览活动认领人增强的本地回归、wheel 摘要、标签发布结果与边界。
13. [v0.4.0 全局宿主安装验证](evidence/v0.4.0-global-host-install.md) —— 稳定 `v0.4.0` 同步到维护者本机 WSL2、Claude Code 与 Codex 的产物/技能摘要、真实只读实测与边界。
14. [v0.4.1 发布验证记录](evidence/v0.4.1-release-verification.md) —— MCP 工具安全注解校准的自动化、构建摘要、远端 CI、标签发布结果与边界。
15. [v0.4.1 全局宿主安装验证](evidence/v0.4.1-global-host-install.md) —— 从稳定标签构建安装、两处全局 SKILL 同步、Claude Code / Codex 真实只读调用（含一次失败尝试）与边界。
16. [变更记录](../CHANGELOG.md) —— 版本变更与已知限制。

直接参与实现前，请同时阅读仓库根目录的 [AGENTS.md](../AGENTS.md)（面向 AI Agent）与 [CONTRIBUTING.md](../CONTRIBUTING.md)（面向所有贡献者）。

## 文档清单

| 文件 | 状态 | 说明 |
| --- | --- | --- |
| [requirements.md](requirements.md) | 草案 v0.5；`v0.4.1` 工具注解校准已交付，其余 M4 候选待评审 | 产品定位、概念与不变量、功能/非功能需求、暂定决议、验收与当前状态。 |
| [architecture.md](architecture.md) | 实现说明 v0.4；schema v3 与 20 个 MCP 工具 | 分层、技术选型、数据模型、并发协议、搜索/归档/幂等、工具安全注解、SKILL 协议、安全与分发。 |
| [development-plan.md](development-plan.md) | 草案 v0.5；M1/M2（v0.1.0）、M3（v0.2.0）、M4 分发基线（v0.3.0）、`v0.4.0` 与 `v0.4.1` 增量已交付 | M0–M4 里程碑与退出标准、测试策略、风险、需求追踪、完成定义。 |
| [compat.md](compat.md) | 实测与未验证矩阵；含 v0.4.1 的 CI、标签发布与本机全局安装只读记录 | Cursor / Codex 的真实宿主验收、Claude Code / DSH 的 M3 单会话补测、平台与自动化协议记录、稳定版本地安装、未验证边界与维护规则。 |
| [development.md](development.md) | 随 `0.4.1` 发布版同步，含历史发布后补测接入记录 | 本地环境、测试、CLI、MCP/SKILL 接入、Python 用法、安装分发、构建与 CI。 |
| [v0.1.0-host-acceptance.md](evidence/v0.1.0-host-acceptance.md) | 已完成的验收证据摘要 | 2026-12-17 真实宿主环境与 ID 回查、证据文件哈希；不包含原始日志。 |
| [v0.2.0-selfhost-and-host-retest.md](evidence/v0.2.0-selfhost-and-host-retest.md) | 已完成的复测证据摘要 | 2026-12-17 两个 Codex 独立会话自举、Cursor 配额阻断、CI 与证据文件哈希；不包含原始日志。 |
| [v0.3.0-distribution-verification.md](evidence/v0.3.0-distribution-verification.md) | 已完成的本地与远端验证摘要 | 2026-12-17 发布工作流、132/123 自动化、干净 venv 与 `uvx` 冒烟、PyPI 未启用状态与证据哈希。 |
| [v0.3.0-m3-host-retest.md](evidence/v0.3.0-m3-host-retest.md) | 已完成的真实宿主补测摘要（有边界） | 2026-12-17 `v0.3.0` 发布后 Claude Code 与 DSH 各一次 M3 单会话验收、快照/拒绝路径、边界与原始日志哈希；不包含原始日志或凭据。 |
| [v0.3.0-global-host-install.md](evidence/v0.3.0-global-host-install.md) | 已完成的安装与只读验证摘要（有边界） | 2026-12-17 稳定 `v0.3.0` 安装到维护者本机 Claude Code 与 Codex 用户级全局 SKILL/MCP；产物/技能摘要、真实 `tree_overview` 调用、未验证项与后续稳定里程碑同步步骤。 |
| [v0.4.0-release-verification.md](evidence/v0.4.0-release-verification.md) | 已完成的本地验证与发布记录 | 2026-12-18 `v0.4.0` 的 133/124 自动化、Ruff/锁文件检查、wheel/sdist 摘要、全新 venv 冒烟与发布结果。 |
| [v0.4.0-global-host-install.md](evidence/v0.4.0-global-host-install.md) | 已完成的安装与只读验证摘要（有边界） | 2026-12-18 稳定 `v0.4.0` 同步到维护者本机 WSL2、Claude Code 与 Codex 的用户级全局 SKILL/MCP；标签构建产物摘要、技能哈希、真实只读 `tree_overview` 调用、会话与未验证项。 |
| [v0.4.1-release-verification.md](evidence/v0.4.1-release-verification.md) | 已完成的本地、远端与标签发布记录 | 2026-12-18 `v0.4.1` 的工具注解契约、133/124 自动化、Ruff/锁文件检查、工作树 wheel/sdist 摘要、远端 CI 与标签发布结果。 |
| [v0.4.1-global-host-install.md](evidence/v0.4.1-global-host-install.md) | 已完成的安装与只读验证摘要（有边界） | 2026-12-18 稳定 `v0.4.1` 从标签干净构建并安装到 WSL2，完整 SKILL 同步到 Claude Code 与 Codex 用户级目录；标签构建摘要、技能哈希、真实只读调用、Codex 首次参数错误与边界。 |
| [SKILL.md](../skills/task-tree/SKILL.md) | 生效，随工具面同步 | 面向 Agent 的任务树使用协议；`references/` 提供工具速查与恢复。 |
| [CHANGELOG.md](../CHANGELOG.md) | 随版本更新 | `0.1.0`、`0.2.0`、`0.3.0`、`0.4.0`、`0.4.1` 发布记录、开发过程与已知限制。 |

## 维护约定

- **单一真源**：概念与需求以需求文档为准；实现边界与数据模型以架构文档为准；排期与验证以开发计划为准。其他文档引用而不是整段复制，避免多处矛盾。
- **文档与行为同步**：涉及用户可见行为、工具 schema、错误码、不变量的变更，必须在同一次变更中更新对应文档与测试；工具名称/字段变更时同步更新架构、SKILL 参考与测试。
- **区分现状与规划**：未实现的能力明确标注“规划”“草案”或里程碑，不把未来命令写成当前可用。
- **状态与日期**：文档状态在草案评审通过后再升级为“已确认/生效”；更新日期使用 ISO 8601（YYYY-MM-DD）。
- **暂定决策集中管理**：开放问题与暂定结论在 [需求文档第 8 节](requirements.md#8-开放问题与暂定决议)统一维护；架构决策摘要见 [架构文档第 13 节](architecture.md#13-架构决策摘要)。
- **宿主验证**：记录写入[兼容性记录](compat.md)，不在 README 中把未验证宿主写成受支持。ADR 仅在决策需要独立记录理由时新增，优先并入现有真源。
