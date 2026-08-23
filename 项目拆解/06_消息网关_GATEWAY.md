# 06 消息网关_GATEWAY（扩展版）

> 一个进程接入全部消息平台：`gateway/` 统一了 Telegram、Discord、Slack、WhatsApp、Signal、QQ、微信、企业微信、元宝、Matrix 等平台，让用户在任意平台和同一个 agent 对话。本轮新增平台注册表和微信适配器简化版。

## 一、模块作用

- **负责**：平台接入（接收消息/发送消息/媒体）、消息路由（平台消息 ↔ Hermes 会话）、投递（含失败重试与送达账本）、钩子系统（平台事件前后置处理）、平台健康监控。
- **边界**：不负责对话逻辑（调 `run_agent`）；不负责会话持久化（用 `hermes_state` 的 `gateway_routing` 表）。
- **依赖**：`hermes_state.py`、`run_agent.py`、各平台 SDK（在 `[messaging]` extra 懒加载）。

## 二、关键文件

### 核心文件

| 文件路径 | 职责 |
|---|---|
| `gateway/config.py` | 网关配置（平台开关、代理、超时） |
| `gateway/platforms/base.py` | 平台公共设施：`MessageEvent`、`SendResult`、`MessageType` |
| `gateway/platforms/telegram.py` | Telegram Bot API 适配器 |
| `gateway/runner.py` | 网关主循环，协调所有平台适配器 |

### 本轮新增

| 文件路径 | 行数 | 职责 |
|---|---|---|
| `gateway/platform_registry.py` | 65 | 动态注册平台适配器，实例缓存 |
| `gateway/platforms/weixin.py` | 95 | 微信适配器 mock 版，context_token 机制 |
| `gateway/platforms/webhook.py` | 230 | 通用 Webhook 适配器（HMAC/幂等/速率限制） |
| `gateway/platforms/helpers.py` | 180 | 消息去重、Markdown清理、文本批处理聚合 |
| `gateway/platforms/_http_client_limits.py` | 50 | httpx 连接池优化配置 |

## 三、架构与代码详解

### 3.1 平台接入的公共底座

所有平台适配器共享 `platforms/base.py` 的数据类：

```python
# gateway/platforms/base.py
@dataclass
class MessageEvent:
    message_id: str
    chat_id: str
    text: str
    message_type: str  # "text" / "image" / "audio"
    raw: str = ""

@dataclass
class SendResult:
    success: bool
    message_id: str = ""
    error: str = ""

class MessageType:
    TEXT = "text"
    IMAGE = "image"
    AUDIO = "audio"
```

### 3.2 平台适配器模式

每个平台一个模块，实现「接收 → 归一化为内部事件 → 调 agent → 把回复渲染成平台格式」。

**平台注册表**（platform_registry.py）：

```python
# gateway/platform_registry.py
class PlatformRegistry:
    def __init__(self):
        self._adapters: Dict[str, Type[BaseAdapter]] = {}
        self._instances: Dict[str, BaseAdapter] = {}

    def register(self, name: str, adapter_class: Type[BaseAdapter]):
        self._adapters[name.lower()] = adapter_class

    def create_instance(self, name: str, **kwargs) -> Optional[BaseAdapter]:
        if name.lower() not in self._instances:
            self._instances[name.lower()] = self._adapters[name.lower()](**kwargs)
        return self._instances[name.lower()]
```

**设计要点**：生产版支持动态发现（扫描目录），repro 版简化为手动注册。实例缓存避免重复创建。

---

**微信适配器**（weixin.py）：

```python
# gateway/platforms/weixin.py
class WeixinAdapter(BaseAdapter):
    def __init__(self, bot_token="", mock_mode=True):
        self._context_token = f"wx_ctx_{int(time.time())}"

    async def handle_message(self, raw: str) -> Optional[MessageEvent]:
        data = json.loads(raw)
        # context_token 更新机制
        if "context_token" in data:
            self._context_token = data["context_token"]
        return MessageEvent(
            message_id=str(data.get("id")),
            chat_id=data.get("from", ""),
            text=data.get("content", ""),
            message_type=MessageType.TEXT,
        )

    async def send(self, event, text):
        # 每次回复必须携带 context_token
        ...
```

**context_token 机制**：微信 iLink Bot API 要求每次回复携带最新的 context_token，否则消息无法送达。这是微信适配器最特殊的设计点。

### 3.3 网关主循环

```
Telegram 消息 ─┐
Discord 消息 ──┼→ gateway 归一化 → run_agent 会话（经 gateway_routing 表定位会话）
Weixin 消息  ──┘        ↑
                回复经 delivery.py 回原平台
```

### 3.4 设计原因（为什么这么实现）

1. **平台适配器模式**：接新平台 = 新增一个适配器模块 + 注册，投递/会话逻辑零改动。
2. **公共设施下沉 platforms/base.py**：`MessageEvent`/`SendResult`/`MessageType` 集中定义，避免每个适配器重复声明。
3. **平台注册表缓存实例**：同一平台多次 `create_instance` 返回同一对象，避免状态不一致。
4. **context_token 机制**：微信 API 的设计约束，必须在每次回复时携带最新 token，否则消息丢失。

## 四、✨ 优点

1. **平台解耦清晰**：新平台只需实现 BaseAdapter 接口，网关主循环零改动。
2. **注册表支持运行时添加**：插件可通过 `registry.register()` 动态添加平台，无需重启。
3. **微信 context_token 机制正确实现**：每次消息自动更新 token，保证回复可达。

## 五、⚠️ 缺点

1. **微信适配器缺少加密处理**：生产版 weixin.py 实现 AES-128-ECB CDN 协议，repro 版仅 mock JSON 解析。
2. **平台注册表仅内存存储**：重启后所有注册丢失，生产版有持久化机制。
3. **缺少健康检查**：生产版有 `gateway_health.py` 定期检查平台连通性，repro 版缺失。

## 六、🛠️ 优化方向

### 短期（1-2 周）
- **添加平台健康检查**：定期检查各平台适配器连通性，失败时告警。
- **实现微信 AES 解密**：补全 CDN 媒体文件的解密逻辑。

### 中期（1-2 月）
- **持久化平台注册表**：支持配置驱动的静态注册，重启不丢失。
- **添加 WebSocket 长连接**：替代轮询，降低延迟。

## 七、运行/使用示例

```bash
# 启动网关
hermes gateway start

# 查看平台状态
hermes status

# 注册新平台
python -c "from gateway.platform_registry import PlatformRegistry; r = PlatformRegistry(); r.register('test', TestAdapter); print(r.list_registered())"
```