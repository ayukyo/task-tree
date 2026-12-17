# 兼容性与实测记录

本文件只记录实际执行过的验证；“未验证”不等于“不支持”。新增证据时写明日期、宿主/客户端与版本、操作系统、安装方式、执行场景、结果和可复查的测试或日志位置。

## 1. 自动化协议客户端（非 Agent 宿主）

2026-12-17，使用 MCP Python SDK 2.3.0 的 stdio 客户端驱动 `python -m task_tree.mcp_server` 对应的安装入口，在 WSL2 Linux + CPython 3.10.12 执行 `pytest -q`。覆盖真实子进程握手、`tools/list`、`tools/call` 成功与结构化错误、未知工具、非法参数、临时 actor、凭证不泄漏，以及通过工具完成分支/叶子/文档/认领/产出/沉淀/完成/升格的闭环。同一份测试套件在本机共 87 个用例通过（含内核与 SKILL 静态契约）。

这是**协议层自动化验证**，不能替代真实 Agent 宿主加载 SKILL 后的双会话验收；也不代表所有宿主或所有操作系统组合已通过。

## 2. Agent 宿主验证矩阵

| 宿主 | 状态 | 已验证版本/场景 |
| --- | --- | --- |
| Claude Code | 未验证 | 待验证 MCP stdio 启动、SKILL 加载，以及两个独立会话的并行认领、记录产出与过期接手。 |
| Codex | 未验证 | 同上。 |
| DeepSeek Harness（DSH） | 未验证 | 待按实际安装版本验证 MCP 与技能接入及双会话闭环。 |
| 其他 MCP 宿主 | 未验证 | 仅承诺 MCP stdio 协议兼容性由自动化测试覆盖；具体宿主配置需单独实测。 |

本版本不宣称已经完成 M2 的“至少两家不同宿主双会话验收”。

## 3. 平台与运行时记录

| 环境 | 结果 | 范围 |
| --- | --- | --- |
| Windows + CPython 3.15.0 + `.venv` | 内核、CLI、并发测试通过 | MCP 异步协议测试未在该受限沙箱完成：沙箱阻止 loopback，`asyncio.run` 在事件循环初始化处阻塞。 |
| WSL2 Linux + CPython 3.10.12 | 完整套件通过（87 个用例） | 含 MCP 真实 stdio 子进程与 SKILL 契约测试。 |
| GitHub Actions `ubuntu-latest` × Python 3.10/3.14 | 完整套件通过 | [候选提交 `40cc74a` 的 CI run](https://github.com/ayukyo/task-tree/actions/runs/49988195084) 中两个 Linux job 成功。 |
| GitHub Actions `windows-latest` × Python 3.10/3.14 | 完整套件通过 | 同一 [CI run](https://github.com/ayukyo/task-tree/actions/runs/49988195084) 中两个 Windows job 成功，含 MCP/stdio 自动化测试。 |

## 4. 维护规则

- 宣称某宿主“支持”前，至少完成一次两个独立 Agent 会话针对同一工作区的闭环：各自认领不同叶子并记录产出；同时抢同一叶子仅一方成功；租约到期后另一方接手且旧凭证被拒；SKILL 引导会话在 `CLAIM_EXPIRED`/`FENCE_STALE` 后停止盲写并重新读树。
- 记录宿主精确版本、配置片段（脱敏）、日期与可复查证据；升级宿主后重新验证受影响的接入路径。
- 未执行的项目保持“未验证”，不用安装成功、`tools/list` 成功或单个会话调用成功替代双会话验收。
