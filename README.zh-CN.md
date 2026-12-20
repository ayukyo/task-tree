# task-tree

[English](README.md) | **简体中文**

> **一棵为人与 AI Agent 共同生长的项目知识与任务树。**
> 把项目背景、正在做的事和可复用的结论放进同一棵本地树，让每一个新会话都能接着已有的上下文继续。

[![CI](https://github.com/ayukyo/task-tree/actions/workflows/ci.yml/badge.svg)](https://github.com/ayukyo/task-tree/actions/workflows/ci.yml)
[![License: Apache 2.0](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)

## 这是什么？

项目背景常常散落在聊天记录、会议纪要、工单和一个个彼此隔离的 AI 会话里。工单会关闭，代码分支会合并，但项目本身还在继续。**task-tree 给项目本身一个长期存在的落脚点。**

用**主干**保存共性背景、术语、约定和已经形成的决定；用**分支**表示会持续存在的主题或职责范围；用**叶子**表示有边界、可以认领并完成的具体任务。叶子里可复用的结论会沉淀回分支或主干，下一个人或 Agent 不必从零重新摸索。

```text
主干 Trunk       共性底座：目标、术语、规范、共享资料和共识
└── 分支 Branch  持续存在的主题或职责范围，可以继续分叉
    ├── 叶子 Leaf     有边界的任务：待做 / 进行中 / 阻塞 / 完成 / 放弃
    └── 沉淀 Sediment  从叶子回流到分支或主干的可复用成果
```

task-tree 的**分支不是 Git 分支**，沉淀也不是代码合并。task-tree 不要求项目使用 Git，更不会检查或操作代码仓库；一个项目可以同时对应多个 Git 工程，只需把提交、文件或链接作为叶子的产出记录下来。

### 为什么适合和 AI Agent 一起用？

- **本地优先**：每个项目工作区一个 SQLite 数据库，不需要常驻服务、云端账号或外部依赖。
- **天然适合并发协作**：Agent 认领的是某一片叶子，不会锁住整棵树。不同会话可以同时推进不同的叶子。
- **可以安全接手**：认领带有租约。会话中断后，其他人可以在租约到期后接手；旧会话的过期凭证不能再写入。
- **不绑定某个工具或流程**：能力通过 **MCP stdio Server** 提供，协作方式写在独立的 **SKILL** 中。它不依赖 ICODE，也不要求特定工单或代码托管平台。

> **信任边界：** 当前版本面向同一台机器、同一工作区内相互信任的协作者。actor 是身份标签，不是登录认证；认领与 fencing token 用于协调写入，不是隔离恶意用户的权限机制。

## 核心概念

| 概念 | 含义 |
| --- | --- |
| **工作区 Workspace** | 项目的文件夹，里面有 `.task-tree/tree.db`。一个项目用一个工作区即可，即使代码分散在多个 Git 仓库。 |
| **主干 Trunk** | 唯一的根节点，保存项目级长期背景。摘要可以更新，旧修订仍保留在历史中。 |
| **分支 Branch** | 长期存在的主题或职责范围。可以继续包含分支和叶子；分支采用归档，而不是“完成”。 |
| **叶子 Leaf** | 有明确交付结果的任务，有效状态为 `open`、`in_progress`、`blocked`、`done` 或 `dropped`。 |
| **文档 Document** | 挂在节点上的版本化 Markdown 知识。修订不可变、可追溯。 |
| **产出 Output** | 叶子交付的证据或工件，例如报告、提交、文件或外部链接。 |
| **沉淀 Sediment** | 从叶子回流到分支或主干的、下次可复用的结论。 |
| **MCP 工具** | Agent 用来读取和更新任务树的结构化操作。 |
| **SKILL** | 告诉 Agent 何时读树、如何规划、认领、记录与收尾的使用协议。 |

## 快速开始

**环境要求：** [uv](https://docs.astral.sh/uv/) 和项目支持的操作系统（Linux、macOS 或 Windows）。`uv` 会自动准备合适的 Python 版本。

> **分发状态：** task-tree 目前尚未发布到 PyPI。请按下面的方式从 Git 标签安装；现在还不能直接运行 `uvx --from task-tree`。

### 1. 安装命令行工具

```bash
uv tool install --from "git+https://github.com/ayukyo/task-tree.git@v0.43.0" task-tree
task-tree --version
```

版本命令应输出 `task-tree 0.43.0`。如果终端提示找不到 `task-tree`，执行 `uv tool update-shell` 后重开终端，或用 `uv tool dir --bin` 查看安装位置。若只想临时试用一次、不长期安装，可在命令前加 `uvx --from "git+https://github.com/ayukyo/task-tree.git@v0.43.0" task-tree`。

### 2. 创建第一个工作区

选一个项目文件夹。它可以是新建的空目录，也可以是已经存在的项目；`init` 只会在其中增加 `.task-tree` 目录。

```bash
task-tree init ~/work/my-project --actor alice --project-name "我的第一个项目"
task-tree overview ~/work/my-project
task-tree doctor ~/work/my-project
```

Windows PowerShell 可以把 `~/work/my-project` 换成 `D:\work\my-project` 这样的路径，其余参数相同。

`init` 会创建数据库和一个空主干。此时 `overview` 只看到主干是正常的：命令行主要用于只读查看、导出和诊断，分支、叶子和文档通常由接入 MCP 的 Agent 创建。下面就来接入一个 Agent。

### 3. 接入 AI Agent

需要两件事：让宿主能启动 **MCP Server**，并让 Agent 能找到 **SKILL**。

**配置 MCP Server。** `task-tree mcp` 通过 stdio 通信，由宿主作为子进程启动，不要把它当作交互式命令直接在终端运行。先用 Linux/macOS 的 `command -v task-tree` 或 PowerShell 的 `(Get-Command task-tree).Source` 找到可执行文件的绝对路径，再把下面这个常见的 JSON 结构改成你的宿主所需的格式：

```json
{
  "mcpServers": {
    "task-tree": {
      "command": "/absolute/path/to/task-tree",
      "args": [
        "mcp",
        "--workspace",
        "/absolute/path/to/my-project",
        "--actor",
        "alice"
      ]
    }
  }
}
```

Windows 上命令通常是某个以 `task-tree.exe` 结尾的绝对路径。如果宿主不继承终端的 `PATH`，请使用绝对路径。不同宿主的配置文件位置和字段名可能不同，请以宿主自己的 MCP 文档为准。`--workspace` 的优先级高于 `TASK_TREE_WORKSPACE` 和当前目录；`--actor` 的优先级高于 `TASK_TREE_ACTOR`。两者都没提供时，服务进程会使用临时的 `agent-*` 标签，因此建议为每个协作者配置稳定、可辨认的 actor。

**放置 SKILL。** 把整个 [`skills/task-tree`](skills/task-tree/SKILL.md) 目录（包含 `SKILL.md` 和 `references/`）复制或链接到宿主扫描技能的位置。项目级使用时，常见位置包括 `.claude/skills/task-tree/`、`.agents/skills/task-tree/` 和 `.cursor/skills/task-tree/`；请按你的宿主和版本确认实际目录。SKILL 负责说明工作流程，真正的持久化与并发规则由 MCP Server 强制执行。各宿主已经实际验证到什么程度，见[兼容性记录](docs/compat.md)。

### 4. 和 Agent 一起种下第一棵树

在配置好的工作区里新开一个 Agent 会话，可以直接这样说：

```text
请使用 task-tree 技能处理工作区 /absolute/path/to/my-project。
先读主干，然后在主干下新建一个名为“我的第一个项目”的分支，
并在该分支下添加一个有明确交付结果的叶子。完成后给我看任务树，并说明你记录了哪些内容。
```

成功后，在终端执行 `task-tree overview /absolute/path/to/my-project` 应该能看到新分支和叶子。下一次会话也有了一个共同起点。

## 第一次任务树协作

你负责说清想要的结果，SKILL 会引导 Agent 选择合适的工具。一个完整、健康的循环是：

1. **先读再写**：用 `tree_overview` 和 `node_get` 查看主干与相关分支，优先复用已有背景，避免重复建树。
2. **拆出工作**：用 `branch_add`、`leaf_add` 建分支和叶子，用 `leaf_edit` 修正已有叶子。每片叶子应小到可以完成并验证。
3. **认领叶子**：开始工作前用 `leaf_claim` 认领这一片叶子；任务较久可用 `leaf_renew` 续租。
4. **留下成果**：用 `output_add` 记录证据或交付物；如果得到可复用结论，用 `sediment_add` 沉淀回分支或主干，需要更完整的共享说明时用 `doc_create` / `doc_revise`。
5. **收尾交接**：完成后用 `leaf_finish` 结束叶子；如果中途停止，释放认领让其他人接手；如果被外部条件卡住，用 `leaf_block` 标记阻塞。

和人协作者交流时，可以这样向 Agent 提要求：

- “读一下主干和相关分支，告诉我这个项目在做什么，并引用你用到的节点。”
- “把下一个里程碑拆成发布分支下的几片叶子，先不要认领。”
- “以 `bob` 的身份认领关于 X 的叶子，完成工作后记录产出，把可复用的结论沉淀回分支，然后结束它。”

不要把 `claim_token` 或 fencing token 贴进聊天。SKILL 会在工具调用之间携带这些凭证；`show` 和 `overview` 只显示脱敏的认领摘要。

## 常用命令

不打开 Agent 会话时，可以在终端快速查看任务树。多数命令加 `--json` 后适合脚本处理。

| 命令 | 用途 |
| --- | --- |
| `task-tree overview [path]` | 以人读形式查看可见的主干、分支和叶子，可限制深度与数量。`--branch <分支ID>` 聚焦一个分支并只统计该子树。 |
| `task-tree leaves [path] --status open --status blocked` | 查看工作队列。可重复 `--status` 同时匹配多个状态。 |
| `task-tree show <node-id> [path]` | 查看单个节点的祖先路径、有效状态、子节点、文档元数据、产出和沉淀。 |
| `task-tree doc <document-id> [path] [--revision N]` | 读取文档正文，默认读取最新修订。 |
| `task-tree diff <document-id> [path] --from-revision N --to-revision N` | 比较同一文档的两个修订，返回有界的统一格式文本差异。需要时可加 `--context`、`--max-lines`、`--include-archived`。 |
| `task-tree excerpt <document-id> [path] --start-line N --max-lines N` | 只读取一个修订的有限逻辑行窗口，不打印整篇正文。按返回的 `next_start_line` 传给下一次 `--start-line`；需要精确原文时用 `doc`。 |
| `task-tree find <document-id> <query> [path]` | 不区分大小写地定位逻辑行中的文本，只打印匹配行号和有界片段。需要时可加 `--revision`、`--start-line`、`--limit`、`--include-archived`；按 `next_start_line` 续读。 |
| `task-tree outline <document-id> [path]` | 只读列出某个文档修订的 Markdown ATX 与单行 Setext 标题及各自的闭区间章节范围，不取回正文。可用 `--revision`、`--start-line`、`--limit`、`--include-archived`；按 `next_start_line` 续读时保留同一修订号。 |
| `task-tree output <output-id> [path]` | 按 ID 读取一条产出的完整记录，包括未截断的摘要和引用。归档叶子上的证据需加 `--include-archived`。 |
| `task-tree sediment <sediment-id> [path]` | 按 ID 读取一条沉淀的完整记录，不加载来源正文；可见性只跟随目标分支。 |
| `task-tree revision <revision-id> [path]` | 直接从不可变修订 UUID 读取历史正文，不必先定位所属文档。 |
| `task-tree revisions <document-id> [path]` | 列出文档的修订元数据目录，不返回正文。可用 `--order asc` 与修订号边界从最早修订开始回放。 |
| `task-tree search "发布" [path] --branch <分支ID> --type document` | 搜索节点、文档、产出和沉淀。可重复 `--type` 组合类型；`--branch` 只保留该分支子树内的结果。 |
| `task-tree history [path] --type leaf.claimed --actor alice` | 查看审计时间线。`--type` 和 `--actor` 都可以重复传值。 |
| `task-tree doctor [path]` | 只读诊断已有工作区，不初始化、不迁移、不修复。 |
| `task-tree export [path] -o tree.json` | 导出可搬运的 JSON 快照。加 `--format markdown` 可导出只读审阅稿。 |
| `task-tree import tree.json <new-dir> --actor alice` | 把 JSON 快照恢复到一个全新的工作区，绝不覆盖已有工作区。 |

具体参数和边界可以用 `task-tree <子命令> --help` 查看。多数读取命令不会替你创建缺失的工作区。`doctor` 是严格只读的诊断命令；普通命令打开已有数据库时仍会执行正常的 schema 迁移检查。

**备份边界：** JSON 是唯一可导入的快照格式，包含完整历史以及活动认领凭证，应按敏感文件保管，不要发到聊天或公开仓库。Markdown 导出只供人审阅，不能导入恢复。

## 当前状态

**v0.43.0（当前稳定版）。** task-tree 是一个本地优先的 Python 包，使用版本化 SQLite schema，并提供经过测试的命令行。当前 MCP 工具面为 **29 个 MCP 工具**，schema 为 v3。`doc_outline` 只读列出某个文档修订的有界 Markdown ATX 与单行 Setext 标题而不返回正文：每项含一基逻辑行号、1–6 级层级、规范化且至多 200 字符的单行标题预览，以及闭区间 `section_end_line`。ATX 标题取自身行；单行 Setext 标题取紧邻上方的普通文本行，等号或连字符下划线分别表示 1 或 2 级。可选 `min_level` 与 `max_level` 是 1–6 的严格整数，默认分别为 1 与 6，且必须满足 `min_level <= max_level`；它们在计数与分页之前只保留该闭区间级别的标题，响应回显规范化边界。`section_end_line` 是后续第一个同级或更高级标题的前一行，无则取文档最后逻辑行；它始终由整篇修订的完整已识别标题结构计算，因此级别筛选、起点与分页都不会缩短父章节。可从 `start_line`（默认 1）起读取，每次至多返回 100 个标题（默认 20），可用 `revision_no` 固定历史修订或显式包含归档文档；沿 `next_start_line` 续读时保留同一修订号与两个级别边界。命令行接受 `--min-level`/`--max-level`，显示每个标题的闭区间行范围，并在级别范围非默认时显示当前范围。它是轻量结构预览而非完整 Markdown 解析器：不承诺识别多行 Setext、列表项文本或缩进/围栏代码与引用中的标题，也不专门解析 HTML 结构或渲染行内 Markdown；需要精确文本仍用 `doc_excerpt` 或 `doc_get`。读取不写事件、表、迁移或任何写入路径。既有可带可选有界邻接上下文的 `doc_find`、`doc_diff`、不可变修订读取、`output_get`、`sediment_get`、祖先摘要文档指针、归档门禁及绑定查询的续页游标继续可用。各版本范围与未验证边界见[变更记录](CHANGELOG.md)和[验证记录](docs/evidence/)。

近期已完成只读 MCP 审计时间线、MCP 文档修订元数据、审计有序回放、增量下界与时间窗、实体过滤、搜索的分支范围过滤、历史 `history` 的多值筛选、`search` 的类型分面与 `leaves` 的多状态筛选。每个版本的改动见[变更记录](CHANGELOG.md)，实际运行过的命令、产物、失败与边界见[验证记录](docs/evidence/)。这份 README 有意只保留入门必需的信息，不把逐版本发布日志堆在首页。

## 安全与当前限制

- **单机、可信协作者。** 每个工作区是一个本地 SQLite 数据库，只供同一台机器上的进程共享。当前没有 HTTP API、账号体系、跨机同步或远端协作服务。
- **认领用于协调，不是权限认证。** 在租约有效期内，一片叶子至多有一个当前执行者；租约过期后可以被接手，旧凭证会被拒绝。它保护协作中的写入正确性，不是防恶意用户的安全边界。
- **还没有任务依赖图。** 叶子依赖、写范围提示、托管界面和打包好的宿主扩展目前均未提供。
- **宿主覆盖范围以实测为准。** Cursor CLI 与 Codex CLI 做过真实多会话验证，其中 Codex 还覆盖了租约接手；Claude Code 与 DeepSeek Harness 另有单会话补充验证，不能据此推断所有宿主组合都已支持。选型前请看[兼容性记录](docs/compat.md)。
- **也有 Python API。** 命令行和 MCP Server 共用 `TaskTree` Python 接口。开发环境、直接调用示例、构建与测试步骤见[开发与测试说明](docs/development.md)。

## 文档导航

这份中文 README 是完整的中文入门指南，与 [English README](README.md) 对应。更深入的设计、贡献说明和历史验证记录目前以中文维护，可从[文档索引](docs/README.md)进入。

- [English README](README.md) — English getting-started guide.
- [SKILL.md](skills/task-tree/SKILL.md) — Agent 的工作协议；具体工具参数见 [`references/`](skills/task-tree/references/)。
- [文档索引](docs/README.md) — 需求、架构、开发、兼容性与验证证据。
- [开发与测试说明](docs/development.md) — 本地环境、Python API、CLI/MCP 接入、构建和测试。
- [变更记录](CHANGELOG.md) — 各版本变更、修复与已知限制。
- [贡献指南](CONTRIBUTING.md) — 如何提交改动、报告真实问题。
- [Agent 说明](AGENTS.md) — 在本仓库中开发 task-tree 时，AI Agent 需要遵守的约定。

## 参与贡献

我们尤其欢迎真实多会话场景、不同宿主的接入差异、并发或恢复的反例，以及可复现的缺陷报告。提交改动前请先读 [CONTRIBUTING.md](CONTRIBUTING.md)。

## 许可证

采用 [Apache License 2.0](LICENSE)，版权归 task-tree contributors 所有。
