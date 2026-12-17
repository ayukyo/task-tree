# 文档索引

本目录保存 task-tree 的长期设计、计划与开发说明。产品与架构设计以 v0.1 草案为基线；M1 与 M2（MCP/SKILL）已作为 `v0.1.0` 交付，真实用法见[开发与测试说明](development.md)，宿主实测状态与边界见[兼容性记录](compat.md)。M3 能力仍属规划，不因已发布就视为可用。

## 建议阅读顺序

1. [README](../README.md) —— 项目是什么、核心模型、当前状态。
2. [需求文档](requirements.md) —— 为什么做、做什么、不做什么、如何算完成。
3. [架构设计草案](architecture.md) —— 由哪些部分组成、数据怎样存放、并发如何保证、接口草案。
4. [开发计划](development-plan.md) —— 先做什么后做什么、每阶段的退出标准与验证方式。
5. [开发与测试说明](development.md) —— 当前可用的环境、安装、测试、CLI/MCP/SKILL 接入、Python 用法与 CI。
6. [兼容性记录](compat.md) —— 已实际验证的宿主/平台、未验证项与维护规则。
7. [v0.1.0 真实宿主验收证据](evidence/v0.1.0-host-acceptance.md) —— 环境、叶子/认领/产出 ID、场景边界与原始记录 SHA-256 清单。
8. [变更记录](../CHANGELOG.md) —— 版本变更与已知限制。

直接参与实现前，请同时阅读仓库根目录的 [AGENTS.md](../AGENTS.md)（面向 AI Agent）与 [CONTRIBUTING.md](../CONTRIBUTING.md)（面向所有贡献者）。

## 文档清单

| 文件 | 状态 | 说明 |
| --- | --- | --- |
| [requirements.md](requirements.md) | 草案 v0.1，待评审 | 产品定位、概念与不变量、功能/非功能需求、暂定决议、MVP 验收。 |
| [architecture.md](architecture.md) | 草案 v0.1；M1 与 M2 工具面/SKILL 已同步实装 | 分层、技术选型、数据模型、并发协议、17 个 MCP 工具与返回约定、SKILL 协议、安全与分发。 |
| [development-plan.md](development-plan.md) | 草案 v0.1；M1/M2 已交付，M3 待开始 | M0–M4 里程碑与退出标准、测试策略、风险、需求追踪、完成定义。 |
| [development.md](development.md) | 生效，随 `0.1.0` 同步 | 本地环境、测试、CLI、MCP/SKILL 接入、Python 用法、构建与 CI。 |
| [compat.md](compat.md) | 随实测更新，`v0.1.0` 验收已记录 | 协议客户端与平台验证结果、宿主验证矩阵与覆盖边界、维护规则。 |
| [v0.1.0-host-acceptance.md](evidence/v0.1.0-host-acceptance.md) | 已完成的验收证据摘要 | 2026-12-17 真实宿主环境与 ID 回查、证据文件哈希；不包含原始日志。 |
| [SKILL.md](../skills/task-tree/SKILL.md) | 生效，随工具面同步 | 面向 Agent 的任务树使用协议；`references/` 提供工具速查与恢复。 |
| [CHANGELOG.md](../CHANGELOG.md) | 随版本更新 | `0.1.0` 的新增、变更与已知限制。 |

## 维护约定

- **单一真源**：概念与需求以需求文档为准；实现边界与数据模型以架构文档为准；排期与验证以开发计划为准。其他文档引用而不是整段复制，避免多处矛盾。
- **文档与行为同步**：涉及用户可见行为、工具 schema、错误码、不变量的变更，必须在同一次变更中更新对应文档与测试；工具名称/字段变更时同步更新架构、SKILL 参考与测试。
- **区分现状与规划**：未实现的能力明确标注“规划”“草案”或里程碑，不把未来命令写成当前可用。
- **状态与日期**：文档状态在草案评审通过后再升级为“已确认/生效”；更新日期使用 ISO 8601（YYYY-MM-DD）。
- **暂定决策集中管理**：开放问题与暂定结论在 [需求文档第 8 节](requirements.md#8-开放问题与暂定决议)统一维护；架构决策摘要见 [架构文档第 13 节](architecture.md#13-架构决策摘要)。
- **宿主验证**：记录写入[兼容性记录](compat.md)，不在 README 中把未验证宿主写成受支持。ADR 仅在决策需要独立记录理由时新增，优先并入现有真源。
