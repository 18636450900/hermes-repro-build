# 03 核心运行时_AGENT（扩展版）

> Hermes 的引擎舱：`run_agent.py` 的 `AIAgent` 类驱动整个「思考-调用工具-回填」主循环，`agent/` 目录提供 LLM 传输层、速率限制、凭证池、记忆管理、错误分类、上下文压缩、子代理生命周期等支撑。

## 一、模块作用

- **负责**：一次会话从「收到用户消息」到「输出最终回复」的全过程——组装上下文、调 LLM、解析工具调用、执行工具、把结果写回会话库、决定何时结束。
- **边界**：不负责交互界面（CLI/TUI/网关各自接入它）；不负责数据落盘细节（那是 `hermes_state*.py` 的活，这里只调用）。
- **依赖**：`toolsets.py`/`model_tools.py`（工具 schema 与分发）、`agent/transports/`（LLM 传输）、`hermes_state.py`（会话持久化）、`providers/`（模型提供商注册）。

## 二、关键文件

### 核心文件

| 文件路径 | 职责 |
|---|---|
| `run_agent.py`（315 行 repro / 9053 行生产） | `AIAgent` 主类 + `main()` 入口 |
| `agent/transports/base.py` | `ProviderTransport(ABC)` 抽象基类 |
| `agent/transports/chat_completions.py` | OpenAI 兼容端点实现 |
| `agent/context_compressor.py` | 上下文压缩（保留首尾，中间摘要） |
| `agent/tool_executor.py` | 工具串行/并行执行 |
| `agent/subagent_lifecycle.py` | 子代理状态机管理 |

### 支撑文件（本轮新增）

| 文件路径 | 行数 | 职责 |
|---|---|---|
| `agent/rate_limit_tracker.py` | 84 | RPM/TPM 速率限制追踪 |
| `agent/credential_pool.py` | 61 | 多 Key 轮转 + 自动屏蔽 |
| `agent/memory_manager.py` | 103 | 统一记忆接口（prefetch/sync） |
| `agent/error_classifier.py` | 58 | API 错误分类（429/500/413） |
| `agent/prompt_cache_boundary.py` | 62 | Prompt 缓存断点注册 |
| `agent/context_engine.py` | 70 | 上下文使用量估算 |
| `agent/system_prompt.py` | 72 | 三 tier 系统提示构建 |
| `agent/iteration_budget.py` | 62 | 迭代预算控制（防无限循环） |
| `agent/turn_context.py` | 140 | 单轮对话上下文管理 |
| `agent/turn_finalizer.py` | 80 | 轮次结束处理（记忆同步/会话保存） |
| `agent/tool_guardrails.py` | 60 | 工具调用安全检查 |
| `agent/empty_response_guard.py` | 30 | 空响应检测与修复 |
| `agent/repetition_guard.py` | 30 | 重复响应去重 |
| `agent/display.py` | 50 | 终端渲染层 |
| `agent/interrupt_compat.py` | 30 | Ctrl+C 优雅处理 |
| `agent/secret_scope.py` | 40 | API key 访问范围控制 |
| `agent/redact.py` | 50 | PII 敏感信息脱敏 |
| `agent/bounded_response.py` | 30 | 响应长度限制 |
| `agent/billing_usage.py` | 40 | token 数与费用记录 |
| `agent/usage_pricing.py` | 40 | 多模型费率计算 |
| `agent/credits_tracker.py` | 40 | 积分余额管理 |

## 三、架构与代码详解

### 3.1 主类 `AIAgent`

```python
# run_agent.py:1
class AIAgent:
    def __init__(self, base_url, api_key, provider, model="", max_iterations=500, ...):
        self.client = create_client(provider, base_url, api_key)
        self.session_id = session_id
        self.iteration_budget = Budget(max_iterations)
        self.credential_pool = CredentialPool(provider)
        self.rate_tracker = RateLimitTracker()
        self.memory_manager = MemoryManager()
```

从 `__init__` 到 `run_conversation` 主循环，承载：消息组装、工具循环、多模型路由、压缩、重试、预算控制。

### 3.2 LLM 传输层

所有模型走统一契约，新增模型 = 新增一个 transport：

```python
# agent/transports/base.py
class ProviderTransport(ABC):
    @abstractmethod
    async def stream_completion(self, messages, tools=None) -> AsyncIterator[Chunk]:
        ...
```

已有实现：`chat_completions.py`（OpenAI 兼容端点，覆盖大多数提供商）。

### 3.3 调用链（一次 LLM 往返）

```
AIAgent 主循环
  → transports/chat_completions.py → 流式补全
  → 解析 tool_calls → model_tools.py 查 registry → 分发到 tools/*.py handler
  → tool_executor.py 执行（串行/并行）
  → 结果回填 → 再调 LLM 直到无工具调用 → 结束本轮
  → context_compressor.py 检查压缩阈值
```

### 3.4 速率限制与凭证池

**速率限制**（rate_limit_tracker.py）：

```python
class RateLimitBucket:
    limit: int          # 总配额（如 1000 RPM）
    remaining: int      # 剩余配额
    reset_at: float     # Unix 时间戳，到期重置

class RateLimitTracker:
    def record_response(self, provider, headers):
        # 从响应头解析 x-ratelimit-* 字段
        ...
```

**凭证池**（credential_pool.py）：

```python
class CredentialPool:
    def get_key(self) -> str:
        # 过滤已屏蔽的 key，随机选择
        available = [k for k in self._keys if self._failures[k] < self._max_failures]
        return random.choice(available)

    def record_failure(self, key):
        self._failures[key] += 1
        if self._failures[key] >= self._max_failures:
            logger.warning(f"Key {key} blocked")
```

**设计原因**：生产环境一个 provider 可能有多个 API Key，单个 Key 触发速率限制时自动切换到备用 Key，避免服务中断。

### 3.5 上下文压缩

```python
# agent/context_compressor.py:50
HEAD_KEEP = 5      # 保留 system + 前 4 条
TAIL_KEEP = 10     # 保留最后 10 条

def compress_context(messages):
    head = messages[:HEAD_KEEP]
    tail = messages[-TAIL_KEEP:]
    middle = messages[HEAD_KEEP:-TAIL_KEEP]

    # 生成摘要
    summary = "\n".join(str(m.get("content", ""))[:300] for m in middle)

    summary_msg = {"role": "system", "content": f"## 历史对话摘要\n{summary}"}
    return head + [summary_msg] + tail
```

**保护首尾的原因**：system prompt（首）包含指令，最新对话（尾）包含用户当前意图，这两部分绝对不能压缩。中间部分可以摘要。

### 3.6 子代理生命周期

```python
# agent/subagent_lifecycle.py:35
class SubagentState(str, enum.Enum):
    PENDING = "PENDING"
    STARTING = "STARTING"
    RUNNING = "RUNNING"
    SUCCEEDED = "SUCCEEDED"
    FAILED = "FAILED"

class SubagentLifecycle:
    def launch(self, request):
        subagent_id = f"sub-{self._next_id:04d}"
        thread = threading.Thread(target=self._run_subagent, args=(subagent_id,))
        thread.start()
        return subagent_id

    def poll(self, subagent_id):
        # 非阻塞轮询，返回 None 表示仍在运行
        ...
```

**状态机设计**：生产版支持进程级隔离（spawn），repro 版简化为线程级隔离。状态转换清晰，便于调试和恢复。

## 四、✨ 优点

1. **传输层与业务完全解耦**：`ProviderTransport(ABC)` 契约统一，换模型不改主循环。

2. **速率限制与凭证轮转内置**：不需要外部配置，自动从响应头读取配额、自动屏蔽失败 Key。

3. **上下文压缩可配置**：HEAD_KEEP/TAIL_KEEP/SUMMARY_MAX_CHARS 可调，适应不同场景。

4. **子代理状态机清晰**：PENDING→STARTING→RUNNING→SUCCEEDED/FAILED 状态转换明确，便于监控和恢复。

## 五、⚠️ 缺点

1. **子代理无进程隔离**：repro 版使用线程，共享内存。生产版支持 spawn（进程级隔离），安全敏感场景必须用进程。

2. **上下文压缩仅为长度截断**：repro 版直接拼接前 300 字符，生产版用辅助 LLM 做语义摘要。学习效果有差距。

3. **单文件主类仍过大**：run_agent.py 315 行（repro）vs 9053 行（生产），但核心逻辑集中，diff 冲突概率仍高。

## 六、🛠️ 优化方向

### 短期（1-2 周）
- **实现真正的上下文压缩**：接入辅助模型（如 gpt-4o-mini），用 LLM 生成语义摘要。
- **添加子代理进程隔离**：使用 subprocess.Popen spawn 子 agent，通过 UDS/TCP 通信。

### 中期（1-2 月）
- **速率限制增加窗口滑动**：生产版用固定窗口，repro 版可升级为滑动窗口更精确。
- **凭证池增加健康检查**：定期探测 Key 有效性，提前屏蔽即将过期的 Key。

## 七、运行/使用示例

```bash
# 无界面代理入口
"H:/ai_project/hermes-repro-venv/Scripts/python.exe" run_agent.py --help
"H:/ai_project/hermes-repro-venv/Scripts/python.exe" run_agent.py --query "你好" --model gpt-4o

# 查看速率限制状态
"H:/ai_project/hermes-repro-venv/Scripts/python.exe" -c "from agent.rate_limit_tracker import RateLimitTracker; t = RateLimitTracker(); print(t.get_all_usage())"

# 查看子代理状态
"H:/ai_project/hermes-repro-venv/Scripts/python.exe" -c "from agent.subagent_lifecycle import SubagentLifecycle; l = SubagentLifecycle(); print(l.list_all())"
```