# hermes-repro-build

从零重现 Hermes Agent 的教学仓库——**一个小步 = 一次 git commit**，每步可运行、可验证、可回溯。
所有源码带中文学习注释（作用 / 为什么 / 设计原因）；每步配「模块生成提示词」——粘贴给 AI 即可生成对应模块。

## 当前状态

| 指标 | 数值 |
|------|------|
| Git Commits | 48 |
| 测试用例 | 193（全部通过） |
| Python 源文件 | 150 |
| 项目拆解文档 | 31 篇 |

## 提交历史

### 第一阶段：基础架构（Commit 1-16a）

| Commit | Hash | 内容 | 对应文档 |
|--------|------|------|----------|
| 1 | `68a521a` | 项目骨架：pyproject + 日志/时间/常量/工具函数 | 01_项目解析 |
| 2 | `5fdc91d` | 状态层：SQLite 会话库 + FTS5 搜索 | 05_状态与记忆 |
| 3 | `2221520` | 提供商注册层：ProviderProfile + 注册中心 | 11_模型提供商 |
| 4 | `d988882` | 传输层：ProviderTransport ABC + chat_completions | 03_核心运行时 |
| 5a | `5711b0f` | 引擎骨架：AIAgent 最小可用 | 03_核心运行时 |
| 5b | `425178c` | 引擎工具循环 | 03_核心运行时 |
| 5c | `0b1eddc` | 引擎命令行入口 | 03_核心运行时 |
| 6a | `489e154` | 工具注册中心 | 07_工具系统 |
| 6b | `7ed6a89` | 工具集分组 + 编排层 | 07_工具系统 |
| 6c | `de8d27d` | 首批真实工具 + 引擎接入 | 07_工具系统 |
| 7a | `5ea994b` | CLI 命令树 | 04_命令行入口 |
| 7b | `21491f3` | 交互式 CLI | 04_命令行入口 |
| 8a | `1e19713` | 技能系统骨架 | 09_技能系统 |
| 8b | `dad5099` | 技能命中注入 | 09_技能系统 |
| 8c | `e8747d1` | 技能 Slash 命令 | 09_技能系统 |
| 9a | `2e6fa56` | 网关基础架构 | 06_消息网关 |
| 9b | `dc51c29` | Telegram 适配器 | 06_消息网关 |
| 9c | `cceb379` | 网关 runner | 06_消息网关 |
| 10a | `103fcb9` | 定时任务调度器核心 | 10_定时任务 |
| 10c | `2730a42` | 定时任务 CLI | 10_定时任务 |
| 11a | `d55f4ef` | 插件框架 | 08_插件系统 |
| 12a | `80204fc` | TUI 基础 | 12_终端界面 |
| 13a | `9f058dd` | Web 仪表盘 REST API | 13_Web仪表盘 |
| 13b | `1c98dc4` | Web 仪表盘 WebSocket | 13_Web仪表盘 |
| 14a | `080ee96` | 桌面应用 JSON-RPC 后端 | 14_桌面应用 |
| 15a | — | ACP 协议 | 15_原生与协议 |
| 16a | — | 测试基础设施 | 16_测试与工程化 |

### 第二阶段：扩展增强（Commit 17-47）

| Commit | Hash | 内容 | 新增模块 |
|--------|------|------|---------|
| 17a | `61e8344` | Agent 核心层扩展 | rate_limit_tracker, credential_pool, memory_manager, error_classifier 等 10 个 |
| 17b | — | 工具层简化版 | terminal_tool, code_execution_tool, delegate_tool |
| 17c | — | 网关层 | platform_registry, weixin |
| 18a | `745bffa` | TUI Gateway + ACP Adapter | transport.py, methods.py, core.py |
| 19+ | — | 多模型适配器、浏览器、搜索、图像生成、语音、MCP 工具 | anthropic_adapter, azure_adapter, bedrock_adapter, gemini_adapter 等 |
| 45 | `c69e274` | 网关辅助模块 | helpers.py, _http_client_limits.py, webhook.py |
| 46 | `c972c02` | 清理 TODO，实现 Agent 集成 | TUI, Gateway, Cron engine 集成 |
| 47 | `f7e970c` | **补全 40 个高价值模块** | iteration_budget, turn_context, tool_guardrails, skill_commands 等 |
| 48 | `8f3aae5` | 文档：模块补全完成报告 | 31_模块补全完成报告.md |

---

## 快速开始

```bash
# 进入项目
cd H:/ai_project/hermes-repro-build

# 激活虚拟环境
source H:/ai_project/hermes-repro-venv/Scripts/activate

# 查看进度
git log --oneline

# 跑测试
pytest tests/ -v

# 回到某个 commit 重新学习
git checkout <commit-hash>
```

---

## 每步模块生成提示词（复制即用）

### Commit 1 骨架

```text
在空目录 <路径> 创建 Python 项目骨架：
1. pyproject.toml：requires-python=">=3.11,<3.14"、[project.scripts] 预留 hermes 入口。
2. hermes_logging.py：统一日志（控制台+文件）。
3. hermes_time.py / hermes_constants.py / utils.py：时间/常量/通用工具。
每个文件头部加中文注释（模块作用 + 为什么这样设计）；纯标准库；<150 行。
验收：python -c 能 import 全部；pytest 至少 4 个用例。
```

### Commit 2 状态层

```text
实现「会话状态层」：
1. hermes_state_common.py：sessions/messages/session_model_usage/schema_version 表结构。
2. hermes_state.py：SessionDB（sqlite3+WAL，mixin 组合）——append_message/get_messages/add_usage/usage_totals。
3. hermes_state_search.py：SessionSearchMixin——FTS5 搜索（建表后回填存量消息，触发器同步新增）。
中文注释讲清：为什么 mixin、为什么 WAL、为什么回填；中文子词弱匹配注明已知限制。
验收：写 2 条消息→搜索命中；pytest 通过。
```

---

## 项目结构

```
hermes-repro-build/
├── agent/           # Agent 核心层（38 个文件）
│   ├── transports/  # 传输层抽象
│   └── ...          # 适配器、安全、计费、技能等
├── tools/           # 工具层（35 个文件）
│   └── ...          # 浏览器、安全、记忆、TODO 等
├── gateway/         # 网关层（8 个文件）
│   └── platforms/   # 平台适配器
├── cron/            # 定时任务（4 个文件）
├── tui/             # TUI 界面（3 个文件）
├── tui_gateway/     # TUI 网关（3 个文件）
├── acp/             # ACP 协议（2 个文件）
├── acp_adapter/     # ACP Adapter（2 个文件）
├── cli/             # CLI 入口（2 个文件）
├── hermes_cli/      # Hermes CLI 子命令
├── tests/           # 测试（34 个文件）
├── 项目拆解/        # 31 篇文档
└── scripts/         # 辅助脚本
```

---

## 与生产版对比

| 维度 | 生产版 | 复现版 | 覆盖率 |
|------|--------|--------|--------|
| Agent 核心文件 | 140 | 38 | 27% |
| Gateway 平台适配 | 20 | 6 | 30% |
| 工具文件 | 124 | 35 | 28% |
| TUI Gateway | 27 | 3 | 11% |
| ACP Adapter | 11 | 2 | 18% |
| **总计** | **580** | **150** | **26%** |

> 复现版保留了所有核心架构设计，以 1/4 的代码量实现了可运行的完整功能。

---

*最后更新：2026-08-23 | 48 commits, 193 tests, 150 Python files*
