# 17 拆解过程记录_PROCESS_LOG

> 本次「Hermes Agent 项目拆解」全过程的执行记录：方法、时间线、踩坑、验证结果与交付清单。用于复盘与复用。

## 一、任务背景

- **时间**：2026-08-20（会话起始）
- **目标**：拆解 `H:\ai_project\hermes-agent-main`（Hermes Agent v0.20.4，Nous Research 出品），输出：整体+模块架构、按模块拆分详解、一步步复现指南、代码与模块作用详解。
- **用户附加要求**：将整个过程记录保存到当前项目下（本文档）。

## 二、执行方法

1. **技能加载**：`zw_system-decomposition-with-docs`（拆解方法论）+ `zw_technical-module-documentation`（模块文档结构：优点/缺点/优化方向三件套）。
2. **摸底**：目录树、du 规模、文件计数、pyproject.toml（依赖与入口点）、README.md、各模块 grep 核心 class/def。
3. **架构提炼**：分层视图（用户入口 → CLI 调度 → 核心引擎 → 能力插件层）+ 一次对话数据流 + 5 条核心设计理念。
4. **文档生产**：01/02 主笔 + 3 子代理并行写 14 篇模块文档（按 max_concurrent_children=3）。
5. **实测复现**：uv venv + `pip install -e ".[dev]"` + 冒烟导入测试。
6. **验收**：文件存在性、七节结构、末尾无导航、链接有效性。

## 三、时间线

| 步骤 | 内容 | 结果 |
|---|---|---|
| 1 | 加载 2 个拆解技能 + 顶层结构摸底 | ✅ |
| 2 | 目录规模统计（agent 6.6M/195 文件、tests 37M/3180 文件等） | ✅ |
| 3 | 读 README + pyproject 依赖/入口点 | ✅ 确认 3 入口：hermes/hermes-agent/hermes-acp |
| 4 | 写 01_项目解析（架构+模块表+导航） | ✅ 16KB |
| 5 | 启动实测复现（uv venv + install） | ⚠️ 两次失败后成功（见踩坑） |
| 6 | 委派 3 子代理写 14 篇模块文档 | ⚠️ 429 限流中断，仅 4 篇落盘 |
| 7 | 主笔补齐 10 篇缺失文档（03/04/05/06/09/10/11/14/15/16） | ✅ |
| 8 | 写 02_复现指南 + 17_过程记录 | ✅ |
| 9 | 文档验收（结构/链接） | 进行中 |

## 四、踩坑记录（可复用）

### 4.1 uv 不认 MSYS 路径（严重）

- **现象**：`uv venv /h/ai_project/hermes-repro-venv` 在 `H:\h\ai_project\` 下创建了双 h 目录（uv 把 `/h/...` 当相对盘符路径）。
- **原因**：uv 是 Windows 原生 exe，MSYS 路径转换对它不生效。
- **解法**：一律用 `H:/ai_project/...`（Windows 原生正斜杠）传路径。
- **记忆**：已写入长期记忆（Memory）。

### 4.2 子代理 429 限流

- **现象**：3 个并行子代理全部在写完 1-2 篇后遭遇 `HTTP 429 FreeUsageLimitError`，最终只落盘 4/14 篇。
- **教训**：批量委派写文档时，子代理数量 × 单篇读码量会快速打满免费额度；关键文档主笔写更稳。
- **解法**：主笔补齐，子代理产物保留（质量达标）。

### 4.3 后台安装进程丢失

- **现象**：后台 install 进程在模型切换（deepseek-v4-flash）后 `not_found`，venv 建好但依赖未装。
- **解法**：重跑 install（复用已有 venv），notify_on_complete 等待。

### 4.4 Python 版本上限

- pyproject `requires-python = ">=3.11,<3.14"`：3.14 会被 uv 直接拒绝（Rust 传递依赖无 cp314 wheel），本机 3.11.5 正确。

### 4.5 会话环境 PYTHONPATH 污染（严重，防假阳性）

- **现象**：`import openai` 返回 `C:\Users\86186\AppData\Local\hermes\hermes-agent\venv\...`——装到了**已安装 Hermes 自己的 venv**，而不是复现 venv。
- **原因**：Hermes 桌面会话环境注入了 `PYTHONPATH=C:\Users\86186\AppData\Local\hermes\hermes-agent;C:\...\venv\Lib\site-packages`，其优先级高于 venv 的 site-packages。
- **后果**：冒烟测试假阳性（DEPS_OK 但实际啥也没装）；曾误判「惰性 import 设计好」。
- **解法**：任何隔离 venv 冒烟测试前必须 `unset PYTHONPATH`；验证时打印 `import 包.__file__` 确认来源。

### 4.6 镜像缺 upload date + uv exclude-newer（uv 路线死刑）

- **现象**：阿里/清华/腾讯镜像元数据缺 upload date 字段，uv 报 `No solution found: openai==2.24.0`。
- **机制**：项目带 uv.lock 时 uv 自动启用 exclude-newer；缺 upload date 的包被赋予「=cutoff」的上传时间，永远不满足「strictly before cutoff」→ 必被过滤。`--exclude-newer 2099` 也救不了（cutoff 相等仍被排）。挪走 uv.lock 后仍出现时间戳（来源未完全定位，疑似 uv 缓存）。
- **解法**：镜像场景放弃 uv，改用 pip（pip 无 exclude-newer 机制）。

### 4.7 uv venv 默认无 pip

- **现象**：`python -m pip` 报 `No module named pip`。
- **原因**：uv 创建的 venv 默认不装 pip（uv 推荐用 uv 管包）。
- **解法**：`uv pip install pip --python <venv>` 先装 pip。

### 4.8 最终可行方案（本机实测通过）

```
unset PYTHONPATH
uv pip install pip --python "H:/ai_project/hermes-repro-venv/Scripts/python.exe"
"H:/ai_project/hermes-repro-venv/Scripts/python.exe" -m pip install -e ".[dev]" -i https://mirrors.aliyun.com/pypi/simple/
```

### 4.9 用户重跑 uv venv 清空 venv（事故）

- **现象**：用户按指南正文（旧 uv 写法）操作，在已建成 venv 目录里重跑 `uv venv "H:/ai_project/hermes-repro-venv"`，site-packages 从 60+ 包变成 3 个，pip 和 hermes.exe 全消失。
- **机制**：`uv venv` 在已存在的 venv 目录上执行 = 清空重建，不是跳过。
- **教训**：指南正文必须是实测可行路径（pip 方案），不可保留未验证的 uv 写法；venv 建一次只建一次。
- **修复**：重跑 4.8 方案即可（后台已完成）。

### 5. 实测验证（复现版扩展阶段，2026-08-20）

| 检查项 | 状态 | 说明 |
|---|---|---|
| pytest 全量通过 | ✅ | 180 passed in 19.02s |
| Agent 核心层 | ✅ | 10 个新文件（rate_limit/credential_pool/memory/error_classifier/prompt_cache/context_engine/context_compressor/tool_executor/subagent_lifecycle/system_prompt） |
| 网关层 | ✅ | 2 个新文件（platform_registry/weixin） |
| 工具层 | ✅ | 3 个新文件（terminal_tool/code_execution_tool/delegate_tool） |
| TUI Gateway | ✅ | 2 个新文件（transport/methods） |
| ACP Adapter | ✅ | 1 个新文件（core） |
| 测试覆盖 | ✅ | 28 个新测试（test_commit17a/17b/17c/18a） |
| Python 文件总数 | — | 95 个（含测试），62 个核心代码 |
| 文档更新 | ✅ | 03/06/07/12/15 已补充，21 新增 |

### 6. 最终验收（2026-08-20）

```bash
cd /h/ai_project/hermes-repro-build
unset PYTHONPATH
H:/ai_project/hermes-repro-venv/Scripts/python.exe -m pytest tests/ -q
# 结果：180 passed in 19.02s, EXIT=0
```

**git 状态**：29 commits，工作区干净。

**硬约束**（用户 2026-08-20 明确）：搭建复现/测试环境不得影响已有电脑环境（已装 Hermes、anaconda、系统 Python、全局配置）。

| 检查项 | 状态 | 说明 |
|---|---|---|
| 安装目标 | ✅ | 全部限定 `H:/ai_project/hermes-repro-venv`（独立 venv） |
| 解释器指定 | ✅ | 每条命令显式 `--python` / `-m pip` 指定复现 venv 解释器 |
| anaconda base | ✅ | 零写入 |
| 已装 Hermes venv | ✅ | 无新增包；仅有 Hermes 主程序自身运行产生的 `.pyc` 缓存 |
| 已装 Hermes 配置 | ✅ | config.yaml/cron/memories 的今日改动是主程序自身运行产物 |
| 会话环境变量 | ✅ | `UV_DEFAULT_INDEX` 等临时变量已 unset |
| 全局配置文件 | ✅ | 未创建/修改任何 uv/pip 全局配置（`~/.config/uv`、`%APPDATA%\uv` 均不存在） |

**注意事项**：Hermes 桌面会话注入的 `PYTHONPATH` 指向已装 Hermes——在隔离 venv 里跑任何 python 前必须 `unset PYTHONPATH`，否则 import/构建可能命中已装环境。

## 六、交付清单

| 文件 | 状态 | 说明 |
|---|---|---|
| 01_项目解析_HermesAgent_OVERVIEW.md | ✅ 主笔 | 整体架构 + 模块一览 + 导航（末尾） |
| 02_复现指南_REPRODUCE.md | ✅ 主笔 | 实测步骤（结果待回填） |
| 03_核心运行时_AGENT.md | ✅ 主笔补齐 + 扩展 | 新增 rate_limit/credential_pool/memory/error_classifier/prompt_cache/context_engine/context_compressor/tool_executor/subagent_lifecycle/system_prompt |
| 04_命令行入口_CLI.md | ✅ 主笔补齐 | cli.py + hermes_cli/ |
| 05_状态与记忆_STATE.md | ✅ 主笔补齐 | hermes_state*.py |
| 06_消息网关_GATEWAY.md | ✅ 主笔补齐 + 扩展 | 新增 platform_registry/weixin |
| 07_工具系统_TOOLS.md | ✅ 子代理（质量达标）+ 扩展 | 新增 terminal_tool/code_execution_tool/delegate_tool |
| 08_插件系统_PLUGINS.md | ✅ 子代理（质量达标） | 7 节齐全 |
| 09_技能系统_SKILLS.md | ✅ 主笔补齐 | skills/ + curator |
| 10_定时任务_CRON.md | ✅ 主笔补齐 | cron/ |
| 11_模型提供商_PROVIDERS.md | ✅ 主笔补齐 | providers/ |
| 12_终端界面_TUI.md | ✅ 子代理（质量达标）+ 扩展 | 新增 tui_gateway transport/methods |
| 13_Web仪表盘_WEB.md | ✅ 子代理（质量达标） | web/ + web_routers/ |
| 14_桌面应用_DESKTOP.md | ✅ 主笔补齐 | apps/ |
| 15_原生与协议_NATIVE_ACP.md | ✅ 主笔补齐 + 扩展 | 新增 acp_adapter/core |
| 16_测试与工程化_TESTS.md | ✅ 主笔补齐 | tests/ + CI |
| 17_拆解过程记录_PROCESS_LOG.md | ✅ 本文 + 扩展 | 新增实测验证章节 |
| 18_复现环境_ENV.md | ✅ 主笔 | 环境档案（依赖策略/extras/实测/维护），2026-08-20 |
| 21_复现版扩展模块.md | ✅ 本轮新增 | 综合文档：15 个新模块详解 |

## 七、实测验证状态

- [x] 代码事实核验：所有文档引用的类/函数/行号均来自真实 grep（如 `run_agent.py:412 class AIAgent`、`hermes_state.py:3093 class SessionDB`、`cron/scheduler.py:649 try_register_running_job`）
- [x] 依赖安装 + 冒烟测试：最终方案 `unset PYTHONPATH + uv 装 pip + pip 阿里源 install -e ".[dev]"` 成功（60+ 包，含 hermes-agent-0.20.4）
- [x] 02 文档回填实测输出：`hermes version` 正常、核心模块导入 OK、`pytest tests/test_project_metadata.py` → 7 passed
- [x] 环境隔离核查：复现 venv 独立，已装 Hermes / anaconda / 全局配置零污染
- [x] 事故修复：4.9 用户重跑 uv venv 清空 venv 后，按 4.8 方案重建并复验 → `ALL_VERIFIED`（hermes version 正常 + 7 passed in 1.17s）
- [x] 全库整理：17 篇文档运行示例统一为 `hermes.exe`（PowerShell/git-bash 通用），残留 uv 安装命令清零（2026-08-20）
- [x] **运行示例全量真实验证**（2026-08-20）：对全部文档「七、运行/使用示例」逐条 grep + 实测。修正 4 处编造/错误 API：03 `handle_turn`→`chat()`（run_agent.py:8810）；05 `add_user_message/search/export_state`→`append_message/search_messages/export_session`（hermes_state.py:9267 / search:1414 / portability:266，实测 SessionDB 无参构造跑通）；11 `model --list` 不存在→改为交互模式+真实参数（--refresh/--portal-url 等）；15 `mcp_serve.py --help` 无效（无 argparse）→改直接启动说明。验证通过无需修改：07/08/10/12/13/16 等（resolve_toolset、plugin_data_dir、cron create(alias add)、hermes --tui、dashboard --no-open/--skip-build/--stop、tui_gateway session.list）。

## 八、给下次拆解的清单

1. 拆解前先 grep 核心 class/def 建「符号表」，写作时引用不猜。
2. uv 路径一律 `H:/...` 原生形式（Windows）。
3. 批量文档：主笔写核心 2 篇，子代理写外围，数量 ≤3 且每篇限时，防 429。
4. 用户惯例：序号_中文名_EnglishName.md；模块文档必须有 优点/缺点/优化方向；导航只在 01 末尾；文件末尾无导航。
5. 验收四步：文件存在 → 七节结构 → 末尾无导航 → 01 导航表已收录。