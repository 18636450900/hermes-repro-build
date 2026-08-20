# 13 Web仪表盘_WEB

> 浏览器管理台：React 19 + Vite + Tailwind v4 前端 + FastAPI 后端（`hermes dashboard` / `hermes serve` 共用同一个 `web_server.start_server`），管理配置、API 密钥、会话、工具、MCP、cron、技能、profile，并内嵌 xterm 终端与 3D 可视化。

## 一、模块作用

`web/`（前端 SPA）提供 20 个页面：会话列表/聊天（`ChatPage`，带 xterm 控制台 `HermesConsoleModal`）、配置编辑（`ConfigPage` 动态读 schema）、环境密钥（`EnvPage`）、cron 调度（`CronPage`）、MCP 管理、技能编辑、profile 构建器、插件、日志、系统状态等。`hermes_cli/web_routers/`（7 个 FastAPI 路由模块）提供 `/api/*` 管理接口；`hermes_cli/subcommands/dashboard.py` 定义 `dashboard` 与 `serve` 两个子命令——**同一个后端**，`dashboard` 开浏览器，`serve` 无头跑（桌面应用和远程后端用）。

依赖：前端依赖 `@hermes/shared`（WS URL 构造等）、`@nous-research/ui` 设计系统、`@xterm/*`、`@react-three/fiber`、`@observablehq/plot`；后端依赖 `fastapi`，路由通过 `hermes_cli.web_deps` 的延迟绑定访问 `web_server` 的共享状态。

## 二、关键文件

| 文件 | 职责 |
|---|---|
| `web/src/lib/api.ts` | 2663 行 API 客户端：`fetchJSON` 封装、base path 归一化、会话 token 注入、`?profile=` 管理作用域 |
| `web/src/pages/*.tsx` | 20 个页面组件（Chat/Config/Env/Cron/Mcp/Skills/Profiles/System…） |
| `web/src/components/HermesConsoleModal.tsx` | 基于 `@xterm/xterm` 的嵌入式终端，走 `/api/pty` WS |
| `hermes_cli/web_routers/sessions.py` | `GET /api/sessions` 等会话路由（拆成 3 个 router 保住注册顺序） |
| `hermes_cli/web_routers/{skills,tools,cron,mcp,profiles,git}.py` | 各自领域的 APIRouter |
| `hermes_cli/subcommands/dashboard.py` | `dashboard`/`serve` 子命令解析与启动参数 |
| `hermes_cli/web_server.py` | FastAPI 应用本体：挂 router、静态 SPA、WS、认证门 |

## 三、架构与代码详解

启动链路：`hermes dashboard` → `cmd_dashboard` → `web_server.start_server`（默认 127.0.0.1:9119）→ 启动前构建 SPA 到 `hermes_cli/web_dist/`（`--skip-build` 可跳过）→ FastAPI 同时服务静态 SPA 与 `/api/*`。`serve` 与 `dashboard` 共享同一 handler（`dashboard.py`）：

```python
serve_parser.set_defaults(func=cmd_dashboard, no_open=True, headless_backend=True)
```

`headless_backend=True` 时跳过 Web UI 构建、不服务 SPA——纯 JSON-RPC/WS 客户端（桌面应用、远程后端）永不加载前端资源。两个命令是"同一后端的两种外表"，桌面应用 spawn 的是 `serve` 而不是 `dashboard`。

后端路由按"原注册点"装回（`hermes_cli/web_routers/__init__.py`）：

```python
"""Extracted APIRouter modules for the dashboard web server.

Each module exposes ``router = APIRouter()`` (profiles additionally exposes
``sessions_router``) and is mounted by ``hermes_cli.web_server`` at the exact
point in module execution where the routes were originally registered, so
route-matching order is unchanged.  Shared web_server helpers/state are
reached through the late-binding seam in ``hermes_cli.web_deps``.
"""
```

因为 FastAPI 是按注册先后匹配路由的，`sessions.py` 宁可拆成 `list_router` / `search_router` / `manage_router` 三个 router，由 `web_server.py` 在原来三个注册点分别 `include_router`，保证路由表与拆分前逐字节一致。handler 通过 `late("_open_session_db_for_profile")` 这种延迟绑定访问 `web_server` 私有函数，`monkeypatch.setattr(web_server, "_helper", ...)` 的老测试照常工作。

会话列表接口（`hermes_cli/web_routers/sessions.py`）：

```python
@list_router.get("/api/sessions")
def get_sessions(
    # ``le=100`` caps the page size (idea from #39200): an unbounded limit
    # lets one request drag every session row (plus correlated-subquery
    # preview work) out of SQLite in a single hit.
    limit: int = Query(20, ge=0, le=100),
    offset: int = Query(0, ge=0),
    min_messages: int = 0,
    archived: str = "exclude",
    order: str = "created",
    ...
```

前端鉴权与 base path（`web/src/lib/api.ts`）：

```ts
const SESSION_HEADER = "X-Hermes-Session-Token";
function setSessionHeader(headers: Headers, token: string): void {
  if (!headers.has(SESSION_HEADER)) headers.set(SESSION_HEADER, token);
}
export const HERMES_BASE_PATH = readBasePath();
```

token 和 base path 都由后端**注入 index.html**（`window.__HERMES_SESSION_TOKEN__` / `__HERMES_BASE_PATH__`），前端永不 fetch token；反向代理前缀（`X-Forwarded-Prefix`）也由此归一化，SPA 无需重新构建即可部署在子路径。

嵌入式终端（`web/src/components/HermesConsoleModal.tsx`）：

```tsx
import { FitAddon } from "@xterm/addon-fit";
import { Unicode11Addon } from "@xterm/addon-unicode11";
import { WebLinksAddon } from "@xterm/addon-web-links";
import { Terminal as XtermTerminal } from "@xterm/xterm";
```

### 3.4 设计原因（为什么这么实现）

1. **FastAPI 后端 + React/Vite 前端**：Python 侧复用 CLI 的配置/会话代码（web_routers 与 hermes_cli 同仓），前端用成熟 React 生态——仪表盘是「管理界面」不是「另一个 agent」，复用优先于重造。
2. **xterm.js 内嵌终端**：浏览器里跑真实终端交互——复用开源 xterm 而非自研终端渲染，聚焦于会话管理而非终端模拟。
3. **7 个路由模块按域划分**：sessions/skills/tools/cron/mcp/profiles/git——每个路由对应一套业务域，前端按域调用，职责边界与 CLI 子命令对齐。
4. **dashboard 命令即后端**：`hermes dashboard` 一条命令拉起 FastAPI + 静态资源——单进程服务，无独立部署拓扑。
5. **与桌面应用共享 apps/shared 类型**：三端（TUI/Web/Desktop）协议类型单源化，防止前后端契约漂移。

## 四、✨ 优点

1. **`serve`/`dashboard` 共享后端**（`dashboard.py` 的 `headless_backend=True` 标记）。桌面应用、远程 SSH 后端、浏览器 UI 三路客户端复用同一个 gateway 进程模型，协议面只有 JSON-RPC/WS 一种，避免每界面各造一套后端。
2. **路由抽取保持了路由表字节不变**。`__init__.py` 的"在原注册点挂回"策略把拆分风险降到零：不用重放请求对比行为，`git diff` 只看得到移动。`late()` 延迟绑定同时保住 monkeypatch 兼容——这是大规模重构里少见的可验证拆分。
3. **认证内建且分层**。会话 token 由服务端注入、`X-Hermes-Session-Token` 头部随请求走；OAuth 门开启时 WS 升级从 `?token=` 换成单次 `?ticket=`（`__HERMES_AUTH_REQUIRED__` 标记）。`--insecure` 在 2026 年 6 月硬化后成为 no-op，公网绑定强制要求密码或 OAuth。
4. **管理面覆盖完整**。技能（`SkillEditorDialog`）、cron（`ScheduleBuilder`）、MCP、profile 构建器、插件安装都在 UI 内完成，且 `api.ts` 用 `PROFILE_SCOPED_PREFIXES` 表精确控制哪些端点追加 `?profile=`，作用域边界写在代码里而非文档里。
5. **展示层能力密度高**。xterm（终端模态）、`@react-three/fiber`（3D）、`@observablehq/plot`（分析页）、gsap 动效并存于一个 Vite 应用，仪表盘同时充当"管理台 + 监控台"两类产品。

## 五、⚠️ 缺点

1. **`hermes_cli/web_server.py` 仍是巨型单体**（`include_router` 散落在 487 到 14733 行之间）。路由体拆走了，但 OAuth、WS 会话、PTY、插件服务等仍挤在一个文件。绕开：沿用 `web_routers` 的"延迟绑定 + 原注册点挂回"模板继续拆。
2. **前端与后端的契约是手写双份**。`api.ts` 里的 URL 与 Python 端的 `@router.get(...)` 没有共享 schema 生成，`/api/sessions` 改个参数名，前端只有在运行时才炸。绕开：后端加 OpenAPI 导出 + 前端 `openapi-typescript` 生成类型。
3. **开发模式双服务割裂**。Vite dev server + 9119 FastAPI 并存，`web/README.md` 明确警告 `hermes dashboard` 服务的是 `web_dist/` 构建产物而非 dev server——改前端代码忘记 `npm run build` 时"改动看不见"，是新人最容易踩的坑。
4. **管理端点面广、权限粒度粗**。`?profile=` 作用域只到"机器级 vs profile 级"两级，单端点细粒度授权（如"只读技能的查看者"）不存在；公网部署必须依赖反向代理 + 平台层认证。
5. **前端测试薄弱**。`web/` 仅有 `ChatPage.test.tsx`、pty 组合类少数 vitest，核心页面（Config/Cron/Mcp/Profiles）无组件测试，回归主要靠手工与 e2e。

## 六、🛠️ 优化方向

- **短期（1-2 周）**：给 `api.ts` 的关键端点（sessions、cron、skills 三个系列）补 vitest，用 mock fetch 断言 URL 与 `?profile=` 追加逻辑。理由：`PROFILE_SCOPED_PREFIXES` 表已多次因漏加前缀出 bug，测试成本低收益直接。
- **中期（1-2 月）**：OpenAPI → 前端类型生成。FastAPI 侧开 `/api/openapi.json` 导出，前端用 `openapi-typescript` 生成 `paths` 类型，`api.ts` 的 `fetchJSON` 泛型化。理由：消灭契约双写，改后端字段名时前端编译期报错。
- **长期（3 月+）**：把 ChatPage 的会话体验与桌面应用渲染层合并为共享组件包（基于 `apps/shared`），Web 与 Desktop 同一套消息流渲染。理由：两处已各自实现 streaming markdown、tool 摘要、代码高亮，成本翻倍且行为已开始漂移。

## 七、运行/使用示例

```bash
hermes dashboard                 # 启动后端 + 构建 SPA + 自动开浏览器（:9119）
hermes dashboard --no-open       # 不自动开浏览器
hermes dashboard --skip-build    # 跳过 npm build，直接服务已有 web_dist/（无 npm 环境用）
hermes serve                     # 无头后端：桌面应用/远程客户端用，不服务 SPA
hermes dashboard --stop          # 结束所有 dashboard/serve 进程（扫描命令行 + SIGTERM）

# 开发模式（HMR + API 代理）
python -m hermes_cli.main web --no-open   # 终端 1：后端
cd web && npm run dev                     # 终端 2：Vite（/api 代理到 9119）
```

API 直接验证：

```bash
curl -s 'http://127.0.0.1:9119/api/sessions?limit=5' -H 'X-Hermes-Session-Token: <index.html 里注入的 token>'
```