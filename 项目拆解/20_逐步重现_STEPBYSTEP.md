# 20 逐步重现_STEPBYSTEP

> 像 git 提交历史一样**一步步重现 Hermes Agent**：从空目录开始，按 10 个「提交」逐步构建——每步是一个可运行的里程碑。
> 逐步都配「模块生成提示词」：把该步粘贴给 AI，即可生成对应模块代码。
> 用途：新手按此路径从零理解+重建项目；也给「复现式学习」提供可复用提示词库。

## 零、重现路径总览（10 次提交）

```
空目录 → ①骨架 → ②状态层 → ③提供商层 → ④核心引擎 → ⑤工具系统 → ⑥CLI
      → ⑦技能系统 → ⑧网关 → ⑨定时任务 → ⑩扩展（TUI/Web/插件）
```

依赖方向严格自底向上：**先有地基（能存）→ 再有能力（能调模型）→ 才有智能（工具循环）→ 才有入口（CLI）→ 才有生态（技能/网关/定时）**。每步都能跑、能验证，失败范围小。

## 一、Commit 1：项目骨架（地基）

**目标**：空目录变成一个「能 import、能跑脚本」的 Python 包。
**要建**：`pyproject.toml`（依赖 + 入口）、`hermes_logging.py`、`hermes_time.py`、`hermes_constants.py`、`utils.py`、`hermes/` 空包。
**为什么先这个**：日志/时间/常量是三块最底层公共设施，所有上层模块都依赖；入口定义（`[project.scripts]`）决定命令怎么暴露。
**验收**：`python -c "import hermes_logging, hermes_time; print('ok')"` + `pytest` 能跑（哪怕 0 测试）。

### 📝 模块生成提示词（Commit 1）

```text
在空目录 <路径> 创建一个 Python 项目骨架（Hermes Agent 的第一步）：
1. pyproject.toml：name=hermes-agent、requires-python=">=3.11,<3.14"、
   依赖最小集（logging 用标准库、时间用 tzdata 兜底）、
   [project.scripts] 预留 hermes = "hermes_cli.main:main"（本步可不实现）。
2. hermes_logging.py：统一日志配置（格式/控制台+文件双输出/轮转）。
3. hermes_time.py：时间戳与时区工具函数。
4. hermes_constants.py：全局常量模块（空骨架 + 3 个示例常量）。
5. utils.py：通用工具函数（字符串/路径类 2-3 个）。
验收：python -c 能 import 全部模块；文件头加中文注释说明模块作用与设计原因。
规则：纯 Python 标准库；不写业务逻辑；每个文件 <150 行。
```

## 二、Commit 2：状态层（能存能查）

**目标**：会话数据落 SQLite——消息/会话/用量表 + 增删查 + FTS5 搜索雏形。
**要建**：`hermes_state_common.py`（表结构）、`hermes_state.py`（SessionDB + mixin）、`hermes_state_search.py`（search_messages）。
**为什么这个顺序**：没有持久化，后面所有模块（引擎/网关/cron）都无从记录——状态层是「记忆」的地基。
**验收**：`SessionDB()` → `append_message` → `search_messages` 返回结果（实测命令见 05 文档）。

### 📝 模块生成提示词（Commit 2）

```text
为 <路径> 实现「会话状态层」（Hermes 的第二步）：
1. hermes_state_common.py：SQLite 表结构——sessions（会话元数据）、
   messages（消息含角色/内容/工具调用）、session_model_usage（用量）、
   schema_version（版本）。用 CREATE TABLE IF NOT EXISTS。
2. hermes_state.py：SessionDB 类（sqlite3 + WAL），方法：
   append_message(session_id, role, content, ...) / get_messages(session_id) /
   usage_totals()；用 mixin 组合模式预留扩展点。
3. hermes_state_search.py：SessionSearchMixin——search_messages(query, limit)，
   基于 FTS5 虚拟表（中文分词可先留 TODO，注明依赖 native/fts5_cjk）。
验收：写 2 条消息 → 搜索得到 2 条；pytest 2 个用例通过。
规则：只用标准库 sqlite3；同步 API；文件头中文注释；每个文件 <400 行。
```

## 三、Commit 3：提供商层（能调 LLM）

**目标**：统一抽象接入任意模型——ProviderProfile 注册 + chat_completions 传输。
**要建**：`providers/base.py`（ProviderProfile）、`providers/__init__.py`（注册/发现）、`agent/transports/base.py`（ProviderTransport ABC）、`agent/transports/chat_completions.py`（OpenAI 兼容实现）。
**为什么这个顺序**：引擎要对话必须先有「模型通道」；传输层抽象好，后面换模型零改动。
**验收**：用真实/本地端点发一次请求拿到响应（`AIAgent` 还没建，先直接调 transport）。

### 📝 模块生成提示词（Commit 3）

```text
为 <路径> 实现「模型提供商层」（Hermes 的第三步）：
1. providers/base.py：ProviderProfile 数据类（name/默认模型/base_url/需密钥?）。
2. providers/__init__.py：register_provider / get_provider_profile / list_providers。
3. agent/transports/base.py：ProviderTransport(ABC)——抽象方法
   stream_completion(messages, tools)（返回流式事件）与非流式封装。
4. agent/transports/chat_completions.py：OpenAI 兼容实现（openai SDK 或 httpx），
   支持 tools 参数（工具调用协议）。
验收：mock 或本地端点（如 http://localhost:30000/v1）发一条消息拿到回复。
规则：传输层不掺业务；文件头中文注释说明「为什么抽象传输层」；每文件 <300 行。
```

## 四、Commit 4：核心引擎（会对话）

**目标**：AIAgent 主循环——思考→工具调用→回填→再思考，直到模型停。
**要建**：`run_agent.py`（AIAgent + main）。
**为什么这个顺序**：状态和传输都就绪，主循环把它们串起来——这是「agent」之所以是 agent 的一步。
**验收**：`AIAgent(provider=..., model=...).chat("你好")` 返回字符串（可用 mocket 传真实端点）。

### 📝 模块生成提示词（Commit 4）

```text
为 <路径> 实现「核心引擎主循环」（Hermes 的第四步）：
run_agent.py —— AIAgent 类：
- __init__(provider, model, api_key, base_url, max_iterations=90, session_id=None)：
  按 provider 从 providers/ 查 Profile，构造对应 transport；绑定 session 状态。
- run_conversation(user_message, stream_callback=None) -> dict：
  循环：组装消息 → transport 流式请求 → 解析内容/工具调用 →
  有工具调用则执行（先留 stub tool_registry 接口）→ 回填 → 直到无工具调用或超上限。
- chat(message) -> str：run_conversation 的薄封装，取 final_response。
- main()：fire 包装的命令行入口（--query/--model/--max-turns）。
验收：mock transport 断言「工具调用→回填→再请求」循环发生；pytest 3 个用例。
规则：主循环内不含具体工具实现（调注册表接口）；中文注释讲清循环为什么这样设计。
```

## 五、Commit 5：工具系统（会干活）

**目标**：自注册工具 + 工具集分组 + 真实工具执行。
**要建**：`tools/registry.py`（register/ToolEntry/discover）、`toolsets.py`（分组）、第一批工具（`clarify_tool.py`、`file_tools.py`）、`model_tools.py`（编排层）。
**为什么这个顺序**：引擎的工具调用循环在第 4 步已留接口，这里填上真实实现——Model 才能真的「干活」。
**验收**：注册 2 个工具 → 引擎调用 → 结果回填（跑通端到端）。

### 📝 模块生成提示词（Commit 5）

```text
为 <路径> 实现「工具系统」（Hermes 的第五步）：
1. tools/registry.py：ToolEntry（name/schema/handler/toolset）+ register()/
   get_tool()/get_tool_to_toolset_map()/discover（import 所有工具模块触发自注册）。
2. toolsets.py：TOOLSETS 静态定义（safe/web/debugging 至少 3 组）+ resolve_toolset。
3. 两个示例工具（文件末尾 registry.register(...) 自注册）：
   clarify_tool.py（向用户提问，schema 用 JSON Schema）、file_tools.py（read_file）。
4. model_tools.py：编排——get_tool_definitions(enabled_toolsets)（筛 schema 列表）
   与 dispatch(name, args)（调 handler）。
验收：注册表能列出 2 个工具；resolve_toolset('debugging') 非空；pytest 3 个用例。
规则：工具文件独立、自注册、零样板；中文注释说明「为什么自注册」。
```

## 六、Commit 6：命令行入口（会用）

**目标**：`hermes` 命令——交互对话 + 子命令体系。
**要建**：`hermes_cli/main.py`（argparse 树 + cmd_chat + 3 个子命令）、`cli.py`（prompt_toolkit 对话循环：支持 /model /new）。
**为什么这个顺序**：引擎+工具可用后，需要一个人类入口；CLI 是调试引擎最直接的工具。
**验收**：`python -m hermes_cli.main version` 输出版本；`hermes` 交互能对话（连真实端点）。

### 📝 模块生成提示词（Commit 6）

```text
为 <路径> 实现「命令行入口」（Hermes 的第六步）：
1. hermes_cli/main.py：argparse 命令树——version/config/model/chat 4 个子命令，
   cmd_chat 进入交互循环；main() 为入口（与 pyproject [project.scripts] 对齐）。
2. cli.py：prompt_toolkit 交互——多行输入、/model <provider:model> 切换模型
   （调 AIAgent.switch_model）、/new 重置会话（调 reset_session_state）、
   流式渲染回复（用 run_conversation 的 stream_callback）。
验收：python -m hermes_cli.main version 正常；/model 与 /new 命令可交互。
规则：交互逻辑在 cli.py，业务在引擎（转发不复制实现）；中文注释注明
   「为什么 CLI 保持薄层」。
```

## 七、Commit 7：技能系统（会学习）

**目标**：SKILL.md 技能 + 触发加载 + 简单 curator（用后改进）。
**要建**：`skills/` 目录规范（frontmatter: name/description/trigger）、`hermes_cli/subcommands/skills.py`（列表/启用）、技能加载器（注入系统提示词）。
**为什么这个顺序**：学习闭环是 Hermes 的差异化卖点，但要等主体可用后才能「在真实使用中学习」。
**验收**：放 1 个技能 SKILL.md → 加载器能发现 → prompt 注入能看到描述。

### 📝 模块生成提示词（Commit 7）

```text
为 <路径> 实现「技能系统」（Hermes 的第七步）：
1. skills/ 格式规范：SKILL.md——frontmatter(name/description/trigger) + Markdown 正文
   （步骤/命令/验证）。建 2 个示例技能（如 ascii-art、code-review）。
2. 技能加载器：扫描 skills/ 目录 → 解析 frontmatter → 建立索引
   （name→description/trigger 列表）→ 命中 trigger 时把正文注入系统提示词。
3. hermes_cli/subcommands/skills.py：list（表格显示名称/描述）/ show <name>。
验收：2 个技能被索引；注入逻辑单测通过（mock 命中/不命中）。
规则：技能=纯文本，可被 agent 读写（格式是「文档即代码」的关键）；中文注释
   「为什么用文本格式」。
```

## 八、Commit 8：消息网关（会连接）

**目标**：一个进程接平台——先接 Telegram，再抽象成平台适配器模式。
**要建**：`gateway/__init__.py`（启动/生命周期）、`gateway/platforms/base.py`（公共设施）、`gateway/platforms/telegram.py`、`gateway/delivery.py`。
**为什么这个顺序**：引擎+CLI 站稳后接平台是自然延伸；先单平台验证模式，再谈多平台。
**验收**：配 Telegram token → 启动网关 → 发消息收到回复。

### 📝 模块生成提示词（Commit 8）

```text
为 <路径> 实现「消息网关（单平台版）」（Hermes 的第八步）：
1. gateway/platforms/base.py：平台公共设施——消息归一化（收到→统一事件结构）、
   回复渲染、媒体类型判定函数。
2. gateway/platforms/telegram.py：python-telegram-bot 适配——收消息→调
   AIAgent.run_conversation→回发；错误/重试基本处理。
3. gateway/delivery.py：send(platform, chat_id, text) 投递封装。
4. gateway/__init__.py：async 主循环 + 优雅退出（KeyboardInterrupt/信号）。
验收：用测试 token 或 mock bot 断言「收到→回复」链路；pytest 2 个用例。
规则：平台差异隔离在单文件（后续加 Discord 只加一个适配器）；中文注释
   「为什么平台适配器模式」。
```

## 九、Commit 9：定时任务（会自动）

**目标**：croniter 调度 + 任务执行 + inflight 防重入。
**要建**：`cron/jobs.py`（CRUD）、`cron/scheduler.py`（调度循环 + 注册表 + sweep）、`cron/executions.py`（执行记录）、`cron add/list` 子命令。
**为什么这个顺序**：核心闭环（对话/工具/技能）全通后，无人值守自动化才有价值。
**验收**：加一个「每 5 分钟」任务 → tick 一次 → 执行记录落库 → 结果可见。

### 📝 模块生成提示词（Commit 9）

```text
为 <路径> 实现「定时任务」（Hermes 的第九步）：
1. cron/jobs.py：任务 CRUD——job 结构（name/expression/prompt/enabled），
   表达式用 croniter 校验。
2. cron/scheduler.py：调度循环——每分钟扫到期任务 → 开独立会话执行 prompt →
   结果投递；try_register_running_job（防重入）与 sweep_stale_inflight（清残留锁）。
3. cron/executions.py：每次执行记录（job_id/时间/结果）。
4. hermes_cli/subcommands/cron.py：add(list) / list / pause / run 4 个子命令。
验收：添加任务 → cron tick（手动触发）→ executions 有记录；防重入单测通过。
规则：任务=「prompt + 表达式」，执行走独立会话；中文注释「为什么防重入」。
```

## 十、Commit 10：扩展生态（会开花）

**目标**：TUI / Web 仪表盘 / 插件框架（三选一或全做，按兴趣）。
**要建**：`ui-tui/`（Ink/React TUI）、`web/`（Vite 仪表盘）、`plugins/`（插件注册+storage）——选一。
**为什么放最后**：都是「体验/扩展层」，核心逻辑已完备，按需生长。
**验收**：各端能启动并管理会话（用之前 9 步的引擎）。

### 📝 模块生成提示词（Commit 10，以 TUI 为例）

```text
为 <路径> 实现「终端 TUI」（Hermes 的第十步，选做）：
ui-tui/ —— TypeScript + Ink（或你熟悉的终端渲染库）：
1. 会话列表侧栏 + 主对话区 + 输入框（多行）。
2. 与 Python 后端进程通信：stdio JSON-RPC 桥（session.list / session.send /
   stream 事件）。
3. 流式渲染工具输出（区分用户/助手/工具三类消息样式）。
验收：npm run dev 启动 → 能开新会话 → 能对话并看到流式回复。
规则：UI 不持有业务状态（全走 RPC）；中文注释「为什么 TUI 与 CLI 并存」。
```

## 十一、每步通用验收与检查

```bash
# 每完成一步都跑：
python -m py_compile <本步新增文件>            # 语法
pytest tests/ -q                                # 回归（前几步测试必须仍绿）
python -c "import <本步模块>; print('ok')"      # 导入
```

## 十二、重现与拆解的配合

| 文档             | 用途                                  |
| -------------- | ----------------------------------- |
| 19_项目拆解提示词     | 拆解**已有**项目（读代码→写文档）                 |
| 20_本文（每步生成提示词） | 生成**新项目**（写代码→逐步构建），每步提示词即「模块生成提示词」 |
| 02_复现指南        | 一键装好跑起来（不关心构建过程）                    |
| 03-16 模块文档     | 每步做完后对照验证「我建的对不对」                   |