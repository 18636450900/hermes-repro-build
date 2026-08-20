# 11 模型提供商_PROVIDERS

> 模型即插即用层：`providers/`（3 文件）是提供商注册中心，`agent/` 下的适配器处理各家协议差异——`hermes model` 一条命令切换模型，不重启、不改代码。

## 一、模块作用

- **负责**：提供商档案（ProviderProfile：名称/默认模型/API 端点/认证方式）的注册与发现；模型切换命令；各提供商协议的适配（认证、流式、工具调用格式）。
- **边界**：不负责 LLM 传输细节（那是 `agent/transports/`）；不负责密钥存储（那是 `agent/secret_sources/`）。
- **依赖**：`agent/transports/`（chat_completions/anthropic/bedrock/codex）、各提供商 SDK（extras 懒加载）。

## 二、关键文件

| 文件路径 | 职责 |
|---|---|
| `providers/base.py` | `ProviderProfile`（39 行）——提供商档案数据类 |
| `providers/__init__.py` | 注册中心：`register_provider`（56）、`get_provider_profile`（70）、`list_providers`（81）、`_discover_providers`（271） |
| `agent/transports/chat_completions.py` | OpenAI 兼容端点传输（覆盖大多数提供商） |
| `agent/transports/anthropic.py` / `bedrock.py` / `codex.py` | 原生协议传输 |
| `agent/anthropic_adapter.py` / `bedrock_adapter.py` / `azure_identity_adapter.py` / `codex_responses_adapter.py` | 各家认证/响应差异适配 |
| `hermes_cli/subcommands/model.py` + `hermes_cli/main.py:cmd_model`（3516） | `hermes model` 命令 |

## 三、架构与代码详解

### 3.1 ProviderProfile 档案

```python
# providers/base.py:39
class ProviderProfile:
```

一个 Profile 描述一个提供商的元信息（默认模型、base_url、是否需要 API key 等）。注册中心以 name 为键管理：

```python
# providers/__init__.py:56
def register_provider(profile: ProviderProfile) -> None:
# providers/__init__.py:70
def get_provider_profile(name: str) -> ProviderProfile | None:
# providers/__init__.py:81
def list_providers() -> list[ProviderProfile]:
```

### 3.2 发现机制：三路来源

```python
# providers/__init__.py:149
def _discover_entry_point_providers() -> None:   # ① entry_points（已安装包声明）
# providers/__init__.py:111
def _import_plugin_dir(plugin_dir: Path, source: str) -> None:  # ② 插件目录（plugins/model-providers）
# providers/__init__.py:271
def _discover_providers() -> None:               # ③ 汇总调度（含内置）
```

提供商可来自：内置列表、entry_points（第三方包）、`plugins/model-providers` 插件目录——所以第三方提供商可以做成插件分发。

### 3.3 传输层如何消化差异

大多数提供商走 OpenAI 兼容端点（`transports/chat_completions.py`）；协议不兼容的走专用传输（Anthropic 消息 API、AWS Bedrock、OpenAI Responses/Codex）。适配器层（`*_adapter.py`）处理认证（Azure Entra 身份、Bedrock SigV4）与响应格式归一化——上层 `AIAgent` 只面对统一事件流。

### 3.4 切换流程

`hermes model` → 更新配置中的 provider/model → 下次会话按新 Profile 建 transport。传输实例按会话创建，所以切换不需要重启进程。

### 3.4 设计原因（为什么这么实现）

1. **ProviderProfile 档案与实现分离**：大多数提供商走 OpenAI 兼容端点（chat_completions 传输），档案只描述「它是谁、默认模型、端点在哪」——新增提供商 90% 场景不写协议代码。
2. **三路发现（内置 + entry_points + 插件目录）**：第三方提供商可做成插件分发，不用 fork 主仓——生态扩展不设中心化审核门槛。
3. **协议差异收进适配器（*_adapter.py）**：Azure 的 Entra 身份、Bedrock 的 SigV4 签名、Codex 的 Responses API——认证/响应差异被适配器隔离，主循环只面对统一事件流。
4. **编译期拒绝 vs 运行期失败**：requires-python 上限让 uv 在解析期拒绝 3.14，避免安装期才炸——错误前置原则贯彻到环境层。
5. **懒安装（lazy_deps.py）**：不选的提供商 SDK 不装——供应链攻击面与安装体积双降（Mini Shai-Hulud 蠕虫的直接教训）。

## 四、✨ 优点

### 1. 档案与实现分离
- 加一个新提供商多数情况只需一个 `ProviderProfile` + 走 chat_completions 传输，协议特殊才写适配器——「30+ 模型、零锁定」的工程基础。

### 2. 三路发现机制
- 内置 + entry_points + 插件目录，第三方提供商可独立分发，不 fork 主仓。

### 3. 懒加载依赖
- 提供商 SDK 全在 extras（`[anthropic]`/`[firecrawl]` 等），`lazy_deps.py` 首次使用才装——不选就不装，供应链攻击面最小化（pyproject 注释里的 Mini Shai-Hulud 蠕虫教训）。

### 4. 协议差异收敛在适配器
- 认证/流式差异被 `*_adapter.py` 隔离，主循环不感知各家怪癖。

### 5. 运行时切换
- 传输按会话创建，`/model` 或 `hermes model` 即时生效，无需重启。

## 五、⚠️ 缺点

### 1. OpenAI 兼容传输是最大公约数
- **具体**：走 chat_completions 的提供商只能暴露 OpenAI 支持的能力（如无原生工具调用风格的提供商需降级）。
- **影响**：新协议特性（如 Anthropic prompt caching）只有原生传输能用。

### 2. Profile 元数据无 schema 校验
- **具体**：`ProviderProfile` 字段无 pydantic 校验（对比 03 模块的 pydantic 2.13 依赖）。
- **影响**：插件注册错误档案时错误信息不友好。

### 3. 适配器与传输职责时有重叠
- **具体**：`*_adapter.py` 与 `transports/*.py` 的边界靠约定，新读者易混淆。

### 4. 模型别名维护靠手工
- **具体**：cli.py 里有 `_reverse_alias_for_display`（132 行）这类别名逻辑，模型名映射散落各处。

## 六、🛠️ 优化方向

### 短期（1-2 周）
- **ProviderProfile 加 pydantic 校验**：插件注册即校验，错误早暴露（对应缺点 2）。

### 中期（1-2 月）
- **适配器/传输职责文档化**：在 providers/README.md 补边界定义，消除二义性（对应缺点 3）。
- **模型别名集中化**：别名表收敛到 providers 模块（对应缺点 4）。

### 长期（3+ 月）
- **能力协商**：Profile 声明能力位（tools/vision/caching…），上层按能力路由，替代「OpenAI 兼容即一切」（对应缺点 1）。

## 七、运行/使用示例

```bash
# 交互选择提供商和模型（无参进入选择界面；--refresh 刷新模型目录）
"H:/ai_project/hermes-repro-venv/Scripts/hermes.exe" model

# 指定提供商+模型（对话内也支持 /model provider:model）
"H:/ai_project/hermes-repro-venv/Scripts/hermes.exe" model openrouter:anthropic/claude-sonnet-4

# 其他实测可用参数（hermes_cli/subcommands/model.py）：--portal-url / --inference-url / --client-id / --scope（Nous OAuth 登录用）
```