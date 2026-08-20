# 15 原生与协议_NATIVE_ACP

> 边界能力舱：`native/fts5_cjk`（Rust 写的 SQLite FTS5 中文分词器）、`acp_adapter/`（ACP 标准协议服务器，让 Hermes 化身通用 agent 服务）、`mcp_serve.py`（MCP 服务器）——这三块让 Hermes 既「融得进生态」又「接得出标准」。

## 一、模块作用

- **负责**：①中文全文搜索的分词（native/fts5_cjk，SQLite 扩展）；②ACP（Agent Client Protocol v0.9）服务器——外部客户端可用标准协议驱动 Hermes；③MCP 服务器（mcp_serve.py + agent/transports/hermes_tools_mcp_server.py）——把 Hermes 工具暴露成 MCP 工具给其他 agent 用。
- **边界**：不负责业务逻辑；纯协议/原生层。
- **依赖**：SQLite（fts5）、mcp SDK（`[mcp]` extra）、agent-client-protocol（`[acp]` extra）。

## 二、关键文件

| 文件路径 | 职责 |
|---|---|
| `native/fts5_cjk/` | Rust 项目（Cargo.toml + src/）：SQLite FTS5 中文分词扩展 |
| `acp_adapter/entry.py` | ACP 入口：`main()`（220 行）、参数解析、`_run_setup`（165）、`_run_check`（158） |
| `acp_adapter/server.py` | ACP 服务器核心：资源处理（`_resource_display_name` 258、`_format_resource_text` 349） |
| `acp_adapter/session.py` | 会话翻译（ACP 会话 ↔ Hermes 会话） |
| `acp_adapter/tools.py` | 工具协议翻译（ACP 工具调用 ↔ Hermes 工具） |
| `acp_adapter/auth.py` / `permissions.py` / `provenance.py` / `edit_approval.py` | 认证、权限、溯源、编辑审批 |
| `mcp_serve.py`（1060 行） | MCP 服务器实现 |
| `agent/transports/hermes_tools_mcp_server.py` | Hermes 工具 → MCP 工具桥 |

### 复现版 ACP Adapter（本轮新增）

| 文件路径 | 行数 | 职责 |
|---|---|---|
| `acp_adapter/core.py` | 135 | AcpServer + AcpSession + AcpToolRegistry |

## 三、架构与代码详解

### 3.1 为什么需要原生分词器（native/fts5_cjk）

SQLite FTS5 默认分词器按空格/标点切词，中文不分词时整句是「一个词」，搜索「记忆」匹配不到「记住了」。`native/fts5_cjk` 用 Rust 实现中文分词（按词典/规则切分），编译成 SQLite 扩展加载，让 FTS5 索引真正理解中文。它服务于 05 模块的 `SessionSearchMixin`——中文用户的会话搜索质量全靠它。

### 3.2 ACP 服务器（acp_adapter）

ACP（Agent Client Protocol）是 agent 之间的标准协议（v0.9，`[acp]` extra 锁 `agent-client-protocol==0.9.0`）。`acp_adapter` 把 Hermes 包成一个标准 ACP 服务器：

```python
# acp_adapter/entry.py:220
def main(argv: list[str] | None = None) -> None:   # hermes-acp 命令入口
# acp_adapter/server.py:258
def _resource_display_name(uri: str, name: str | None = None, ...) -> str:
```

分层对应清晰：`session.py` 双向翻译会话（ACP 的 session 概念 ↔ Hermes 的 session_id）、`tools.py` 翻译工具调用、`permissions.py`/`provenance.py`/`edit_approval.py` 把 Hermes 的审批/溯源能力映射到 ACP 协议对应字段。认证走 `auth.py`。入口提供 `--check`（自检）与 `--setup`（初始化浏览器等依赖）子命令。

```python
# pyproject.toml
[project.scripts]
hermes-acp = "acp_adapter.entry:main"
```

### 3.3 MCP 服务器（mcp_serve.py）

MCP（Model Context Protocol）是工具/上下文共享标准。`mcp_serve.py` 把 Hermes 的能力暴露为 MCP 服务；反向的 `hermes_tools_mcp_server.py` 把 Hermes 的工具集打包成 MCP 工具供外部宿主调用——两个方向都打通。

### 3.4 设计原因（为什么这么实现）

1. **中文搜索必须原生分词（native/fts5_cjk）**：SQLite FTS5 默认分词器按空格切，中文整句=一个 token，搜索「记忆」匹配不到「记住了」——中文分词是搜索质量的物理前提，只能原生解决（Rust 扩展内嵌 SQLite）。
2. **ACP 适配器（非重写）**：把 Hermes 包成标准 ACP 服务器（hermes-acp），而不是新写一个 agent——协议层翻译（session/tools/permissions），资产全复用。
3. **权限/溯源/审批协议化**：edit_approval/provenance 映射进 ACP 协议字段——安全语义跨协议不丢失，不是简单透传。
4. **MCP 双向打通**：mcp_serve.py 暴露 Hermes 能力，hermes_tools_mcp_server.py 把 Hermes 工具打包给外部宿主——进出一个方向都通，生态互操作完整。
5. **`--check`/`--setup` 入口自检**：协议服务部署可验证（含浏览器等依赖自动补装）——服务化产品必须有可验证的部署入口。
6. **复现版三层结构清晰**：`AcpSession`（会话状态）→ `AcpToolRegistry`（工具注册）→ `AcpServer`（请求分发），便于理解 ACP 协议架构。

## 四、✨ 优点

### 1. 中文搜索的工程性解决
- 分词器原生内嵌（Rust + SQLite 扩展），离线、低延迟、无外部服务依赖——中文用户搜索质量是产品级保障而非补丁。

### 2. ACP 适配让 Hermes 融入 agent 生态
- 任何支持 ACP 的宿主/IDE 可直接驱动 Hermes，`hermes-acp` 一键起服务——能力消费方不用改代码。

### 3. 权限/溯源/审批协议化
- 不是简单透传：Hermes 的 edit_approval、provenance 被映射进 ACP 协议字段，安全语义跨协议不丢失。

### 4. MCP 双向打通
- 既当 MCP 服务器（暴露能力），又当 MCP 客户端（`tools/mcp_tool.py` 消费外部 MCP），生态互操作完整。

### 5. 入口自检完备
- `--check`/`--setup` 子命令让部署可验证，配合 `_run_setup_browser` 自动补依赖。

## 五、⚠️ 缺点

### 1. 原生扩展构建成本
- **具体**：fts5_cjk 需按平台编译（无 cp314 wheel 时更麻烦），Windows 需预编译或本地 cargo。
- **影响**：非标准 Python 环境安装失败时中文搜索静默退化。
- **绕开**：随官方安装包分发预编译扩展。

### 2. ACP 协议版本锁定
- **具体**：锁 `agent-client-protocol==0.9.0`，协议升级需整体适配。
- **影响**：生态新特性滞后。

### 3. MCP/ACP 双协议维护
- **具体**：两套协议翻译层（MCP 与 ACP）各自维护工具/会话映射，共性未抽象。
- **影响**：新增工具需在两处注册翻译逻辑。

### 4. 会话翻译有损
- **具体**：ACP/MCP 的会话模型与 Hermes 会话模型不完全同构（如 cwd、平台来源字段），`session.py` 里 `_translate_acp_cwd` 这类归一化函数说明存在语义裁剪。
- **影响**：跨协议会话恢复可能丢平台细节。

## 六、🛠️ 优化方向

### 短期（1-2 周）
- **预编译产物发布**：native 构建进发布流水线，随 wheel 分发（对应缺点 1）。

### 中期（1-2 月）
- **协议翻译共用中间层**：定义「Hermes 工具中间表示」，MCP/ACP 只做格式转换，工具注册一次全通（对应缺点 3）。

### 长期（3+ 月）
- **会话模型对齐**：扩展中间表示承载 cwd/平台等语义，消除有损翻译（对应缺点 4）。

## 七、运行/使用示例

> 注：`mcp_serve.py` 无 argparse/`--help`（源码无 `__main__` 保护，直接执行 `asyncio.run` 启动 stdio 服务器）。

```bash
# 启动 ACP 服务器（hermes-acp 入口，--check 自检）
"H:/ai_project/hermes-repro-venv/Scripts/python.exe" -m acp_adapter --check

# MCP 服务器（stdio 模式，直接启动；/mcp serve 也可从 hermes CLI 进入）
"H:/ai_project/hermes-repro-venv/Scripts/python.exe" mcp_serve.py

# 构建中文分词扩展（需 Rust 工具链）
cd native/fts5_cjk && cargo build --release
```