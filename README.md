# hermes-repro-build

从零重现 Hermes Agent 的教学仓库——**一个小步 = 一次 git commit**，每步可运行、可验证、可回溯。
所有源码带中文学习注释（作用 / 为什么 / 设计原因）；每步配「模块生成提示词」——粘贴给 AI 即可生成对应模块。

## 提交历史（已完成）

| Commit | 内容 | 测试 |
|---|---|---|
| 68a521a | **1 项目骨架**：pyproject + 日志/时间/常量/工具函数 | 4 ✅ |
| 5fdc91d | **2 状态层**：SQLite 会话库（表结构 + SessionDB + FTS5，含存量回填修复） | 11 ✅ |
| 2221520 | **3 提供商注册**：ProviderProfile + 注册中心 + 内置 3 家 | 17 ✅ |
| d988882 | **4 传输层**：ProviderTransport ABC + chat_completions（SSE/工具分片拼装） | 21 ✅ |
| 5711b0f | **5a 引擎骨架**：AIAgent 构造 + 单轮问答 + 会话持久化 | 27 ✅ |

## 提交计划（剩余，小粒度）

| # | 内容 | 验收 |
|---|---|---|
| 5b | 引擎：工具调用循环（工具→执行→回填→再请求，接口先注入假执行器） | mock 断言循环 |
| 5c | 引擎：main() fire 命令行入口 | `python run_agent.py --query "..."` 可跑 |
| 6a | 工具：tools/registry.py 自注册中心 | 注册/查询测试 |
| 6b | 工具：toolsets.py 分组 + model_tools.py 编排 | resolve_toolset 测试 |
| 6c | 工具：首批真实工具（clarify/file_tools）+ 引擎接入 | 端到端调用 |
| 7a | CLI：hermes_cli/main.py 命令树（version/model/chat） | 子命令可跑 |
| 7b | CLI：cli.py prompt_toolkit 交互（/model /new） | 交互可对话 |
| 8a | 技能：SKILL.md 格式 + 加载器 + 索引 | 2 技能被索引 |
| 8b | 技能：命中注入 + hermes skills 子命令 | 注入单测 |
| 9a | 网关：platforms/base + 平台适配器模式 | mock 链路 |
| 9b | 网关：Telegram 实现 + delivery | mock bot 收到→回复 |
| 10a | cron：jobs CRUD + croniter 校验 | 任务可增删 |
| 10b | cron：scheduler 调度循环 + inflight 防重入 | tick 落库 |

## 每步模块生成提示词（复制即用）

### 已用提示词（Commit 1-5a）

<details>
<summary>Commit 1 骨架（已用）</summary>

```text
在空目录 <路径> 创建 Python 项目骨架：
1. pyproject.toml：requires-python=">=3.11,<3.14"、[project.scripts] 预留 hermes 入口。
2. hermes_logging.py：统一日志（控制台+文件）。
3. hermes_time.py / hermes_constants.py / utils.py：时间/常量/通用工具。
每个文件头部加中文注释（模块作用 + 为什么这样设计）；纯标准库；<150 行。
验收：python -c 能 import 全部；pytest 至少 4 个用例。
```
</details>

<details>
<summary>Commit 2 状态层（已用）</summary>

```text
实现「会话状态层」：
1. hermes_state_common.py：sessions/messages/session_model_usage/schema_version 表结构（CREATE TABLE IF NOT EXISTS）。
2. hermes_state.py：SessionDB（sqlite3+WAL，mixin 组合）——append_message/get_messages/add_usage/usage_totals。
3. hermes_state_search.py：SessionSearchMixin——FTS5 搜索（建表后回填存量消息，触发器同步新增）。
中文注释讲清：为什么 mixin、为什么 WAL、为什么回填；中文子词弱匹配注明已知限制。
验收：写 2 条消息→搜索命中；pytest 通过。
```
</details>

<details>
<summary>Commit 3 提供商注册（已用）</summary>

```text
实现「提供商注册层」：
1. providers/base.py：ProviderProfile 数据类（name/default_model/base_url/requires_api_key/models）。
2. providers/__init__.py：register/get/list + 内置注册 openai/openrouter/local。
中文注释讲清：为什么注册中心模式（引擎不硬编码提供商）。
验收：内置 3 家可查；同名覆盖生效；缺失返回 None。
```
</details>

<details>
<summary>Commit 4 传输层（已用）</summary>

```text
实现「LLM 传输层」：
1. agent/transports/base.py：ProviderTransport(ABC)——stream_completion 流式契约
   （事件语义：text/tool_call/usage）+ complete 聚合封装。
2. agent/transports/chat_completions.py：OpenAI 兼容实现（SSE 解析、工具调用参数
   分片拼装、client 可注入便于测试）。
中文注释讲清：为什么传输抽象（新增模型=新增传输文件，引擎零改动）。
验收：httpx MockTransport 模拟流——文本/工具调用/用量断言；不联网。
```
</details>

<details>
<summary>Commit 5a 引擎骨架（已用）</summary>

```text
实现「核心引擎骨架（最小可用）」：
run_agent.py —— AIAgent 类：
- __init__(provider, model, api_key, base_url, max_iterations=90, session_id=None, db_path)：
  查 providers 注册中心拿档案→构造 ChatCompletionsTransport；会话绑定（无 id 则新建）。
- run_conversation(user_message)：历史加载→用户消息落库→transport.complete→
  助手消息回写→add_usage；返回 {final_response, tool_calls}。
- chat(message)->str 薄封装；reset_session_state() 清空会话消息。
中文注释讲清：为什么依赖注册中心、为什么消息先落库再调模型。
验收：mock 传输断言「消息交替落库」；未知提供商/缺 key 报错。
```
</details>

### 待用提示词（Commit 5b 起）

<details>
<summary>Commit 5b 引擎工具循环（下一步）</summary>

```text
在 run_agent.py 的 AIAgent 上实现「工具调用循环」：
- 主循环：messages 组装 → transport.complete → 若 tool_calls 非空：
  对每个工具调用 → 查 self.tool_registry（可注入的 dict/接口）→ 有 handler 则执行并
  把结果作为 role=tool 消息回填 → 继续请求；直到无工具调用或达 max_iterations。
- 无 handler 的工具：记录为占位结果（如 "工具 <name> 未注册"），不中断循环。
- 循环中每轮消息/用量照常持久化；返回 {final_response, tool_calls, iterations}。
- 用假 tool_registry（如 {"get_weather": handler}）做测试：
  断言第一轮工具调用→第二轮请求消息里包含工具结果→第三轮纯文本结束。
中文注释讲清：为什么工具结果回填、为什么无 handler 不中断、为什么限制 max_iterations。
```
</details>

<details>
<summary>Commit 5c 引擎命令行入口</summary>

```text
在 run_agent.py 底部加 main() 命令行入口：
- 参数：--query/--model/--provider/--max-turns（默认 10，比引擎 90 保守）/
  --list-tools 占位。
- 用 fire（pyproject 加 fire 依赖，fire.Fire(main)）。
- 行为：跑一轮对话→打印最终回复；--list-tools 打印工具列表（先空）。
中文注释讲清：为什么 fire（参数自动转 CLI 标志）、为什么 CLI 默认轮数更保守。
验收：python run_agent.py --query "你好" --provider local 能跑（mock 或真实端点）。
```
</details>

## 提交纪律

1. 每个 commit 只含一个完整小模块（代码+测试+验收）
2. 验证三连：`py_compile` + `pytest`（全量回归）+ **检查真实退出码**（`PIPESTATUS`），全绿才提交
3. 不通过就修，修复后 amend 重打（Commit 2 回填 / Commit 4 client 注入都是验证抓出的真 bug）
4. commit message 标明：内容清单 + 设计要点 + 验证结果
5. 依赖方向自底向上：地基→能力→智能→入口→生态

详细规划见上级拆解文档 20_逐步重现_STEPBYSTEP.md。