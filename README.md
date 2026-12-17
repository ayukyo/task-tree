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

这里的“分支”不是 Git 分支，“沉淀”不是代码合并。task-tree 不感知 PR，也不要求代码工程存在；代码提交、PR 链接只是叶子产出的一种外部引用，任务是否完成由知识是否记录、沉淀来决定。

## 为什么适合多 Agent 协作

- **一个内核，两种接口**：MCP Server 提供可执行能力；独立 SKILL 告诉 Agent 何时使用、如何读树、认领、交付与沉淀。
- **不同会话可并行**：认领只作用于叶子，不锁整棵树或分支；每个叶子同一时刻只有一个有效执行者，租约到期后可由他人接手，旧执行者会被 fencing token 拒绝写入。
- **不绑定宿主或流程**：面向 Claude Code、Codex、DeepSeek Harness（DSH）等支持 MCP 与 SKILL 的 Agent 工具；独立于 ICODE，不要求特定工单或研发流程。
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

**M1 领域内核已落地（`0.1.0.dev0`）**：Python 包与最小 CLI 已可安装运行，提供本地 SQLite 任务树、文档修订 CAS、叶子认领/租约/fencing、产出、沉淀与升格。MCP Server、独立 SKILL 与多宿主接入属于 M2，尚未提供 `task-tree mcp` 命令。

- [x] 需求文档、架构设计草案、开发计划
- [x] 仓库基线：README、许可证、贡献指南、Agent 说明、忽略规则
- [x] M1：领域内核与持久化闭环（多进程并发认领、租约/fencing、文档修订 CAS、产出/沉淀/升格）
- [ ] 推送后由 GitHub Actions 验证 Windows/Linux × Python 3.10/3.14 的 CI 矩阵
- [ ] M2：MCP Server、SKILL、多宿主接入与 v0.1.0
- [ ] M3：搜索、归档、导出与自举使用（v0.2）
- [ ] M4：分发与按需增强

部分决策仍为暂定（Apache-2.0、Python ≥ 3.10 等），见需求文档的“开放问题与暂定决议”；首次公开发布前可调整。

### 快速体验（当前已可用）

```powershell
uv venv --python 3.12
uv pip install --python .venv\Scripts\python.exe -e ".[dev]"
.\.venv\Scripts\task-tree.exe --version
.\.venv\Scripts\task-tree.exe init D:\work\my-project --actor alice --json
.\.venv\Scripts\python.exe -m pytest -q
```

完整的环境要求、测试矩阵、Python 门面示例与构建冒烟见 [开发与测试说明](docs/development.md)。当前仅提供 `task-tree init`、`task-tree version` 与 Python 门面 `TaskTree`；其余命令为后续里程碑规划。

## 文档导航

| 文档 | 内容 |
| --- | --- |
| [需求文档](docs/requirements.md) | 定位、目标与非目标、核心概念与不变量、分级功能需求、非功能需求、MVP 验收口径。 |
| [架构设计草案](docs/architecture.md) | 组件分层、数据模型、认领/租约/fencing 并发协议、修订 CAS、MCP 工具面与 SKILL 协议草案、安全与分发。 |
| [开发计划](docs/development-plan.md) | M0–M4 里程碑、退出标准、测试策略、风险、需求追踪与完成定义。 |
| [开发与测试说明](docs/development.md) | 已实装 M1 的安装、测试、CLI/Python 用法、构建冒烟与 CI 说明。 |
| [文档索引](docs/README.md) | 阅读顺序与文档维护约定。 |

## 参与贡献

现在最需要的是对需求边界、概念模型与 M1 实现的反馈，以及真实使用场景和反例。贡献方式见 [CONTRIBUTING.md](CONTRIBUTING.md)；在本仓库中工作的 AI Agent 请先阅读 [AGENTS.md](AGENTS.md)。

## 许可证

暂定采用 [Apache License 2.0](LICENSE)，版权声明写为 “task-tree contributors”；该选择在首次公开发布前仍可调整。
