# 10 定时任务_CRON

> 自然语言驱动的定时自动化：`cron/`（13 文件）用 croniter 解析表达式，让 agent 每天定时跑任务并投递到任意平台——「每天早上 9 点给我发日报」这类需求零代码实现。

## 一、模块作用

- **负责**：任务定义（自然语言 → cron 表达式 + prompt）、调度（到点触发 agent 会话）、执行监控（运行中任务注册/inflight 防护）、失败处理（重试链、失败摘要投递）、健康监控（monitor）。
- **边界**：不负责平台投递实现（复用 gateway）；不负责任务内容（任务 = 一个 prompt，跑一个独立 agent 会话）。
- **依赖**：croniter（核心依赖，pyproject 有注明）、`hermes_state.py`、`gateway` 投递。

## 二、关键文件

| 文件路径 | 职责 |
|---|---|
| `cron/scheduler.py` | 调度核心（最大文件）：`get_running_job_ids`（630）、`try_register_running_job`（649）、`sweep_stale_inflight`（834）、中断管理（1119） |
| `cron/jobs.py` | 任务 CRUD（增删改查、启停） |
| `cron/executions.py` | 执行记录（每次运行的结果/日志） |
| `cron/monitor.py` | 调度器健康监控（心跳、僵死检测） |
| `cron/lifecycle_guard.py` | 生命周期守卫（防止任务失控/重复） |
| `cron/suggestions.py` + `suggestion_catalog.py` | 任务建议（根据使用习惯推荐定时任务） |
| `cron/notepad.py` | 任务便签（任务间共享上下文） |
| `cron/blueprint_catalog.py` | 蓝图目录（预置任务模板） |

## 三、架构与代码详解

### 3.1 任务模型：prompt + cron 表达式

一个 cron 任务本质是「一段自然语言指令 + 一个调度表达式」，到点后调度器开一个独立 agent 会话执行该 prompt，结果投递到配置的平台/会话。`[project.optional-dependencies]` 里 `cron = []` 的注释说明 croniter 已升为核心依赖。

### 3.2 inflight 防护（防重入）

调度器用「运行中任务注册表」防止同一任务并发执行：

```python
# cron/scheduler.py:649
def try_register_running_job(job_id: str) -> bool:
# cron/scheduler.py:630
def get_running_job_ids() -> "frozenset[str]":
# cron/scheduler.py:834
def sweep_stale_inflight(due_jobs: Optional[list] = None) -> list:
```

`try_register_running_job` 返回 False 说明任务已在跑（跳过本轮）；`sweep_stale_inflight` 清理崩溃残留的 inflight 标记——与 05 模块 `compression_locks` 表的设计同源（都是「跨进程互斥」问题）。

### 3.3 中断与优雅退出

```python
# cron/scheduler.py:1119
def _is_interrupted(job_id: str, token: Optional[object] = None) -> bool:
# cron/scheduler.py:1141
def _consume_interrupted_flag(job_id: str, token: Optional[object] = None) -> bool:
```

任务执行中收到 /stop 或新消息时置中断标记，agent 循环轮询消费——保证长任务可被打断。

### 3.4 失败处理链

```python
# cron/scheduler.py:152
def _failure_streak_nudge(job: dict) -> str:      # 连续失败时给用户提示
# cron/scheduler.py:194
def _summarize_cron_failure_for_delivery(job: dict, error: str | None) -> str:  # 失败摘要投递
# cron/scheduler.py:124
def _fallback_chain_phrase() -> str:              # 模型回退链提示
```

### 3.5 任务建议

`suggestions.py` 根据用户使用习惯（活跃时段、常用命令）推荐定时任务模板，把「能自动化」变成「主动建议自动化」。

### 3.4 设计原因（为什么这么实现）

1. **自然语言 → cron 表达式**：定时任务本质是「一段 prompt + 一个调度表达式」，让模型做 NLP 转译——用户侧零学习成本（`cron add "每天9点发日报"`）。
2. **inflight 注册表（try_register_running_job / sweep_stale_inflight）**：定时任务最怕两件事——重复执行和僵尸锁。注册表 + 有主见的清理逻辑，和 05 的 compression_locks 表是同一套「多进程互斥」哲学的两次实现。
3. **中断标记（_is_interrupted / _consume_interrupted_flag）**：长任务必须可打断——被 /stop 或新消息打断时置标记，agent 循环轮询消费，优雅退出而非强杀。
4. **失败可见（streak nudge + 失败摘要投递）**：无人值守任务出问题不静默——连续失败会主动推送用户，这是「放养」与「托管」的分界线。
5. **任务=独立会话**：每个任务跑一个独立 agent 会话，失败不污染主会话状态，也天然可并发。

## 四、✨ 优点

### 1. 自然语言即任务定义
- 用户不需要学 cron 语法：`hermes cron add "每天9点发日报"` 由 agent 解析成表达式+prompt。

### 2. 跨进程互斥内建
- inflight 注册表 + sweep 清理，多网关/多 CLI 进程下任务不会重复执行（对应 05 的锁表设计一脉相承）。

### 3. 失败可见
- 连续失败 nudge + 失败摘要投递到原平台，无人值守任务出问题会主动报告，而非静默消失。

### 4. 可打断
- 中断标记机制让长任务可被 /stop 或新消息打断，不失控。

### 5. 与投递体系打通
- 复用 gateway 投递，任务结果直达 Telegram/Discord 等任意平台。

## 五、⚠️ 缺点

### 1. 无分布式调度
- **具体**：调度器是单机进程，多实例部署时任务归属靠锁文件/注册表，无 leader 选举。
- **影响**：高可用部署需要外部编排。
- **绕开**：单机常驻 + 健康监控（monitor.py）。

### 2. 表达式解析依赖自然语言转译
- **具体**：`hermes cron add` 的自然语言 → croniter 表达式转译由模型完成，歧义表述可能生成错误调度。
- **影响**：关键任务需人工核对 `hermes cron list`。

### 3. 执行记录无审计分级
- **具体**：`executions.py` 记录全量执行，无敏感操作分级标记。
- **影响**：安全审计时需自行过滤。

### 4. 时区处理依赖宿主
- **具体**：调度按宿主本地时区，跨时区迁移服务器需人工调整。

## 六、🛠️ 优化方向

### 短期（1-2 周）
- **cron 表达式回显确认**：`cron add` 时让模型输出解析后的表达式供用户确认（对应缺点 2）。
- **执行记录打分级标签**：readonly/危险操作分级（对应缺点 3）。

### 中期（1-2 月）
- **任务级时区字段**：每任务独立 `tz` 字段（对应缺点 4）。

### 长期（3+ 月）
- **分布式调度支持**：基于 state 表做任务租约（lease），多节点抢占执行（对应缺点 1）。

## 七、运行/使用示例

```bash
# 添加定时任务（自然语言）
"H:/ai_project/hermes-repro-venv/Scripts/hermes.exe" cron add "每天早上9点总结昨天的聊天"

# 列出/暂停/删除
"H:/ai_project/hermes-repro-venv/Scripts/hermes.exe" cron list
"H:/ai_project/hermes-repro-venv/Scripts/hermes.exe" cron pause <job-id>

# 立即执行一次
"H:/ai_project/hermes-repro-venv/Scripts/hermes.exe" cron run <job-id>
```