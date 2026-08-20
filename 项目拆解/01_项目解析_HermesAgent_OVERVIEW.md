# 01 项目解析_HermesAgent_OVERVIEW

> Hermes Agent v0.20.4（Nous Research 出品）——「自我改进型 AI 代理」monorepo 全解析。
> 本文档是整套拆解文档的入口：先讲整体架构，再逐一拆模块，末尾附完整模块导航与角色化学习路径。

---

## 一、项目是什么

Hermes Agent 是一个**自带学习闭环的 AI 代理**：它从使用经验中创建技能（skills）、在使用中持续改进技能、主动把知识持久化到记忆、能搜索自己过去的对话，并跨会话构建对你的用户画像。它不绑定在你的笔记本上——可以跑在 $5 的 VPS、GPU 集群或无服务器环境，通过 Telegram/Discord/Slack/WhatsApp/Signal 与它对话。

版本信息：`v0.20.4`（pyproject.toml），MIT 协议，单仓库（monorepo）结构。

## 二、技术栈总览

| 层 | 技术 | 位置 |
|---|---|---|
| 核心运行时 | Python ≥3.11 且 <3.14 | `run_agent.py`、`agent/` |
| 交互 CLI | Python + prompt_toolkit + rich + fire | `cli.py`、`hermes_cli/` |
| 终端 TUI | TypeScript + React + Ink（自制渲染库） | `ui-tui/` |
| 消息网关 | Python asyncio（多平台适配器） | `gateway/` |
| Web 仪表盘 | React + Vite + FastAPI（服务端） | `web/` + `hermes_cli/web_routers/` |
| 桌面应用 | Electron（桌面壳）+ Tauri（引导安装器） | `apps/desktop`、`apps/bootstrap-installer` |
| 原生扩展 | Rust（SQLite FTS5 中文分词器） | `native/fts5_cjk` |
| 依赖管理 | uv（精确锁定，`uv.lock`） | 根目录 |
| 包管理/测试 | pyproject.toml extras + pytest + vitest | 根目录、`tests/` |

## 三、整体架构

### 3.1 分层视图

```
┌─────────────────────────────────────────────────────────────────────┐
│                          用户入口层                                  │
│  CLI (cli.py)    TUI (ui-tui)    Web仪表盘 (web)   桌面App (apps)    │
│                             网关 (gateway)                          │
│         Telegram / Discord / Slack / WhatsApp / Signal / QQ / 微信  │
└───────────────────────────────┬─────────────────────────────────────┘
                                │
┌───────────────────────────────▼─────────────────────────────────────┐
│                       命令行调度层 hermes_cli/                        │
│  main → 子命令分发（40+ 子命令：model/tools/gateway/cron/doctor…）     │
│  web_routers/（FastAPI 仪表盘后端） observability/（指标遥测）          │
└───────────────────────────────┬─────────────────────────────────────┘
                                │
┌───────────────────────────────▼─────────────────────────────────────┐
│                       核心代理引擎 agent/ + run_agent.py             │
│  主循环（工具调用循环）  LLM 传输层（transports/）                    │
│  模型适配器（Anthropic/Bedrock/Azure/Codex/OpenAI）                   │
│  工具执行  →  session 状态持久化（hermes_state*.py）                  │
│  记忆/技能/搜索  上下文压缩（trajectory_compressor.py）               │
└───────────────────────────────┬─────────────────────────────────────┘
                                │
┌───────────────────────────────▼─────────────────────────────────────┐
│                       能力插件层（可选加载）                          │
│  tools/（124 个工具文件） plugins/（18 个内建插件）                    │
│  skills/（485 个技能） optional-skills/ optional-mcps/               │
│  cron/（定时任务） providers/（模型提供商注册）                        │
└─────────────────────────────────────────────────────────────────────┘
```

### 3.2 一次对话的数据流（以 CLI 为例）

```
用户输入
  → cli.py（prompt_toolkit 渲染）→ 发到 session 队列
  → run_agent.py 主循环：组装消息 → 调 LLM（agent/transports/）
  → LLM 返回工具调用 → toolsets.py 分发到具体工具（tools/）
  → 工具执行结果回填 → 写回 hermes_state.py（SQLite 会话库）
  → 完成本轮（可触发：技能创建 / 记忆 nudge / 上下文压缩）
```

### 3.3 核心设计理念（读代码前先懂这 5 条）

1. **学习闭环**（README 第一卖点）：复杂任务后自动沉淀技能（skills/）、记忆持久化（memory 工具 + 定期 nudge）、FTS5 会话搜索（hermes_state_search.py 114KB）——系统越用越懂你。
2. **精确锁依赖（exact pin）**：所有直接依赖 `==X.Y.Z` 无范围。起因是 2026-05-12 Mini Shai-Hulud 蠕虫污染 PyPI mistralai 包——精确锁让新版本只能通过官方更新进入用户环境（pyproject.toml 有完整注释）。
3. **懒加载 extras**：provider 专属依赖（anthropic、firecrawl、edge-tts…）全部进 extras + `tools/lazy_deps.py` 按需安装——核心依赖小 = 供应链攻击面小。
4. **双入口**：`hermes`（CLI/TUI/子命令，`hermes_cli.main:main`）与 `hermes-agent`（无界面代理运行，`run_agent:main`）；另有 `hermes-acp`（ACP 协议服务器，`acp_adapter.entry:main`）。
5. **七种终端后端**：本地 / Docker / SSH / Singularity / Modal / Daytona / Vercel Sandbox——同一个 agent 可以跑在任何地方。

## 四、模块一览表

| # | 模块 | 目录/文件 | 规模 | 职责一句话 |
|---|---|---|---|---|
| 03 | 核心运行时 | `run_agent.py` + `agent/` | 9053 行 + 195 文件 | 代理主循环、LLM 传输、模型适配、工具调度 |
| 04 | 命令行入口 | `cli.py` + `hermes_cli/` | 20767 行 + 288 文件 | 交互 CLI、40+ 子命令、仪表盘后端路由 |
| 05 | 状态与记忆 | `hermes_state*.py` | ~19K 行 | 会话持久化（SQLite）、FTS5 全库搜索、状态移植 |
| 06 | 消息网关 | `gateway/` | 94 文件 | 统一对接 9+ 消息平台，一个进程拉全部平台 |
| 07 | 工具系统 | `tools/` + `toolsets.py` + `model_tools.py` | 124 文件 + 1083 + 1641 行 | 40+ 工具、工具集分组、终端后端抽象 |
| 08 | 插件系统 | `plugins/` | 342 文件 | 插件注册/存储/生命周期 + 18 个内建插件 |
| 09 | 技能系统 | `skills/` + `optional-skills/` | 485 + 555 文件 | 程序性记忆：运行时创建/改进/调用技能 |
| 10 | 定时任务 | `cron/` | 13 文件 | 自然语言调度、跨平台投递、健康监控 |
| 11 | 模型提供商 | `providers/` + `agent/*adapter*` | 3 + 若干文件 | 任意模型即插即用，`hermes model` 切换 |
| 12 | 终端 TUI | `ui-tui/` + `tui_gateway/` | 474 + 27 文件 | 沉浸式终端 UI（Ink/React），替代裸 CLI |
| 13 | Web 仪表盘 | `web/` + `hermes_cli/web_routers/` | 184 文件 | 浏览器管理会话/技能/模型/系统 |
| 14 | 桌面应用 | `apps/desktop` + `apps/bootstrap-installer` | 1946 文件 | Electron 桌面壳 + Tauri 引导安装器 |
| 15 | 原生与协议 | `native/fts5_cjk` + `acp_adapter/` + `mcp_serve.py` | 5 + 11 + 1060 行 | Rust 中文分词、ACP 标准协议、MCP 服务器 |
| 16 | 测试与工程化 | `tests/` + `scripts/` + `.github/` + `evals/` | 3180 测试文件 | pytest/vitest 测试、CI、可观测性、评估 |

> 另有一组根目录研究工具：`batch_runner.py`（批量轨迹生成）、`trajectory_compressor.py`（轨迹压缩——为下一代工具调用模型训练准备数据）、`mini_swe_runner.py`（SWE 基准跑批）、`hermes_bootstrap.py`（首次启动引导）。

## 五、目录结构树（精简版）

```
hermes-agent-main/
├── cli.py                    # 交互式 CLI（2 万行）
├── run_agent.py              # 代理主循环（9 千行）
├── hermes_state*.py          # 会话状态/搜索/迁移（5 个文件，~1.9 万行）
├── model_tools.py            # 模型相关工具注册（1641 行）
├── toolsets.py               # 工具集定义与分发（1083 行）
├── trajectory_compressor.py  # 上下文/轨迹压缩（1598 行）
├── mcp_serve.py              # MCP 服务器（1060 行）
├── batch_runner.py           # 批量轨迹生成（1330 行）
├── agent/                    # 核心引擎：transports/ 传输层、secret_sources/ 密钥源、
│                             #   verify/ 工具验证、monitoring/ 遥测、pet/ 桌宠、lsp/
├── hermes_cli/               # CLI 骨架：main.py、subcommands/（40+）、web_routers/（仪表盘）
├── gateway/                  # 消息网关：platforms/（9+ 平台）、relay/、builtin_hooks/
├── tools/                    # 124 个工具：browser_*、terminal、file、clarify、delegation…
├── plugins/                  # 插件框架 + 18 个内建插件（kanban/memory/image_gen/web…）
├── cron/                     # 定时调度器
├── providers/                # 模型提供商注册（base.py）
├── skills/  optional-skills/ # 内建技能 + 可选技能（共 1040 个技能文件）
├── ui-tui/  tui_gateway/     # TypeScript TUI + Python 桥
├── web/                      # React/Vite 仪表盘前端
├── apps/                     # desktop（Electron）/ bootstrap-installer（Tauri）/ shared
├── native/fts5_cjk           # Rust 实现的 SQLite FTS5 中文分词器
├── acp_adapter/              # ACP（Agent Client Protocol）服务器适配
├── tests/  tests-js/         # Python + JS 测试（3180 文件）
├── evals/                    # 评估脚本
├── scripts/                  # CI/沙箱/工具性能基准等工程脚本
├── docs/                     # 设计文档、RFC、安全说明
├── pyproject.toml            # 包定义 + extras + 精确锁依赖
└── hermes                    # 启动器（等价于 hermes_cli.main:main）
```

## 六、规模统计（实测）

| 指标 | 数值 |
|---|---|
| 根目录 Python 源码 | 约 60,000 行（单 cli.py 就 2 万行） |
| 工具文件 | 124 个 |
| 内建插件 | 18 个 |
| 技能文件 | 485 + 555（可选） |
| 测试文件 | 3,180（Python）+ JS 测试 |
| 消息平台适配 | Telegram/Discord/Slack/WhatsApp/Signal/QQ/微信/企业微信/元宝/Matrix 等 |
| 模型提供方 | Nous Portal/OpenRouter/OpenAI/Anthropic/Bedrock/Azure 等 10+ |

## 七、核心代码速览（入门三块）

### 7.1 入口 `hermes`（根目录脚本，全文 7 行）

```python
#!/usr/bin/env python3
if __name__ == "__main__":
    from hermes_cli.main import main
    main()
```

### 7.2 pyproject.toml 入口点定义

```toml
[project.scripts]
hermes = "hermes_cli.main:main"      # 命令行/子命令入口
hermes-agent = "run_agent:main"      # 无界面代理入口
hermes-acp = "acp_adapter.entry:main" # ACP 协议服务器入口
```

### 7.3 版本约束要点

```toml
requires-python = ">=3.11,<3.14"   # <3.14 是承重墙：Rust 传递依赖（pydantic-core）尚无 cp314 wheel
```

---

## 八、📚 模块导航（本项目所有拆解文档目录）

> 按用户文档惯例：不设独立导航页，导航统一放在项目解析文档末尾。

### 8.1 按实体模块

| 序号 | 文档 | 内容 |
|---|---|---|
| 01 | [01_项目解析_HermesAgent_OVERVIEW.md](./01_项目解析_HermesAgent_OVERVIEW.md) | 本文档：整体架构 + 模块一览 + 导航 |
| 02 | [02_复现指南_REPRODUCE.md](./02_复现指南_REPRODUCE.md) | 从零复现：环境 → 安装 → 配置 → 运行 → 测试（已验证） |
| 03 | [03_核心运行时_AGENT.md](./03_核心运行时_AGENT.md) | 主循环、LLM 传输层、模型适配器 |
| 04 | [04_命令行入口_CLI.md](./04_命令行入口_CLI.md) | cli.py、hermes_cli 子命令体系 |
| 05 | [05_状态与记忆_STATE.md](./05_状态与记忆_STATE.md) | SQLite 会话库、FTS5 搜索、状态迁移 |
| 06 | [06_消息网关_GATEWAY.md](./06_消息网关_GATEWAY.md) | 多平台消息接入、投递、钩子 |
| 07 | [07_工具系统_TOOLS.md](./07_工具系统_TOOLS.md) | 工具注册、工具集、终端后端 |
| 08 | [08_插件系统_PLUGINS.md](./08_插件系统_PLUGINS.md) | 插件框架与 18 个内建插件 |
| 09 | [09_技能系统_SKILLS.md](./09_技能系统_SKILLS.md) | 技能生命周期、agentskills.io 标准 |
| 10 | [10_定时任务_CRON.md](./10_定时任务_CRON.md) | 调度器、任务执行、健康监控 |
| 11 | [11_模型提供商_PROVIDERS.md](./11_模型提供商_PROVIDERS.md) | 提供商注册、模型热切换 |
| 12 | [12_终端界面_TUI.md](./12_终端界面_TUI.md) | Ink/React TUI、tui_gateway 桥 |
| 13 | [13_Web仪表盘_WEB.md](./13_Web仪表盘_WEB.md) | React 前端 + FastAPI 后端路由 |
| 14 | [14_桌面应用_DESKTOP.md](./14_桌面应用_DESKTOP.md) | Electron 壳 + Tauri 安装器 |
| 15 | [15_原生与协议_NATIVE_ACP.md](./15_原生与协议_NATIVE_ACP.md) | Rust 分词器、ACP、MCP 服务器 |
| 16 | [16_测试与工程化_TESTS.md](./16_测试与工程化_TESTS.md) | 测试体系、CI、评估、可观测性 |
| 18 | [18_复现环境_ENV.md](./18_复现环境_ENV.md) | 环境档案：依赖策略、extras、本机实测、维护手册 |
| 19 | [19_项目拆解提示词_PROMPT.md](./19_项目拆解提示词_PROMPT.md) | 完整拆解提示词（复制即用）+ 本次复盘 |
| 20 | [20_逐步重现_STEPBYSTEP.md](./20_逐步重现_STEPBYSTEP.md) | git 提交式逐步重现：10 步 + 每步模块生成提示词 |

### 8.2 按学习路径（角色化）

**新手路径（0 → 能用）**
1. [02_复现指南_REPRODUCE.md](./02_复现指南_REPRODUCE.md) — 照做即可跑起来
2. [01_项目解析_HermesAgent_OVERVIEW.md](./01_项目解析_HermesAgent_OVERVIEW.md) — 知道系统长什么样
3. [04_命令行入口_CLI.md](./04_命令行入口_CLI.md) — 天天打交道的入口
4. [07_工具系统_TOOLS.md](./07_工具系统_TOOLS.md) — 理解 agent 靠什么干活

**开发者路径（能改 → 能扩展）**
1. [03_核心运行时_AGENT.md](./03_核心运行时_AGENT.md) — 主循环是灵魂
2. [05_状态与记忆_STATE.md](./05_状态与记忆_STATE.md) — 数据怎么落盘怎么搜
3. [06_消息网关_GATEWAY.md](./06_消息网关_GATEWAY.md) — 想接新平台先读它
4. [08_插件系统_PLUGINS.md](./08_插件系统_PLUGINS.md) — 扩展系统的方式
5. [09_技能系统_SKILLS.md](./09_技能系统_SKILLS.md) — 学习闭环的核心
6. [16_测试与工程化_TESTS.md](./16_测试与工程化_TESTS.md) — 改了怎么验证

**架构师路径（吃透设计）**
1. 以上全部，但按数字序阅读（01 → 16）
2. [15_原生与协议_NATIVE_ACP.md](./15_原生与协议_NATIVE_ACP.md) — 标准协议与原生细节
3. [10_定时任务_CRON.md](./10_定时任务_CRON.md) + [11_模型提供商_PROVIDERS.md](./11_模型提供商_PROVIDERS.md)
4. [12_终端界面_TUI.md](./12_终端界面_TUI.md) + [13_Web仪表盘_WEB.md](./13_Web仪表盘_WEB.md) + [14_桌面应用_DESKTOP.md](./14_桌面应用_DESKTOP.md) — 三端 UI 的关系
5. 对比研究：`docs/rfcs/`（插件架构教训、配置状态桥接）与 `docs/design/`

### 8.3 按任务速查

| 想做什么 | 读哪篇 |
|---|---|
| 从零装一个能用的 Hermes | 02 |
| 接一个新的消息平台 | 06 |
| 写一个新工具 | 07 |
| 写一个新插件 | 08 |
| 写一个新技能 | 09 |
| 换模型/接自有端点 | 11 |
| 跑测试/上 CI | 16 |