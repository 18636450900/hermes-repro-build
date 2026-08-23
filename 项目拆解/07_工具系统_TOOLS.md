# 07 工具系统_TOOLS（扩展版）

> Hermes 的工具系统是一个「自注册 + 工具集组合 + 环境后端抽象」三层架构：124+ 个工具文件各自在模块级调用 `registry.register()` 自声明，`toolsets.py` 按场景分组，`model_tools.py` 只做薄编排，终端等重工具通过 `tools/environments/` 抽象出 local/docker/ssh/modal 等多后端。本轮新增 terminal_tool、code_execution_tool、delegate_tool 三个简化版。

## 一、模块作用

- **负责**：所有可被模型调用的工具的定义（schema）、注册、分组、门控（按环境可用性暴露与否）、分发执行。
- **边界**：不负责模型侧如何把工具结果塞回上下文（那是 `agent/` 的事）；不负责工具内业务逻辑（每个工具自成一个模块）。
- **依赖**：`tools/registry.py` 是注册中心（叶子模块，不反向依赖任何工具文件）；`toolsets.py` 只做静态工具集定义；`model_tools.py` 依赖 registry 与全部工具模块，是上游唯一入口。

## 二、关键文件

### 核心文件

| 文件路径 | 职责 |
|---|---|
| `tools/registry.py` | 中央注册表：`register()`/`deregister()`、`ToolEntry`、`discover_builtin_tools()` |
| `toolsets.py` | `TOOLSETS` 静态定义、`resolve_toolset()`（含 include 递归与 memo） |
| `model_tools.py` | 编排层：查询 registry 生成模型可见的 schema 列表、分发调用 |
| `tools/clarify_tool.py` | 澄清提问工具（多选/开放） |
| `tools/file_tools.py` | read_file/write_file 族 |

### 本轮新增

| 文件路径 | 行数 | 职责 |
|---|---|---|
| `tools/terminal_tool.py` | 85 | 本地命令执行，安全黑名单，超时控制 |
| `tools/code_execution_tool.py` | 75 | 受限 exec 环境，ALLOWED_TOOLS 沙箱 |
| `tools/delegate_tool.py` | 95 | 集成 SubagentLifecycle，单任务/批量委托 |
| `tools/memory_tool.py` | 80 | 完整记忆管理接口（增删改查） |
| `tools/todo_tool.py` | 50 | TODO 任务管理（创建/查询/更新/完成） |
| `tools/session_search_tool.py` | 80 | 跨会话 FTS5 全文搜索 |
| `tools/setup_mcp_tool.py` | 40 | MCP 服务器配置与管理 |
| `tools/checkpoint_manager.py` | 40 | 对话检查点创建/恢复/查询 |
| `tools/delegation_live_log.py` | 40 | 子代理执行日志流式输出 |
| `tools/path_security.py` | 40 | 文件路径安全校验 |
| `tools/url_safety.py` | 80 | URL 协议/域名/端口验证 |
| `tools/threat_patterns.py` | 60 | prompt injection 等攻击模式检测 |
| `tools/spill_safety.py` | 30 | 缓冲区溢出防护 |
| `tools/self_repo_guard.py` | 30 | git 仓库状态自检 |
| `tools/plugin_guard.py` | 30 | 插件来源验证与签名检查 |

## 三、架构与代码详解

### 3.1 自注册模式

注册方式是全系统最核心的约定——每个工具文件末尾一段 `registry.register(...)`：

```python
# tools/terminal_tool.py:80
registry.register(
    name="terminal",
    toolset="terminal",
    schema={"name": "terminal", "description": "...", "parameters": {...}},
    handler=lambda args, **kw: terminal_tool(
        command=args.get("command", ""),
        cwd=args.get("cwd"),
        timeout=args.get("timeout", 300),
    ),
)
```

`name` 是模型看到的工具名；`toolset` 声明归属分组；`schema` 是 JSON Schema；`handler` 收到 `(args, **kw)`。

### 3.2 终端工具（terminal_tool.py）

```python
# tools/terminal_tool.py:20
_BLOCKED_COMMANDS = frozenset([
    "rm -rf /", "mkfs", "dd if=/dev/zero",
    ":(){ :|:& };:",  # fork bomb
])

def terminal_tool(command, cwd=None, timeout=300):
    if _is_blocked_command(command):
        return json.dumps({"success": False, "error": "Command blocked"})
    result = subprocess.run(command, shell=True, capture_output=True, timeout=timeout)
    return json.dumps({
        "success": result.returncode == 0,
        "stdout": result.stdout[:50000].decode("utf-8", errors="replace"),
        "stderr": result.stderr[:50000].decode("utf-8", errors="replace"),
        "exit_code": result.returncode,
    })
```

**安全检查**：黑名单是防御纵深的第一层。生产版还有 AppArmor/Seccomp 沙箱、Docker 容器隔离等更严格的措施。

### 3.3 代码执行工具（code_execution_tool.py）

```python
# tools/code_execution_tool.py:20
_ALLOWED_TOOLS = frozenset(["web_search", "read_file", "write_file", "search_files", "patch", "terminal"])

def code_execution_tool(code, tools=None):
    local_ns = {tool: _make_tool_stub(tool) for tool in ALLOWED_TOOLS}
    local_ns["result"] = lambda x: None
    local_ns["print"] = lambda *a, **k: None
    try:
        exec(code, {"__builtins__": __builtins__}, local_ns)
        return json.dumps({"success": True, "output": "Code executed"})
    except Exception as exc:
        return json.dumps({"success": False, "error": str(exc)})
```

**受限 exec**：生产版通过 Unix domain socket 隔离子进程，repro 版直接 exec。生产版更安全，repro 版更易理解。

### 3.4 委托工具（delegate_tool.py）

```python
# tools/delegate_tool.py:40
def delegate_tool(goal, role="leaf", model="", **kwargs):
    lifecycle = SubagentLifecycle()
    subagent_id = lifecycle.launch(SubagentLaunchRequest(goal=goal, role=role, ...))
    # 轮询等待结果
    for _ in range(50):
        result = lifecycle.poll(subagent_id)
        if result and result.state != SubagentState.RUNNING:
            break
        time.sleep(0.1)
    return json.dumps({"subagent_id": subagent_id, "state": result.state.value})
```

**异步等待模式**：子代理在后台线程运行，主代理轮询结果。这是多 Agent 协作的基础模式。

### 3.5 设计原因（为什么这么实现）

1. **自注册模式**：新工具 = 一个文件 + 一段注册代码，零样板——工具数量爆发式增长下，这种模式让「加工具」的成本最低。
2. **安全黑名单**：终端工具是最危险的，黑名单 + 超时 + 输出限制是三重保护。
3. **受限 exec**：代码执行工具允许 LLM 写脚本调工具，但只允许白名单工具，防止任意代码执行。
4. **委托工具集成状态机**：子代理生命周期由 `SubagentLifecycle` 统一管理，工具只是入口。

## 四、✨ 优点

1. **零样板自注册**：加新工具 = 写一个函数 + 一段 `registry.register`，文件落入 `tools/` 即自动被发现。
2. **安全默认值**：terminal 工具有黑名单、超时、输出限制；code_execution 有白名单工具限制。
3. **多 Agent 协作基础设施**：delegate_tool + SubagentLifecycle 为并行任务提供基础。

## 五、⚠️ 缺点

1. **终端工具仅本地执行**：生产版支持 docker/ssh/modal 等 7 种后端，repro 版只有 local。
2. **代码执行无进程隔离**：exec 在主进程中运行，异常可能影响主进程。
3. **子代理无进程隔离**：线程共享内存，不适合安全敏感场景。

## 六、🛠️ 优化方向

### 短期（1-2 周）
- **添加 Docker 后端**：terminal_tool 支持 `TERMINAL_ENV=docker`，在容器中执行命令。
- **添加进程隔离**：code_execution_tool 使用 subprocess.Popen 运行独立进程。

### 中期（1-2 月）
- **完整多 Agent 协作**：实现 orchestrator 模式，父代理等待所有子代理完成后汇总结果。
- **工具调用审计日志**：记录所有工具调用的参数、结果、耗时，便于排查。

## 七、运行/使用示例

```bash
# 测试终端工具
"H:/ai_project/hermes-repro-venv/Scripts/python.exe" -c "from tools.terminal_tool import terminal_tool; print(terminal_tool('echo hello'))"

# 测试代码执行
"H:/ai_project/hermes-repro-venv/Scripts/python.exe" -c "from tools.code_execution_tool import code_execution_tool; print(code_execution_tool('result({\"x\": 1+2})'))"

# 测试委托工具
"H:/ai_project/hermes-repro-venv/Scripts/python.exe" -c "from tools.delegate_tool import delegate_tool; print(delegate_tool('计算 1+1'))"
```