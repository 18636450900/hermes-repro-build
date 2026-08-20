# 12 终端界面_TUI

> Hermes 的终端交互前端：TypeScript 用 React + 自研 Ink 渲染库独占屏幕，Python 通过 `tui_gateway` 子进程独占会话、模型与工具逻辑，两者用换行分隔的 JSON-RPC over stdio 通信。

## 一、模块作用

`ui-tui/`（TypeScript）负责终端里的**一切像素**：会话列表、输入框、流式消息、工具调用状态、提示词覆盖层（approval/clarify/sudo/secret）、斜杠命令补全、主题皮肤。`tui_gateway/`（Python，27 个文件）负责**一切业务**：加载会话、构建 agent、跑模型、执行工具、规范化输出。边界在协议层：TUI 只发 JSON-RPC 请求、收响应和事件，不 import 任何 Python 代码；Python 只写 stdout 协议帧，不碰终端绘制。

依赖关系：`ui-tui` 依赖 `packages/hermes-ink`（自研渲染库）与 `apps/shared`（共享 TS 类型）；`tui_gateway` 依赖仓库根部的 `agent/`、`hermes_state*`、`hermes_cli`（MCP 启动、模型切换复用）。

## 二、关键文件

| 文件 | 职责 |
|---|---|
| `ui-tui/src/entry.tsx` | 入口：非 TTY 提早退出、重置终端模式、spawn `GatewayClient` |
| `ui-tui/src/gatewayClient.ts` | 解析 Python 解释器、spawn 子进程、JSON-RPC 请求/响应/事件泵、崩溃恢复 |
| `ui-tui/src/app.tsx` + `src/app/` | 顶层 Ink 树：transcript、输入行、overlay；`turnController.ts` 驱动回合状态机 |
| `ui-tui/src/components/textInput.tsx` | 主输入框（多行缓冲、选区、补全、粘贴分派） |
| `ui-tui/packages/hermes-ink/` | 自研 React 终端渲染库（fork/替代 Ink 的组件与输入层） |
| `tui_gateway/entry.py` | gateway 子进程入口：信号处理、stdin JSON-RPC 主循环 |
| `tui_gateway/server.py` | RPC handler 注册与分发（15464 行，正在拆到 `methods_*.py`） |
| `tui_gateway/methods_session.py` | `session.create` 等会话类 handler（`HandlerRegistry` 装饰器式注册） |
| `tui_gateway/transport.py` / `ws.py` | stdio 传输封装；`WsPublisherTransport` 把事件侧车转发给 Web 仪表盘 |

### 复现版 TUI Gateway（本轮新增）

| 文件路径 | 行数 | 职责 |
|---|---|---|
| `tui_gateway/transport.py` | 125 | StdioTransport + JsonRpcGatewayClient（queue 模拟 stdio） |
| `tui_gateway/methods.py` | 115 | session/prompt/approval 方法集合 |

## 三、架构与代码详解

调用链：`hermes --tui` → `entry.tsx` 检测 TTY → `GatewayClient.start()` 解析解释器（`HERMES_PYTHON` → `PYTHON` → venv → `python3`）→ `spawn("python -m tui_gateway.entry")` → 子进程先发 `gateway.ready` 事件 → 之后双向 JSON-RPC。

入口侧的核心防御（`ui-tui/src/entry.tsx`）：

```ts
if (!process.stdin.isTTY) {
  console.log('hermes-tui: no TTY')
  process.exit(0)
}
// Start from a clean slate. If a previous TUI crashed or was kill -9'd, the
// terminal tab can still have mouse/focus/paste modes enabled.
resetTerminalModes()
process.on('exit', () => { resetTerminalModes() })
const gw = new GatewayClient()
gw.start()
```

非 TTY 直接退出（避免管道下挂死）；`exit` 钩子兜底复位终端模式，修复了 `kill -9` 后外壳残留 DEC 鼠标转义序列、下一进程读到 `102;71M` 垃圾的问题。

Python 侧主循环（`tui_gateway/entry.py`）：

```python
while True:
    raw = sys.stdin.readline()
    if not raw:
        if not handle_spurious_eof(_recovery_times, _log_exit):
            break
        continue
    line = raw.strip()
    if not line:
        continue
    try:
        req = json.loads(line)
    except json.JSONDecodeError:
        if not write_json({"jsonrpc": "2.0", "error": {"code": -32700, "message": "parse error"}, "id": None}):
            _log_exit("parse-error-response write failed (broken stdout pipe)")
            sys.exit(0)
        continue
    method = req.get("method") if isinstance(req, dict) else None
    resp = dispatch(req)
    if resp is not None:
        if not write_json(resp):
            _log_exit(f"response write failed for method={method!r} (broken stdout pipe)")
            sys.exit(0)
```

标准 JSON-RPC 2.0：`readline` 取一帧、`json.loads`、`dispatch`、`write_json`，写失败全部收敛到 `_log_exit` 留痕，保证 stdout 管道断掉时进程有可诊断的退出原因，而不是默默死掉。

慢 RPC 不阻塞读线程（`tui_gateway/server.py`）：

```python
_rpc_pool_workers = max(2, int(os.environ.get("HERMES_TUI_RPC_POOL_WORKERS") or "8"))
_pool = concurrent.futures.ThreadPoolExecutor(
    max_workers=_rpc_pool_workers,
    thread_name_prefix="tui-rpc",
)
```

`wake.start`、`session.list`、`shell.exec`、`slash.exec` 等耗时 handler 被限定走线程池，防止一次慢调用卡住同一 socket 上排队的 prompt 提交与中断。

Handler 注册采用装饰器风格（`tui_gateway/methods_session.py`）：

```python
_registry = HandlerRegistry()
method = _registry.method
_profile_scoped = _registry.profile_scoped

@method("session.create")
def _(rid, params: dict) -> dict:
    sid = uuid.uuid4().hex[:8]
    key = _new_session_key()
    cols = int(params.get("cols", 80))
    history = _coerce_seed_history(params.get("messages"))
    parent_session_id = str(params.get("parent_session_id") or "").strip() or None
```

### 3.4 设计原因（为什么这么实现）

1. **TypeScript/React（Ink）而非 Python**：终端 UI 的渲染性能与组件生态，前端技术栈更成熟——Python 侧只做协议桥（tui_gateway），UI 与引擎语言解耦。
2. **自研 hermes-ink 渲染库**：Ink 生态不足（流式输出、性能），自研核心渲染层——UI 是本产品差异化卖点，值得自研。
3. **JSON-RPC 桥协议**：TUI 与 Python 后端走 JSON-RPC——跨语言进程通信的最简稳定协议，双端类型独立演进（有 @hermes/shared 共享类型做约束）。
4. **与 cli.py 并存**：TUI 是上层替代品而非铲除 CLI——CLI 保持轻量可脚本化，TUI 提供沉浸式体验，按场景选择。
5. **复现版简化传输层**：`tui_gateway/transport.py` 用 queue 模拟 stdio，保留 JSON-RPC 2.0 协议结构，便于学习理解。

## 四、✨ 优点

1. **界面与逻辑彻底物理隔离**。TS 不 import Python、Python 不碰终端，唯一的耦合是 JSON-RPC 帧格式。这让 `ui-tui` 可用 `vitest` 纯测 UI 逻辑，`tui_gateway` 可被桌面应用与 Web 仪表盘复用（`ws.py` 的 `WsPublisherTransport` 把事件直接侧车转发给 `/api/pty`），一套后端供三种界面。
2. **崩溃有完整法证链**。`server.py` 的 `_panic_hook` 把未处理异常追加到 `~/.hermes/logs/tui_gateway_crash.log`；`entry.py` 对 SIGTERM/SIGPIPE 记录"哪个线程、哪个栈"再走 `os._exit` 兜底，避免写半截管道把进程挂死；TS 侧 `gatewayRecovery.ts` 以 3 次尝试 / 60 秒预算决定是否 respawn 续会话。语音模式下"幻影崩溃"就是靠这套日志定位的。
3. **自研 `@hermes/ink` 渲染库**（`packages/hermes-ink`）。独立于上游 Ink 版本，`package.json` 用 `overrides` 把 `ink-text-input` 的依赖钉到自家 fork；自带 `ansi-transition.ts`、`app-mouse-watchdog`、`app-stdin-recovery` 等上游没有的终端健壮性测试，输入/鼠标模式可控。
4. **协议噪音与业务事件分离**。README 明确：畸形 stdout 行 → `gateway.protocol_error` 事件，stderr 行 → `gateway.stderr` 环形缓冲，两者都不直接写屏，TUI 渲染不会因后端打日志而花屏。
5. **worker 池 + MCP 后台发现**。`entry.py` 把 MCP 工具发现放后台线程，首次 prompt 前用有界 `join` 等快服务器落地，慢/死服务器只扣 `mcp_discovery_timeout` 而非冻结启动，无 MCP 配置的进程连 SDK import 都不付。

## 五、⚠️ 缺点

1. **`tui_gateway/server.py` 仍是 15464 行巨型文件**。`methods_*.py` 拆分只覆盖部分 handler，`dispatch`、事件发射、会话注册表等仍混在一起，定位一个事件流要跨文件跳转多处 `_emit("session.info"...)`。绕开：用 `web_routers` 那套"按原注册点抽取、handler 字节不动"的拆分法继续。
2. **双进程双运行时开销**。每次进 TUI 要起一个 Node（含 Ink 树）+ 一个 Python（含全部 agent 依赖），冷启动明显慢于纯 CLI。绕开：`hermes` 直跑纯文本模式代替，或用桌面应用的长驻 gateway。
3. **终端兼容性长尾**。代码里布满 Termux、Windows（无 SIGPIPE/SIGHUP、用 SIGBREAK 替代）、VSCode 键位冲突（`Alt+G` 兜底 `$EDITOR`）分支，任一终端模拟器的新行为都可能要求新特判。这类代码难以穷尽测试。
4. **stdio 单通道背压**。`MAX_BUFFERED_EVENTS = 2000`、`MAX_LOG_LINE_BYTES = 4096` 说明大输出靠截断和丢事件兜底；TTS/voice 的瞬时大流量可能挤掉早期事件。绕开：`HERMES_TUI_SIDECAR_URL` 走 WS 旁路。
5. **MCP 注册进程级全局**。`entry.py` 注释自述：多 profile 进程里"第一个构建 agent 的 profile 赢得 discovery 槽位"，第二 profile 的工具列表可能不全（#67605）。
6. **复现版无真实 stdio 绑定**。`transport.py` 用 queue 模拟，无法演示真实协议帧交互。

## 六、🛠️ 优化方向

- **短期（1-2 周）**：把 `server.py` 剩余 handler 机械抽到 `methods_*.py`，每个文件头部注明原注册点在 `server.py` 的行号，`handler body 字节不变`。理由：减少单文件认知负担，`git blame` 仍可追溯。
- **中期（1-2 月）**：传输层统一升级为 `tui_gateway/ws.py` 的 WS 帧格式，stdio 仅作引导。理由：WebSocket 天然解决背压、可多客户端订阅（桌面侧车已是先例），且 `gatewayClient.ts` 已有 `undici` WS 实现可复用。
- **长期（3 月+）**：把"事件 → 状态更新映射"（`createGatewayEventHandler.ts`）、回合状态机（`turnController.ts`）抽成与后端无关的共享包 `apps/shared`，让 TUI/Desktop/Web 三界面的会话进度呈现完全一致。理由：三处各自实现 `tool.start/progress/complete` 的展示，行为漂移成本已经是现实。

## 七、运行/使用示例

```bash
hermes --tui                      # 正式启动（自动构建 ui-tui/dist/entry.js 或在源码可用时 npm install + dev）
cd ui-tui && npm run dev          # 开发：tsx --watch 热重载
cd ui-tui && npm test             # vitest 单测
HERMES_TUI_SIDECAR_URL=ws://127.0.0.1:9119/api/pty?channel=foo hermes --tui   # 把事件侧车转发给仪表盘
```

最小客户端联调（另起终端直接对 stdio 播 JSON-RPC）：

```bash
python -m tui_gateway.entry <<< '{"jsonrpc":"2.0","method":"session.list","params":{},"id":1}'
# 输出 {"jsonrpc":"2.0","result":{...},"id":1} 或 {"jsonrpc":"2.0","error":{...},"id":1}
```