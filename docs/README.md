# 文档索引

> 语言 / Language：**简体中文** | [English README](../README.md)

本目录保存贡献者指南与按版本归档的发布验证记录。当前稳定版是 **`v0.75.0`**（2027-01-02）：**叶子队列最新创建优先排序**。只读 `TaskTree.leaf_list`、CLI `leaves --sort` 与 MCP `leaf_list` 的 `sort` 新增 `created_desc`：先按既有条件 AND 筛选，再把匹配叶按其自身存储的 `created_at` 降序排列，最新创建的叶先；相等创建时间保持稳定创建正序而非反转并列，不按 `updated_at`、完成时间或子树活动代替。默认 `created` 仍按创建顺序从旧到新，其他排序、筛选、字段、匹配集计数、分页与投影不变。排序值绑定续页游标；它不改写任何时间、认领租约或写路径，仍只读、**29 个 MCP 工具**、schema v3，无新表、迁移、事件或写入。 当前 MCP 工具面为 29 个。 实现经历见 [CHANGELOG](../CHANGELOG.md)。

## 建议阅读顺序

1. [中文 README](../README.zh-CN.md) / [English README](../README.md) —— 项目是什么、核心模型、快速开始与第一次协作。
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
16. [v0.5.0 发布验证记录](evidence/v0.5.0-release-verification.md) —— 叶子工作队列的本地回归、标签构建摘要、远端 CI/Release、本机 Claude Code 与 Codex 同步及真实只读 `tree_overview`/`leaf_list` 调用和边界。
17. [v0.5.0 贡献者文档契约维护记录](evidence/v0.5.0-contributor-docs-contract.md) —— 发布后维护视角：AGENTS/入口文档状态与版本/工具数契约测试、TDD 红绿、跨平台验证与一次 Windows 瞬时并发测试失败的重跑记录；不改变运行时。
18. [v0.6.0 发布验证记录](evidence/v0.6.0-release-verification.md) —— 只读 `doctor` 的本地回归、构建冒烟、远端 CI/Release 与本机 Claude Code 与 Codex 同步验证。
19. [v0.7.0 发布验证记录](evidence/v0.7.0-release-verification.md) —— 终端 `leaves` 工作队列的自动化、构建冒烟、远端 CI/Release、标签安装与 Claude Code/Codex 同步验证及文档缺口。
20. [v0.7.1 发布验证记录](evidence/v0.7.1-release-verification.md) —— 宿主可见技能文档补齐、防回归测试、补丁发布与 Claude Code/Codex 真实只读复测。
21. [v0.8.0 发布验证记录](evidence/v0.8.0-release-verification.md) —— 终端只读树总览 `overview` 的自动化、标签构建与安装、远端 CI/Release，以及本机 Claude Code/Codex 技能同步与真实只读验证。
22. [v0.9.0 发布验证记录](evidence/v0.9.0-release-verification.md) —— 终端只读知识检索 `search` 的自动化、标签构建与安装、远端 CI/Release，以及本机 Claude Code/Codex 技能同步与真实只读验证。
23. [v0.9.1 发布验证记录](evidence/v0.9.1-release-verification.md) —— 技能参考成功响应示例版本漂移的测试先行、修复、标签构建与安装、远端 CI/Release，以及本机 Claude Code/Codex 技能同步与示例读取验证。
24. [v0.10.0 发布验证记录](evidence/v0.10.0-release-verification.md) —— 终端只读 `show` 的测试先行、本地回归、标签构建与安装、远端 CI/Release，以及本机 Claude Code/Codex 技能同步与只读节点上下文验证。
25. [v0.11.0 发布验证记录](evidence/v0.11.0-release-verification.md) —— 终端只读 `doc` 的测试先行、本地回归、标签构建与安装、远端 CI/Release，以及本机 Claude Code/Codex 技能同步与只读文档正文验证。
26. [v0.12.0 发布验证记录](evidence/v0.12.0-release-verification.md) —— 终端只读 `revisions` 的测试先行、本地回归、标签构建与安装、远端 CI/Release，以及本机 Claude Code/Codex 技能同步与只读验证。
27. [v0.12.0 共享主干摘要维护记录](evidence/v0.12.0-trunk-summary-refresh.md) —— 发布后维护视角：发现真实任务树主干摘要停留在 `v0.3.0`，通过显式 CAS 保留历史地更新，并用只读正文/历史/旧修订回查及文档契约测试固化约定；不改运行时或版本。
28. [v0.13.0 发布验证记录](evidence/v0.13.0-release-verification.md) —— 搜索类型分面的测试先行、本地与远端回归、标签构建与安装、CI/Release，以及本机 Claude Code/Codex 同步与只读验证。
29. [v0.14.0 发布验证记录](evidence/v0.14.0-release-verification.md) —— 终端工作队列多状态筛选的测试先行、本地回归、标签构建与安装、CI/Release，以及本机 Claude Code/Codex 同步与只读验证。
30. [v0.15.0 发布验证记录](evidence/v0.15.0-release-verification.md) —— 终端只读审计时间线的测试先行、本地回归、标签构建与安装、CI/Release，以及本机 Claude Code/Codex 同步与只读验证。
31. [v0.16.0 发布验证记录](evidence/v0.16.0-release-verification.md) —— 历史审计多值筛选的测试先行、本地回归、标签构建与安装、CI/Release，以及本机 Claude Code/Codex 同步与只读验证。
32. [v0.16.1 文档校准记录](evidence/v0.16.1-doc-truth-verification.md) —— 当前文档校准到 `v0.16.0` 实现、事件历史载荷读取边界澄清、入口重复清理与文档契约先红后绿；不改运行时行为。
33. [v0.16.2 发布验证记录](evidence/v0.16.2-release-verification.md) —— 包元数据契约测试先红后绿、标签产物、CI/Release、隔离安装与双宿主只读验证。
34. [v0.18.0 发布验证记录](evidence/v0.18.0-release-verification.md) —— 分支范围搜索的测试先行、本地回归、标签产物、CI/Release 与宿主同步验证。
35. [v0.19.0 发布验证记录](evidence/v0.19.0-release-verification.md) —— 审计历史实体过滤的测试先行、本地回归、标签产物、CI/Release 与宿主同步验证。
36. [v0.19.1 发布验证记录](evidence/v0.19.1-release-verification.md) —— 常驻技能瘦身的契约先红后绿、本地回归、标签产物、CI/Release 与宿主同步验证。
37. [v0.20.0 发布验证记录](evidence/v0.20.0-release-verification.md) —— 只读审计时间窗的测试先行、本地回归、标签产物、CI/Release 与宿主同步验证。
38. [v0.21.0 发布验证记录](evidence/v0.21.0-release-verification.md) —— 增量审计续读的测试先行、本地回归、标签产物、CI/Release 与宿主同步验证。
39. [v0.22.0 发布验证记录](evidence/v0.22.0-release-verification.md) —— 审计正序回放的测试先行、本地回归、标签产物、CI/Release 与宿主同步验证。
40. [v0.23.0 发布验证记录](evidence/v0.23.0-release-verification.md) —— 审计过滤回执的测试先行、双向边界预留与回显、本地回归、标签产物、CI/Release 与宿主同步验证。
41. [v0.24.0 发布验证记录](evidence/v0.24.0-release-verification.md) —— 终端分页续读指引的测试先行、本地回归、标签产物、CI/Release 与宿主同步验证。
42. [v0.25.0 发布验证记录](evidence/v0.25.0-release-verification.md) —— 终端领域错误提示的 CLI 契约、自由标签边界、本地回归、标签产物、CI/Release 与宿主同步验证。
43. [v0.26.0 发布验证记录](evidence/v0.26.0-release-verification.md) —— 文档修订正序回放与有界续读的契约测试、本地回归、标签产物、CI/Release、宿主同步与真实任务树回填。
44. [v0.27.1 发布验证记录](evidence/v0.27.1-release-verification.md) —— MCP 修订目录工具面、安装冒烟清单漏项的失败记录与修复、契约回归、补丁分发和宿主验证。
45. [v0.28.0 发布验证记录](evidence/v0.28.0-release-verification.md) —— MCP 审计时间线工具面与脱敏契约的测试、回归、发布产物、安装与宿主边界、真实树回填。
46. [v0.29.0 发布验证记录](evidence/v0.29.0-release-verification.md) —— 分支焦点与有界子树的初步交付、标签产物与发布过程；实测深度零与游标绑定未兑现，详见后续更正。
47. [v0.29.1 发布验证记录](evidence/v0.29.1-release-verification.md) —— 深度零、帮助文字与焦点绑定游标的契约修复、失败复现、回归、补丁产物、CI/Release、安装与真实树回填。
48. [v0.30.0 发布验证记录](evidence/v0.30.0-release-verification.md) —— 叶子工作队列、检索与节点分节的查询范围绑定游标；领域/CLI/真实 MCP 回归、分发、安装、宿主与真实树回填。
49. [v0.31.0 发布验证记录](evidence/v0.31.0-release-verification.md) —— 树总览续页上下文绑定；领域先红后绿、CLI/MCP 回归、分发、安装、宿主与真实树回填。
50. [v0.32.0 发布验证记录](evidence/v0.32.0-release-verification.md) —— 按不可变修订 UUID 直接读取历史正文；领域、CLI、MCP 回归、分发、安装、宿主与真实树回填。
51. [v0.33.0 发布验证记录](evidence/v0.33.0-release-verification.md) —— 节点读取返回祖先路径；领域、CLI、MCP 与技能回归、分发、安装与真实树回填。
52. [v0.34.0 发布验证记录](evidence/v0.34.0-release-verification.md) —— 祖先路径返回当前摘要文档元数据指针；领域、CLI、MCP、发布安装与真实树回填。
53. [v0.35.0 发布验证记录](evidence/v0.35.0-release-verification.md) —— 文档修订只读文本差异；领域先红后绿、CLI/MCP 回归、分发安装、宿主与真实树回填。
54. [v0.36.0 发布验证记录](evidence/v0.36.0-release-verification.md) —— 完整产出与沉淀按 ID 直读；领域/CLI 先红后绿、MCP 回归、分发安装、宿主与真实树回填。
55. [v0.37.0 发布验证记录](evidence/v0.37.0-release-verification.md) —— 文档正文有界行窗口；领域/CLI 先红后绿、MCP 回归、分发安装、宿主边界与真实树回填。
56. [v0.38.0 发布验证记录](evidence/v0.38.0-release-verification.md) —— 文档修订有界行定位；领域/CLI 先红后绿、MCP 回归、分发安装、宿主边界与真实树回填。
57. [v0.39.0 发布验证记录](evidence/v0.39.0-release-verification.md) —— 文档定位的邻接上下文预览；领域/CLI/技能先红后绿、MCP 回归、分发安装、宿主边界与真实树回填。
58. [v0.40.0 发布验证记录](evidence/v0.40.0-release-verification.md) —— 只读有界 Markdown ATX 文档大纲；领域/CLI/技能先红后绿、MCP 与全量回归、分发安装、宿主边界与真实树回填。
59. [v0.41.0 发布验证记录](evidence/v0.41.0-release-verification.md) —— 文档大纲补齐单行 Setext 标题；领域/CLI 回归、MCP 与全量回归、分发安装、宿主边界与真实树回填。
60. [v0.42.0 发布验证记录](evidence/v0.42.0-release-verification.md) —— 只读文档大纲返回章节闭区间末行；领域/CLI/MCP、全量回归、分发安装、宿主边界与真实树回填。
61. [v0.43.0 发布验证记录](evidence/v0.43.0-release-verification.md) —— 只读文档大纲按标题级别范围筛选；领域/CLI/MCP、全量回归、分发安装、宿主边界与真实树回填。
62. [v0.44.0 发布验证记录](evidence/v0.44.0-release-verification.md) —— 终态叶子完成时间读模型；领域/CLI/MCP、全量回归、分发安装、宿主边界与真实树回填。
63. [v0.45.0 发布验证记录](evidence/v0.45.0-release-verification.md) —— 文档大纲父标题行号导航；领域/CLI/MCP、全量回归、分发安装、宿主边界与真实树回填。
64. [v0.46.0 发布验证记录](evidence/v0.46.0-release-verification.md) —— 树总览同级近期活动排序；领域/CLI/MCP、全量回归、分发安装、宿主边界与真实树回填。
65. [v0.47.0 发布验证记录](evidence/v0.47.0-release-verification.md) —— 叶子工作队列按叶自身最近更新排序；领域/CLI/MCP、全量回归、分发安装、宿主边界与真实树回填。
66. [v0.48.0 发布验证记录](evidence/v0.48.0-release-verification.md) —— 叶子工作队列按最近终态完成时间排序；领域/CLI/MCP、全量回归、分发安装、宿主边界与真实树回填。
67. [v0.49.0 发布验证记录](evidence/v0.49.0-release-verification.md) —— 树总览节点级整棵可见子树进度汇总；领域/CLI/MCP、全量回归、分发安装、宿主边界与真实树回填。
68. [v0.50.0 发布验证记录](evidence/v0.50.0-release-verification.md) —— 树总览按整棵可见子树叶状态筛选；领域/CLI/MCP、全量回归、分发安装、宿主边界与真实树回填。
69. [v0.51.0 发布验证记录](evidence/v0.51.0-release-verification.md) —— 叶子工作队列直接父分支标题；领域/CLI/MCP、全量回归、分发安装、宿主边界与真实树回填。
70. [v0.52.0 发布验证记录](evidence/v0.52.0-release-verification.md) —— 树总览顶层整棵范围叶状态汇总；领域/CLI/MCP、全量回归、分发安装、宿主边界与真实树回填。
71. [v0.53.0 发布验证记录](evidence/v0.53.0-release-verification.md) —— 叶子工作队列标题片段筛选；领域/CLI/MCP、全量回归、分发安装、宿主边界与真实树回填。
72. [v0.54.0 发布验证记录](evidence/v0.54.0-release-verification.md) —— 叶子工作队列无有效认领筛选；领域/CLI/MCP、全量回归、分发安装、宿主边界与真实树回填。
73. [v0.55.0 发布验证记录](evidence/v0.55.0-release-verification.md) —— 叶子工作队列规范化标题升序排序；领域/CLI/MCP、全量回归、分发安装、宿主边界与真实树回填。
74. [v0.56.0 发布验证记录](evidence/v0.56.0-release-verification.md) —— 叶子工作队列最早更新优先排序；领域/CLI/MCP、全量回归、分发安装、宿主边界、真实树回填与后续有效认领边界回归。
75. [v0.57.0 发布验证记录](evidence/v0.57.0-release-verification.md) —— 叶子工作队列更新时间窗筛选；领域/CLI/MCP、全量回归、分发安装、宿主边界与真实树回填。
76. [v0.70.0 发布验证记录](evidence/v0.70.0-release-verification.md)：按直接父分支当前标题连续片段筛选叶子的契约、作者验证、独立复核与分发证据。
77. [v0.75.0 发布验证记录](evidence/v0.75.0-release-verification.md) —— 叶子队列按存储创建时间倒序且保留并列的创建正序；跨入口回归、复核与发布记录。
78. [v0.74.0 发布验证记录](evidence/v0.74.0-release-verification.md) —— 叶子队列按存储创建时间半开窗筛选；跨入口回归、独立复核、三平台发布与真实树回填。
79. [v0.73.1 发布验证记录](evidence/v0.73.1-release-verification.md) —— CLI `leaves --include-ancestor-path` 帮助说明与当前 JSON 数组人读行一致；真实 `--help` 回归、独立复核、分发与真实树回填。
80. [v0.73.0 发布验证记录](evidence/v0.73.0-release-verification.md) —— CLI 人读 `path:` 改为 UTF-8 JSON 字符串数组，覆盖含斜杠、引号与反斜杠标题的边界；领域、JSON、MCP 与只读性不变。
81. [v0.72.0 发布验证记录](evidence/v0.72.0-release-verification.md) —— 叶子工作队列当前页祖先分支路径投影 `include_ancestor_path`；领域/CLI/MCP、严格布尔值、分页切换、只读性、发布安装、宿主边界与真实树回填。
82. [v0.71.0 发布验证记录](evidence/v0.71.0-release-verification.md) —— 叶子工作队列返回节点存储创建时间 `created_at`；领域/CLI/MCP、生命周期、只读性、发布安装、宿主边界与真实树回填。
83. [v0.69.0 发布验证记录](evidence/v0.69.0-release-verification.md) —— 叶子工作队列按直接父分支当前标题折叠值分组稳定排序；领域/CLI/MCP、全量回归、分发安装、宿主边界与真实树回填。
84. [v0.68.0 发布验证记录](evidence/v0.68.0-release-verification.md) —— 叶子工作队列当前有效认领筛选；领域/CLI/MCP、全量回归、分发安装、宿主边界与真实树回填。
85. [v0.67.0 发布验证记录](evidence/v0.67.0-release-verification.md) —— 叶子工作队列按当前有效认领最早到期优先排序；领域/CLI/MCP、全量回归、分发安装、宿主边界与真实树回填。
86. [v0.66.0 发布验证记录](evidence/v0.66.0-release-verification.md) —— 按当前有效认领租约到期上界筛选；领域/CLI/MCP、全量回归、分发安装、宿主边界与真实树回填。
87. [v0.65.0 发布验证记录](evidence/v0.65.0-release-verification.md) —— 叶子工作队列最早完成优先排序；领域/CLI/MCP、全量回归、分发安装、宿主边界与真实树回填。
88. [v0.64.0 发布验证记录](evidence/v0.64.0-release-verification.md)
89. [v0.63.0 发布验证记录](evidence/v0.63.0-release-verification.md) —— 叶子工作队列匹配集五态状态分面计数；领域/CLI/MCP、边界回归、全量回归、分发安装、宿主边界与真实树回填。
90. [v0.62.0 发布验证记录](evidence/v0.62.0-release-verification.md) —— 叶子工作队列当前可认领筛选；领域/CLI/MCP、全量回归、分发安装、宿主边界与真实树回填。
91. [v0.61.0 发布验证记录](evidence/v0.61.0-release-verification.md) —— 叶子工作队列按需返回原样存储的 brief 与完成标准；领域/CLI/MCP、全量回归、分发安装、宿主边界与真实树回填。
92. [v0.60.0 发布验证记录](evidence/v0.60.0-release-verification.md) —— 终端节点上下文可选显示节点自身更新时间；领域/CLI、全量回归、分发安装、宿主边界与真实树回填。
93. [v0.59.0 发布验证记录](evidence/v0.59.0-release-verification.md) —— 终端树总览可选显示最近活动时间；领域/CLI、全量回归、分发安装、宿主边界与真实树回填。
94. [v0.58.0 发布验证记录](evidence/v0.58.0-release-verification.md) —— 终端工作队列人读显示更新时间；领域/CLI、全量回归、分发安装、宿主边界与真实树回填。
95. [变更记录](../CHANGELOG.md) —— 版本变更与已知限制。

直接参与实现前，请同时阅读仓库根目录的 [AGENTS.md](../AGENTS.md)（面向 AI Agent）与 [CONTRIBUTING.md](../CONTRIBUTING.md)（面向所有贡献者）。

## 文档清单

| 文件 | 状态 | 说明 |
| --- | --- | --- |
| [requirements.md](requirements.md) | 草案 v0.9；`v0.7.0` 至 `v0.35.0` 的读写增强、审计筛选、导航、修订比较等增量、`v0.36.0` 完整产出/沉淀直读、`v0.37.0` 文档正文有界窗口、`v0.38.0` 文档修订有界行定位、`v0.39.0` 文档定位邻接上下文预览、`v0.40.0` 有界只读文档大纲、`v0.41.0` 单行 Setext 补全、`v0.42.0` 大纲章节闭区间末行、`v0.43.0` 大纲标题级别筛选、`v0.44.0` 终态叶子完成时间读模型及 `v0.45.0` 文档大纲父标题导航及 `v0.46.0` 树总览同级近期活动排序、`v0.47.0` 叶子工作队列最近更新排序及 `v0.48.0` 叶子工作队列最近完成排序及 `v0.49.0` 树总览节点级子树进度汇总、`v0.50.0` 树总览按叶状态筛选可见子树、`v0.51.0` 工作队列直接父分支标题及 `v0.52.0` 树总览顶层范围叶状态汇总、`v0.53.0` 工作队列标题片段筛选、`v0.54.0` 工作队列无有效认领筛选、`v0.55.0` 工作队列规范化标题升序排序、`v0.56.0` 工作队列最早更新优先排序、`v0.57.0` 工作队列更新时间窗筛选、`v0.58.0` 终端工作队列人读更新时间、`v0.59.0` 终端树总览可选活动时间行、`v0.60.0` 终端节点上下文可选自身更新时间行、`v0.61.0` 叶子工作队列按需返回存储详情、`v0.62.0` 工作队列当前可认领筛选、`v0.63.0` 工作队列匹配集五态计数、`v0.64.0` 叶子工作队列终态完成时间窗筛选、`v0.65.0` 叶子工作队列最早完成优先排序、`v0.66.0` 工作队列按当前有效认领租约到期上界筛选、`v0.67.0` 工作队列按当前有效认领最早到期优先排序、`v0.68.0` 工作队列当前有效认领筛选、`v0.69.0` 叶子工作队列按直接父分支当前标题折叠值分组排序已实装、`v0.70.0` 叶子工作队列按直接父分支当前标题连续片段筛选已实装、`v0.71.0` 叶子工作队列条目返回节点存储创建时间已实装、`v0.72.0` 叶子工作队列当前页投影祖先分支路径已实装、`v0.73.0` 终端祖先路径人读改为 JSON 字符串数组已实装、`v0.74.0` 叶子工作队列创建时间半开窗筛选已实装、`v0.75.0` 叶子工作队列最新创建优先稳定排序已实装，其余 M4 候选待评审 | 产品定位、概念与不变量、功能/非功能需求、暂定决议、验收与当前状态。 |
| [architecture.md](architecture.md) | 实现说明 v0.9；当前 `v0.75.0`，schema v3 与 29 个 MCP 工具 | 分层、技术选型、数据模型、并发协议、搜索范围、归档与幂等、工作队列筛选排序与更新时间窗、终态完成时间窗、最早完成优先排序、租约到期上界筛选、租约最早到期优先排序、可选存储详情投影、树总览汇总与状态筛选、工具安全注解、只读诊断、终端视图、审计时间线、修订比较、记录直读、正文窗口与定位、文档大纲、SKILL 协议、安全与分发。 |
| [development-plan.md](development-plan.md) | 草案 v1.0；M1/M2（v0.1.0）、M3（v0.2.0）、M4 分发基线（v0.3.0）、`v0.4.x` 至 `v0.75.0` 增量已交付 | M0–M4 里程碑与退出标准、测试策略、风险、需求追踪、完成定义。 |
| [compat.md](compat.md) | 实测与未验证矩阵；含若干历史版本与 v0.20.0–v0.75.0 的发布和本机只读验证记录 | Cursor / Codex 的真实宿主验收、Claude Code / DSH 的补测、平台与自动化协议记录、稳定版本地安装、未验证边界与维护规则。 |
| [development.md](development.md) | 与当前 `v0.75.0` 实现及实测同步 | 本地环境、测试、CLI、MCP/SKILL 接入、Python 用法、安装分发、构建与 CI。 |
| [v0.1.0-host-acceptance.md](evidence/v0.1.0-host-acceptance.md) | 已完成的验收证据摘要 | 2026-12-17 真实宿主环境与 ID 回查、证据文件哈希；不包含原始日志。 |
| [v0.2.0-selfhost-and-host-retest.md](evidence/v0.2.0-selfhost-and-host-retest.md) | 已完成的复测证据摘要 | 2026-12-17 两个 Codex 独立会话自举、Cursor 配额阻断、CI 与证据文件哈希；不包含原始日志。 |
| [v0.3.0-distribution-verification.md](evidence/v0.3.0-distribution-verification.md) | 已完成的本地与远端验证摘要 | 2026-12-17 发布工作流、132/123 自动化、干净 venv 与 `uvx` 冒烟、PyPI 未启用状态与证据哈希。 |
| [v0.3.0-m3-host-retest.md](evidence/v0.3.0-m3-host-retest.md) | 已完成的真实宿主补测摘要（有边界） | 2026-12-17 `v0.3.0` 发布后 Claude Code 与 DSH 各一次 M3 单会话验收、快照/拒绝路径、边界与原始日志哈希；不包含原始日志或凭据。 |
| [v0.3.0-global-host-install.md](evidence/v0.3.0-global-host-install.md) | 已完成的安装与只读验证摘要（有边界） | 2026-12-17 稳定 `v0.3.0` 安装到维护者本机 Claude Code 与 Codex 用户级全局 SKILL/MCP；产物/技能摘要、真实 `tree_overview` 调用、未验证项与后续稳定里程碑同步步骤。 |
| [v0.4.0-release-verification.md](evidence/v0.4.0-release-verification.md) | 已完成的本地验证与发布记录 | 2026-12-18 `v0.4.0` 的 133/124 自动化、Ruff/锁文件检查、wheel/sdist 摘要、全新 venv 冒烟与发布结果。 |
| [v0.4.0-global-host-install.md](evidence/v0.4.0-global-host-install.md) | 已完成的安装与只读验证摘要（有边界） | 2026-12-18 稳定 `v0.4.0` 同步到维护者本机 WSL2、Claude Code 与 Codex 的用户级全局 SKILL/MCP；标签构建产物摘要、技能哈希、真实只读 `tree_overview` 调用、会话与未验证项。 |
| [v0.4.1-release-verification.md](evidence/v0.4.1-release-verification.md) | 已完成的本地、远端与标签发布记录 | 2026-12-18 `v0.4.1` 的工具注解契约、133/124 自动化、Ruff/锁文件检查、工作树 wheel/sdist 摘要、远端 CI 与标签发布结果。 |
| [v0.4.1-global-host-install.md](evidence/v0.4.1-global-host-install.md) | 已完成的安装与只读验证摘要（有边界） | 2026-12-18 稳定 `v0.4.1` 从标签干净构建并安装到 WSL2，完整 SKILL 同步到 Claude Code 与 Codex 用户级目录；标签构建摘要、技能哈希、真实只读调用、Codex 首次参数错误与边界。 |
| [v0.5.0-release-verification.md](evidence/v0.5.0-release-verification.md) | 已完成的本地、远端、标签发布与宿主同步验证摘要（有边界） | 2026-12-18 `v0.5.0` 叶子工作队列的自动化、标签构建产物、远端 CI/Release，以及从标签同步到本机 Claude Code/Codex 后真实只读 `tree_overview`/`leaf_list` 调用与边界。 |
| [v0.5.0-contributor-docs-contract.md](evidence/v0.5.0-contributor-docs-contract.md) | 已完成的发布后文档与契约测试维护记录 | 2026-12-18 修复 AGENTS 入口仍写旧稳定版/旧工具数的问题；新增文档契约测试与贡献约定，记录 139/129 回归、首次并发测试瞬时失败及重跑、CI 与“无新版本/无需重装”边界。 |
| [v0.6.0-release-verification.md](evidence/v0.6.0-release-verification.md) | 发布与只读宿主验证记录 | 2026-12-18 `v0.6.0` 只读 `doctor` 的自动化、标签构建、CI/Release、本机 Claude Code/Codex 同步与真实诊断/只读 MCP 验证；不承诺自动触发或写路径验收。 |
| [v0.7.0-release-verification.md](evidence/v0.7.0-release-verification.md) | 本地、发布与宿主同步验证记录 | 2026-12-18 `v0.7.0` 终端 `leaves` 工作队列的命令契约、自动化、标签构建、CI/Release、本机 Claude Code/Codex 同步与只读验证；不承诺自动触发或写路径验收。 |
| [v0.7.1-release-verification.md](evidence/v0.7.1-release-verification.md) | 本地、发布与宿主同步验证记录 | 2026-12-18 `v0.7.1` 补齐宿主可见技能文档、防回归测试、标签构建、CI/Release、全局安装与 Claude Code/Codex 只读复测；不扩大运行时或宿主支持范围。 |
| [v0.8.0-release-verification.md](evidence/v0.8.0-release-verification.md) | 本地、发布与宿主同步验证记录 | 2026-12-18 `v0.8.0` 终端只读树总览 `overview` 的自动化、标签构建、CI/Release、本机 Claude Code/Codex 同步与真实只读验证；不扩大宿主支持范围。 |
| [v0.9.0-release-verification.md](evidence/v0.9.0-release-verification.md) | 本地、发布与宿主同步验证记录 | 2026-12-18 `v0.9.0` 终端只读知识检索 `search` 的自动化、标签构建、CI/Release、本机 Claude Code/Codex 同步与真实只读验证；不扩大宿主支持范围。 |
| [v0.9.1-release-verification.md](evidence/v0.9.1-release-verification.md) | 本地、发布与宿主同步验证记录 | 2026-12-18 `v0.9.1` 技能参考成功响应示例版本漂移的测试先行、标签构建、CI/Release、本机 Claude Code/Codex 同步与示例读取验证；不扩大运行时或宿主支持范围。 |
| [v0.10.0-release-verification.md](evidence/v0.10.0-release-verification.md) | 本地、发布与宿主同步验证记录 | 2026-12-18 `v0.10.0` 终端只读节点上下文 `show` 的测试先行、本地回归、标签构建、CI/Release、本机 Claude Code/Codex 同步与真实只读验证；不扩大宿主支持范围。 |
| [v0.11.0-release-verification.md](evidence/v0.11.0-release-verification.md) | 本地、发布与宿主同步验证记录 | 2026-12-18 `v0.11.0` 终端只读文档正文 `doc` 的测试先行、本地回归、标签构建、CI/Release、本机 Claude Code/Codex 同步与真实只读验证；不扩大宿主支持范围。 |
| [SKILL.md](../skills/task-tree/SKILL.md) | 生效，随工具面同步 | 面向 Agent 的任务树使用协议；`references/` 提供工具速查与恢复。 |
| [v0.12.0-release-verification.md](evidence/v0.12.0-release-verification.md) | 本地、发布与宿主同步验证记录 | 2026-12-18 `v0.12.0` 终端只读修订目录 `revisions` 的测试先行、本地回归、标签构建、CI/Release、本机 Claude Code/Codex 同步与真实只读验证；不扩大宿主支持范围。 |
| [v0.12.0-trunk-summary-refresh.md](evidence/v0.12.0-trunk-summary-refresh.md) | 已完成的发布后知识维护与契约记录 | 2026-12-18 真实任务树主干摘要从 `v0.3.0` 旧基线更新为 `v0.12.0`；记录 CAS 修订 3→4、旧修订保留、只读回查、文档契约红绿与“不改运行时/无需重装”边界。 |
| [v0.13.0-release-verification.md](evidence/v0.13.0-release-verification.md) | 本地、发布、宿主同步与发布后主干维护记录 | 2026-12-18 `v0.13.0` 搜索类型分面的测试先行、领域/CLI/MCP 回归、标签构建、CI/Release、本机 Claude Code/Codex 同步与真实只读验证；并记录发布后用 CAS 把共享主干摘要 r4→r5 的保留历史刷新与只读回查；不扩大宿主支持范围。 |
| [v0.14.0-release-verification.md](evidence/v0.14.0-release-verification.md) | 本地、发布与宿主同步验证记录 | 2026-12-18 `v0.14.0` 终端工作队列多状态筛选的测试先行、本地回归、标签构建、CI/Release、本机 Claude Code/Codex 同步与真实只读验证；不扩大宿主支持范围。 |
| [v0.16.0-release-verification.md](evidence/v0.16.0-release-verification.md) | 本地、发布与宿主同步验证记录 | 2026-12-18 `v0.16.0` 历史审计多值筛选的测试先行、本地回归、标签构建、CI/Release、本机 Claude Code/Codex 同步与只读验证；不扩大宿主支持边界。 |
| [v0.15.0-release-verification.md](evidence/v0.15.0-release-verification.md) | 本地、发布与宿主同步验证记录 | 2026-12-18 `v0.15.0` 终端只读审计时间线 `history` 的测试先行、本地回归、标签构建、CI/Release、本机 Claude Code/Codex 同步与只读验证；不扩大宿主支持边界。 |
| [v0.16.1-doc-truth-verification.md](evidence/v0.16.1-doc-truth-verification.md) | 文档校准与契约测试记录 | 2026-12-18 `v0.16.1` 对齐当前文档和安装标签、澄清事件历史 SQL 读取与响应脱敏边界、清理重复说明、先红后绿的回归与双宿主只读验证；不改运行时行为。 |
| [v0.16.1-bilingual-readme.md](evidence/v0.16.1-bilingual-readme.md) | 已完成的文档与契约测试维护记录 | 2026-12-18 将长首页拆为等价的中英文入门入口，校准文档导航与版本/工具数契约；记录 244/243 自动化与边界，不改运行时或版本。 |
| [v0.16.1-contributor-env-guard.md](evidence/v0.16.1-contributor-env-guard.md) | 已完成的贡献者环境护栏记录 | 2026-12-18 修正测试计数漂移，并把 Windows 与 WSL 共享工作树时隔离 `.venv` 的经验写进入口与契约测试；不改运行时、版本或宿主安装。 |
| [v0.16.1-three-system-matrix.md](evidence/v0.16.1-three-system-matrix.md) | 已完成的 CI 与发布工程验证记录 | 2026-12-18 把测试与发布构建矩阵扩展为 Linux、macOS、Windows，记录真实 runner、安装冒烟与仅从 Linux 规范产物发布的边界；不改运行时、版本或 PyPI 开关。 |
| [v0.16.2-release-verification.md](evidence/v0.16.2-release-verification.md) | 本地、发布与宿主同步验证记录 | 2026-12-19 `v0.16.2` 按 PEP 639 发布 SPDX 许可证元数据的测试先行、本地回归、标签构建、CI/Release、本机 Claude Code/Codex 同步与只读验证；不扩大运行时或宿主支持边界。 |
| [v0.18.0-release-verification.md](evidence/v0.18.0-release-verification.md) | 本地、发布与宿主同步验证记录 | 2026-12-19 `v0.18.0` 分支范围搜索的测试先行、本地回归、标签产物、CI/Release 与宿主同步验证。 |
| [v0.19.0-release-verification.md](evidence/v0.19.0-release-verification.md) | 本地、发布与宿主同步验证记录 | 2026-12-19 `v0.19.0` 审计历史实体过滤的测试先行、本地回归、标签产物、CI/Release 与宿主同步验证。 |
| [v0.19.1-release-verification.md](evidence/v0.19.1-release-verification.md) | 测试与发布验证记录 | 2026-12-19 `v0.19.1` 常驻技能瘦身的契约先红后绿、本地回归、标签产物、CI/Release 与宿主同步验证。 |
| [v0.20.0-release-verification.md](evidence/v0.20.0-release-verification.md) | 本地、发布与宿主同步验证记录 | 2026-12-19 `v0.20.0` 只读审计时间窗的契约先红后绿、回归、标签产物、CI/Release、宿主同步与真实树回填。 |
| [v0.21.0-release-verification.md](evidence/v0.21.0-release-verification.md) | 本地、发布、宿主与真实树回填记录 | 2026-12-19 `v0.21.0` 增量审计续读的契约先红后绿、本地回归、标签构建、CI/Release、安装与宿主只读验证，以及稳定版公开门面回填、主干保鲜和叶子完成回读。 |
| [v0.22.0-release-verification.md](evidence/v0.22.0-release-verification.md) | 本地、发布、宿主与真实树回填记录 | 2026-12-19 `v0.22.0` 审计正序回放的契约先红后绿、本地回归、标签构建、CI/Release、安装与宿主只读验证，以及稳定版公开门面回填、主干保鲜和叶子完成回读。 |
| [v0.23.0-release-verification.md](evidence/v0.23.0-release-verification.md) | 本地、发布、宿主与真实树回填记录 | 2026-12-20 `v0.23.0` 审计过滤回执的先红后绿、双向分页边界与空页回执测试、本地回归、标签构建、CI/Release 和宿主只读验证。 |
| [v0.24.0-release-verification.md](evidence/v0.24.0-release-verification.md) | 本地、发布、宿主与真实树回填记录 | 2026-12-20 `v0.24.0` 终端分页续读指引的五入口先红后绿、无下一页与深度截断契约、本地回归、标签构建、CI/Release 和宿主只读验证。 |
| [v0.25.0-release-verification.md](evidence/v0.25.0-release-verification.md) | 本地、发布、宿主与真实树回填记录 | 2026-12-20 `v0.25.0` 终端领域错误提示的先红后绿、自由标签排除、本地回归、标签构建、CI/Release 和宿主只读验证。 |
| [v0.26.0-release-verification.md](evidence/v0.26.0-release-verification.md) | 本地、发布、宿主与真实树回填记录 | 2026-12-20 `v0.26.0` 修订目录正序与有界续读的契约先红后绿、本地回归、标签构建、CI/Release、宿主只读验证和真实树回填。 |
| [v0.27.1-release-verification.md](evidence/v0.27.1-release-verification.md) | 本地、发布、宿主与真实树回填记录 | 2026-12-20 `v0.27.1` 修复安装冒烟清单漏列 `doc_revisions`；记录原 `v0.27.0` 标签 Release 失败、契约先红后绿、本地回归、补丁分发、宿主验证和真实树回填。 |
| [v0.28.0-release-verification.md](evidence/v0.28.0-release-verification.md) | 本地、发布、宿主与真实树回填记录 | 2026-12-20 `v0.28.0` 只读 MCP `event_list` 的注册与脱敏契约先红后绿、本地回归、标签产物、CI/Release、安装与宿主边界、真实树回填。 |
| [v0.29.0-release-verification.md](evidence/v0.29.0-release-verification.md) | 已保留的发布记录，含范围更正 | 2026-12-20 `v0.29.0` 分支焦点与有界子树的交付和标签产物；深度零/游标绑定实际未实现，补丁验证见 v0.29.1 记录，不把原发布说明当作完整验收证据。 |
| [v0.29.1-release-verification.md](evidence/v0.29.1-release-verification.md) | 本地、发布、宿主与真实树回填记录 | 2026-12-20 `v0.29.1` 复现 `v0.29.0` 深度零拒绝，补齐深度零和焦点绑定游标回归、帮助文字、补丁产物、CI/Release、安装与真实树回填。 |
| [v0.30.0-release-verification.md](evidence/v0.30.0-release-verification.md) | 发布验证记录 | 2026-12-20 `v0.30.0` 把 `leaf_list`、`search` 与 `node_get` 分节游标绑定到规范化查询范围，记录先红后绿的领域回归、Windows/WSL 结果、发布安装、宿主与真实树回填。 |
| [v0.31.0-release-verification.md](evidence/v0.31.0-release-verification.md) | 发布验证记录 | 2026-12-20 `v0.31.0` 把 `tree_overview` 续页游标绑定到焦点、深度、归档与休眠上下文；记录领域先红后绿、CLI/MCP 回归、分发安装、宿主与真实树回填。 |
| [v0.32.0-release-verification.md](evidence/v0.32.0-release-verification.md) | 发布验证记录 | 2026-12-20 `v0.32.0` 支持按不可变修订 UUID 直接读取历史正文；记录领域先红后绿、CLI/MCP 回归、分发安装、宿主与真实树回填。 |
| [v0.33.0-release-verification.md](evidence/v0.33.0-release-verification.md) | 发布验证记录 | 2026-12-20 `v0.33.0` 在节点读取中返回祖先路径；记录回归、分发安装、真实宿主定点读取与真实树回填。 |
| [v0.34.0-release-verification.md](evidence/v0.34.0-release-verification.md) | 发布验证记录 | 2026-12-20 `v0.34.0` 在祖先路径中返回当前摘要文档元数据；记录回归、分发安装、宿主读取与真实树回填。 |
| [v0.35.0-release-verification.md](evidence/v0.35.0-release-verification.md) | 发布验证记录 | 2026-12-20 `v0.35.0` 为同一文档的两个修订提供有界只读文本差异；记录回归、分发安装、真实宿主比较与真实树回填。 |
| [v0.36.0-release-verification.md](evidence/v0.36.0-release-verification.md) | 发布验证记录 | 2026-12-20 `v0.36.0` 按 ID 提供完整产出与沉淀读取；记录回归、分发安装、真实宿主边界与真实树回填。 |
| [v0.37.0-release-verification.md](evidence/v0.37.0-release-verification.md) | 发布验证记录 | 2026-12-20 `v0.37.0` 提供文档正文有界行窗口；记录领域/CLI 先红后绿、MCP 与技能回归、分发安装、宿主边界与真实树回填。 |
| [v0.38.0-release-verification.md](evidence/v0.38.0-release-verification.md) | 发布验证记录 | 2026-12-20 `v0.38.0` 提供文档修订的有界行定位；记录领域/CLI 先红后绿、MCP 与技能回归、分发安装、宿主边界与真实树回填。 |
| [v0.39.0-release-verification.md](evidence/v0.39.0-release-verification.md) | 发布验证记录 | 2026-12-20 `v0.39.0` 为文档定位增加可选邻接上下文预览；记录领域/CLI/技能先红后绿、MCP 与全量回归、分发安装、宿主边界与真实树回填。 |
| [v0.40.0-release-verification.md](evidence/v0.40.0-release-verification.md) | 发布验证记录 | 2026-12-20 `v0.40.0` 新增只读有界 Markdown ATX 文档大纲；记录领域/CLI/技能先红后绿、MCP 与全量回归、分发安装、宿主边界与真实树回填。 |
| [v0.41.0-release-verification.md](evidence/v0.41.0-release-verification.md) | 发布验证记录 | 2026-12-20 `v0.41.0` 为只读文档大纲补齐单行 Setext 标题；记录回归、兼容边界、分发安装、宿主边界与真实树回填。 |
| [v0.42.0-release-verification.md](evidence/v0.42.0-release-verification.md) | 发布验证记录 | 2026-12-20 `v0.42.0` 为只读文档大纲每项增加章节闭区间 `section_end_line`；记录回归、兼容边界、分发安装、宿主边界与真实树回填。 |
| [v0.43.0-release-verification.md](evidence/v0.43.0-release-verification.md) | 发布验证记录 | 2026-12-20 `v0.43.0` 为只读文档大纲增加标题级别闭区间筛选并保留整篇章节范围；记录回归、兼容边界、分发安装、宿主边界与真实树回填。 |
| [v0.44.0-release-verification.md](evidence/v0.44.0-release-verification.md) | 发布验证记录 | 2026-12-20 `v0.44.0` 为终态叶子增加派生完成时间 `closed_at`；记录回归、兼容边界、分发安装、宿主边界与真实树回填。 |
| [v0.45.0-release-verification.md](evidence/v0.45.0-release-verification.md) | 发布验证记录 | 2026-12-20 `v0.45.0` 为文档大纲标题增加全篇父标题源行号 `parent_line_no`；记录回归、兼容边界、分发安装、宿主边界与真实树回填。 |
| [v0.46.0-release-verification.md](evidence/v0.46.0-release-verification.md) | 发布验证记录 | 2026-12-20 `v0.46.0` 为树总览增加同级近期活动排序 `sort`；记录回归、兼容边界、分发安装、宿主边界与真实树回填。 |
| [v0.47.0-release-verification.md](evidence/v0.47.0-release-verification.md) | 发布验证记录 | 2026-12-20 `v0.47.0` 为叶子工作队列增加按叶自身最近更新排序 `sort`；记录回归、兼容边界、分发安装、宿主边界与真实树回填。 |
| [v0.48.0-release-verification.md](evidence/v0.48.0-release-verification.md) | 发布验证记录 | 2026-12-20 `v0.48.0` 为叶子工作队列增加按最近终态完成时间排序 `sort=closed`；记录领域/CLI/MCP、全量回归、兼容边界、分发安装、宿主边界与真实树回填。 |
| [v0.49.0-release-verification.md](evidence/v0.49.0-release-verification.md) | 发布验证记录 | 2026-12-20 `v0.49.0` 为树总览节点增加整棵当前可见子树进度汇总；记录领域/CLI/MCP、全量回归、分发安装、宿主边界与真实树回填。 |
| [v0.50.0-release-verification.md](evidence/v0.50.0-release-verification.md) | 发布验证记录 | 2026-12-21 `v0.50.0` 为树总览增加按整棵可见子树叶状态筛选；记录领域/CLI/MCP、全量回归、分发安装、宿主边界与真实树回填。 |
| [v0.51.0-release-verification.md](evidence/v0.51.0-release-verification.md) | 发布验证记录 | 2026-12-21 `v0.51.0` 为叶子工作队列每项增加直接父分支当前标题 `parent_title`；记录领域/CLI/MCP、全量回归、分发安装、宿主边界与真实树回填。 |
| [v0.52.0-release-verification.md](evidence/v0.52.0-release-verification.md) | 发布验证记录 | 2026-12-21 `v0.52.0` 为树总览顶层增加整棵所选范围可见子树叶状态汇总 `scope_leaf_status_counts`；记录领域/CLI/MCP、全量回归、分发安装、宿主边界与真实树回填。 |
| [v0.53.0-release-verification.md](evidence/v0.53.0-release-verification.md) | 发布验证记录 | 2026-12-21 `v0.53.0` 为叶子工作队列增加叶自身标题连续片段筛选 `title_contains`/`--title-contains`；记录领域/CLI/MCP、全量回归、分发安装、宿主边界与真实树回填。 |
| [v0.54.0-release-verification.md](evidence/v0.54.0-release-verification.md) | 发布验证记录 | 2026-12-21 `v0.54.0` 为叶子工作队列增加无有效认领筛选 `unclaimed`/`--unclaimed`，只排除仍被未释放且未过期认领占用的叶子；记录领域/CLI/MCP、边界回归、全量回归、分发安装、宿主边界与真实树回填。 |
| [v0.55.0-release-verification.md](evidence/v0.55.0-release-verification.md) | 发布验证记录 | 2026-12-21 `v0.55.0` 为叶子工作队列增加规范化标题升序排序 `sort=title`；记录领域/CLI/MCP、回归、分发安装、宿主边界与真实树回填。 |
| [v0.56.0-release-verification.md](evidence/v0.56.0-release-verification.md) | 发布验证记录 | 2026-12-21 `v0.56.0` 为叶子工作队列增加最早更新优先排序 `sort=updated_asc`；记录领域/CLI/MCP、回归、分发安装、宿主边界、真实树回填与后续有效认领边界回归。 |
| [v0.56.0-docs-index-alignment.md](evidence/v0.56.0-docs-index-alignment.md) | 文档与契约测试维护记录 | 2026-12-22 对齐贡献者文档索引：补齐阅读顺序与九份既有证据、修正重复编号与旧状态，并增加覆盖与当前版本契约；不改运行时、包版本、标签、制品或宿主安装。 |
| [v0.57.0-release-verification.md](evidence/v0.57.0-release-verification.md) | 发布验证记录 | 2026-12-22 `v0.57.0` 为叶子工作队列增加更新时间窗筛选 `updated_since`/`updated_before`；记录领域/CLI/MCP、半开区间与游标边界、全量回归、分发安装、宿主边界与真实树回填。 |
| [v0.75.0 发布验证记录](evidence/v0.75.0-release-verification.md) | 叶子队列按存储创建时间倒序且并列保留创建正序；跨入口回归、复核与发布记录 | 当前发布证据 |
| [v0.74.0 发布验证记录](evidence/v0.74.0-release-verification.md) | 叶子队列按存储创建时间半开窗筛选；跨入口回归、独立复核、发布安装与真实树回填 | 历史发布证据 |
| [v0.73.1 发布验证记录](evidence/v0.73.1-release-verification.md) | CLI 祖先路径帮助与当前 JSON 数组人读行一致；真实帮助回归、独立复核、发布安装与真实树回填 | 历史发布证据 |
| [v0.73.0 发布验证记录](evidence/v0.73.0-release-verification.md) | CLI 祖先分支路径人读 JSON 字符串数组、含分隔符标题的无歧义解析及既有投影边界保持 | 历史发布证据 |
| [v0.72.0 发布验证记录](evidence/v0.72.0-release-verification.md) | 只读叶队列当前页祖先分支路径投影 `include_ancestor_path`、严格布尔值、分页切换与只读性 | 历史发布证据 |
| [v0.71.0 发布验证记录](evidence/v0.71.0-release-verification.md) | 只读叶队列 `created_at`、存储创建时间与其他时间字段的区别、本地与独立复核、发布安装、宿主同步与真实树证据 | 历史发布证据 |
| [v0.70.0 发布验证记录](evidence/v0.70.0-release-verification.md) | 只读叶队列 `parent_title_contains` 的实现边界、本地与独立验证、发布安装、宿主同步与真实树证据 | 历史发布证据 |
| [v0.69.0-release-verification.md](evidence/v0.69.0-release-verification.md) | `v0.69.0`：只读叶子队列按直接父分支当前标题折叠值分组稳定排序 `parent_title`、其他排序与只读语义保持；本地实现、发布制品、宿主同步与真实树回填证据 |
| [v0.68.0-release-verification.md](evidence/v0.68.0-release-verification.md) | `v0.68.0`：只读叶子队列当前有效认领筛选 `claimed`，与 `unclaimed` 互斥、AND 组合与游标；本地实现、发布制品、宿主同步与真实树回填证据 |
| [v0.67.0-release-verification.md](evidence/v0.67.0-release-verification.md) | `v0.67.0`：只读叶子队列按当前有效认领最早到期优先排序 `lease_expires_asc`、稳定并列与尾组、只读快照回归；本地实现、发布制品、宿主同步与真实树回填证据 |
| [v0.66.0-release-verification.md](evidence/v0.66.0-release-verification.md) | `v0.66.0`：只读叶子队列按当前有效认领租约到期上界筛选 `lease_expires_before`、规范化与游标、只读快照回归；本地实现、发布制品、宿主同步与真实树回填证据 |
| [v0.65.0-release-verification.md](evidence/v0.65.0-release-verification.md) | `v0.65.0`：只读叶子工作队列最早完成优先排序 `closed_asc`、稳定性与游标、只读快照回归；本地实现、发布制品、宿主同步与真实树回填证据 |
| [v0.64.0-release-verification.md](evidence/v0.64.0-release-verification.md) | `v0.64.0`：只读工作队列当前终态完成时间窗、错误边界、筛选排序分页和快照隔离；本地实现、发布制品、宿主同步与真实树回填证据 |
| [v0.63.0-release-verification.md](evidence/v0.63.0-release-verification.md) | 发布验证记录 | 2026-12-25 `v0.63.0` 为只读叶子工作队列顶层增加始终返回的匹配集五态状态计数 `status_counts`；记录领域/CLI/MCP、边界回归、全量回归、分发安装、宿主边界与真实树回填。 |
| [v0.62.0-release-verification.md](evidence/v0.62.0-release-verification.md) | 发布验证记录 | 2026-12-25 `v0.62.0` 为只读叶子工作队列增加可选 `claimable`/`--claimable`，仅保留未归档且当前有效状态为 `open` 的叶；记录领域/CLI/MCP、边界回归、全量回归、分发安装、宿主边界与真实树回填。 |
| [v0.61.0-release-verification.md](evidence/v0.61.0-release-verification.md) | 发布验证记录 | 2026-12-24 `v0.61.0` 为只读叶子工作队列增加可选 `include_details`/`--include-details`，在当前页各项中加入原样存储的 brief 与完成标准；记录领域/CLI/MCP、全量回归、分发安装、宿主边界与真实树回填。 |
| [v0.60.0-release-verification.md](evidence/v0.60.0-release-verification.md) | 发布验证记录 | 2026-12-24 `v0.60.0` 为终端 `show` 增加 opt-in `--show-updated` 人读行，直接显示同一 `node_get` 结果中节点自身的存储更新时间；记录领域/CLI、全量回归、分发安装、宿主边界与真实树回填。 |
| [v0.59.0-release-verification.md](evidence/v0.59.0-release-verification.md) | 发布验证记录 | 2026-12-23 `v0.59.0` 为终端 `overview` 增加 opt-in `--show-activity` 人读行，显示节点所在完整子树（含未显示及已归档后代）的已有最近活动时间；记录领域/CLI、全量回归、分发安装、宿主边界与真实树回填。 |
| [v0.58.0-release-verification.md](evidence/v0.58.0-release-verification.md) | 发布验证记录 | 2026-12-23 `v0.58.0` 为终端叶子工作队列人读增加 `updated:` 行，直接显示叶自身更新时间；记录领域/CLI、全量回归、分发安装、宿主边界与真实树回填。 |
| [CHANGELOG.md](../CHANGELOG.md) | 随版本更新 | 各已发布版本的变更、测试、边界与已知限制。 |

## 维护约定

- **单一真源**：概念与需求以需求文档为准；实现边界与数据模型以架构文档为准；排期与验证以开发计划为准。其他文档引用而不是整段复制，避免多处矛盾。
- **文档与行为同步**：涉及用户可见行为、工具 schema、错误码、不变量的变更，必须在同一次变更中更新对应文档与测试；工具名称/字段变更时同步更新架构、SKILL 参考与测试。
- **区分现状与规划**：未实现的能力明确标注“规划”“草案”或里程碑，不把未来命令写成当前可用。
- **状态与日期**：文档状态在草案评审通过后再升级为“已确认/生效”；更新日期使用 ISO 8601（YYYY-MM-DD）。
- **暂定决策集中管理**：开放问题与暂定结论在 [需求文档第 8 节](requirements.md#8-开放问题与暂定决议)统一维护；架构决策摘要见 [架构文档第 13 节](architecture.md#13-架构决策摘要)。
- **宿主验证**：记录写入[兼容性记录](compat.md)，不在 README 中把未验证宿主写成受支持。ADR 仅在决策需要独立记录理由时新增，优先并入现有真源。
