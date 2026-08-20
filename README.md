# hermes-repro-build

从零重现 Hermes Agent 的教学仓库——**一个小步 = 一次 git commit**，全程可回溯。

## 提交历史（每步一个 commit）

| Commit | 内容 | 里程碑 |
|---|---|---|
| 1 | 项目骨架：pyproject + 日志/时间/常量/工具函数 | ✅ 能 import |
| 2 | 状态层：SQLite 会话库（表结构 + SessionDB + 搜索） | 能存能查 |
| 3 | 提供商层：ProviderProfile + 注册中心 | 能发现模型提供商 |
| 4 | 传输层：ProviderTransport ABC + chat_completions | 能调 LLM |
| 5 | 核心引擎：AIAgent 主循环（思考→工具→回填） | 会对话 |
| 6 | 工具系统：registry 自注册 + 工具集 + 首批工具 | 会干活 |
| 7 | 命令行：hermes_cli/main + cli.py 交互 | 会用 |
| 8 | 技能系统：SKILL.md + 加载器 | 会学习 |
| 9 | 消息网关：平台适配器 + Telegram | 会连接 |
| 10 | 定时任务：croniter 调度 + 防重入 | 会自动 |
| ... | 后续按需扩展 | |

每步验收：`py_compile` + `pytest` + import 三连。详细规划见上级项目拆解文档 20_逐步重现_STEPBYSTEP.md。