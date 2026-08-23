"""Webhook 平台适配器（复现版补充）。

⚠️ [REPRO-ADDED] 此文件为复现版补充，生产版为 gateway/platforms/webhook.py（1462行）。
【作用】接收来自 GitHub、GitLab、Stripe 等外部服务的 HTTP POST，
触发 Agent 处理并可选地回复到指定平台。

【安全特性】
- HMAC 签名验证
- 速率限制
- 幂等性缓存

参考生产版 gateway/platforms/webhook.py（简化自 1462 行核心功能）。
"""

import asyncio
import hashlib
import hmac
import json
import logging
import time
from typing import Any, Dict, Optional

try:
    from aiohttp import web
    AIOHTTP_AVAILABLE = True
except ImportError:
    AIOHTTP_AVAILABLE = False
    web = None  # type: ignore

from gateway.platforms.base import BasePlatformAdapter, MessageEvent, SendResult
from gateway.platforms.helpers import MessageDeduplicator

logger = logging.getLogger(__name__)

DEFAULT_PORT = 8644
_INSECURE_NO_AUTH = "INSECURE_NO_AUTH"


class WebhookAdapter(BasePlatformAdapter):
    """通用 Webhook 接收器，从 HTTP POST 触发 Agent 运行。

    【配置项】（通过 config.yaml platforms.webhook.extra 设置）
    - port: 监听端口（默认 8644）
    - secret: HMAC 签名密钥（必需，测试用可设为 INSECURE_NO_AUTH）
    - routes: 路由配置列表
    - rate_limit: 每分钟请求数限制（默认 30）
    - max_body_bytes: 最大请求体大小（默认 1MB）

    【使用示例】
    ```yaml
    platforms:
      webhook:
        extra:
          port: 8644
          secret: "your-hmac-secret"
          routes:
            github:
              events: ["push", "pull_request"]
              deliver: telegram
    ```
    """

    def __init__(self, config):
        super().__init__(config, "webhook")
        extra = config.extra or {}
        self._port = int(extra.get("port", DEFAULT_PORT))
        self._secret = extra.get("secret", "")
        self._routes = extra.get("routes", {})
        self._rate_limit = int(extra.get("rate_limit", 30))
        self._max_body_bytes = int(extra.get("max_body_bytes", 1_048_576))

        # 幂等性缓存：防止 webhook 重试导致重复执行
        self._seen_ids: Dict[str, float] = {}
        self._dedup = MessageDeduplicator(max_size=1000, ttl_seconds=3600)

        # 速率限制：记录每个路由最近 N 秒内的请求时间
        self._rate_windows: Dict[str, list] = {}

        self._runner = None

    async def connect(self, *, is_reconnect=False):
        if not AIOHTTP_AVAILABLE:
            self._set_fatal_error(
                "webhook_deps_missing",
                "aiohttp is required for webhook adapter",
                retryable=False,
            )
            return False

        # 验证路由配置
        for name, route in self._routes.items():
            secret = route.get("secret", self._secret)
            if not secret:
                raise ValueError(
                    f"Webhook route '{name}' needs a secret. "
                    f"Set 'secret' on route or globally."
                )
            # 安全检查：INSECURE_NO_AUTH 只能用于本地测试
            if secret == _INSECURE_NO_AUTH:
                logger.warning(
                    "[webhook] Route '%s' uses INSECURE_NO_AUTH — local testing only!",
                    name,
                )

        app = web.Application(client_max_size=self._max_body_bytes)
        app.router.add_post("/webhooks/{route_name}", self._handle_webhook)
        app.router.add_get("/health", self._handle_health)

        self._runner = web.AppRunner(app)
        await self._runner.setup()
        site = web.TCPSite(self._runner, "0.0.0.0", self._port)
        await site.start()

        self._mark_connected()
        logger.info("[webhook] Listening on port %d — routes: %s", self._port, list(self._routes.keys()))
        return True

    async def disconnect(self):
        if self._runner:
            await self._runner.cleanup()
            self._runner = None
        self._mark_disconnected()

    async def send(self, chat_id, content, reply_to=None, metadata=None):
        """将 Agent 响应投递到配置的目的地。"""
        # chat_id 格式: "webhook:{route}:{delivery_id}"
        parts = str(chat_id).split(":")
        if len(parts) < 3 or parts[0] != "webhook":
            logger.warning("[webhook] Unknown chat_id format: %s", chat_id)
            return SendResult(success=False, error="Unknown chat_id format")

        route_name = parts[1]
        delivery = parts[2] if len(parts) > 2 else "log"
        route_config = self._routes.get(route_name, {})

        if delivery == "log":
            logger.info("[webhook] Response for %s: %s", chat_id, content[:200])
            return SendResult(success=True)

        # 跨平台投递
        if self.gateway_runner and delivery in self.gateway_runner._platforms:
            target = self.gateway_runner._platforms[delivery]
            return await target.send(chat_id, content)

        logger.warning("[webhook] Unknown delivery type: %s", delivery)
        return SendResult(success=False, error=f"Unknown delivery type: {delivery}")

    # ------------------------------------------------------------------
    # HTTP 处理
    # ------------------------------------------------------------------

    async def _handle_health(self, request):
        return web.json_response({"status": "ok"})

    async def _handle_webhook(self, request):
        route_name = request.match_info["route_name"]
        route_config = self._routes.get(route_name, {})

        # 速率限制检查
        if not self._check_rate_limit(route_name):
            return web.json_response(
                {"error": "rate limited"}, status=429
            )

        # 幂等性检查
        delivery_id = request.headers.get("X-Webhook-Id") or request.headers.get("X-ID")
        if delivery_id and not self._dedup.is_duplicate(delivery_id):
            logger.info("[webhook] Duplicate delivery %s, skipping", delivery_id)
            return web.json_response({"status": "ignored"})

        # HMAC 签名验证
        secret = route_config.get("secret", self._secret)
        if secret and secret != _INSECURE_NO_AUTH:
            if not self._verify_hmac(request, secret):
                return web.json_response(
                    {"error": "invalid signature"}, status=401
                )

        # 读取请求体
        body = await request.text()
        if len(body.encode()) > self._max_body_bytes:
            return web.json_response(
                {"error": "payload too large"}, status=413
            )

        # 记录幂等性
        if delivery_id:
            self._dedup.discard(delivery_id)  # 首次接受

        # 构建事件并路由
        event = self._build_event(route_name, body, request.headers)
        if event:
            asyncio.create_task(self.gateway_runner._process_event(event))

        return web.json_response({"status": "accepted"})

    def _check_rate_limit(self, route_name: str) -> bool:
        """检查是否超过速率限制。"""
        now = time.time()
        window = self._rate_windows.get(route_name, [])
        # 清理过期条目
        window = [t for t in window if now - t < 60]
        if len(window) >= self._rate_limit:
            self._rate_windows[route_name] = window
            return False
        window.append(now)
        self._rate_windows[route_name] = window
        return True

    @staticmethod
    def _verify_hmac(request, secret: str) -> bool:
        """验证 HMAC-SHA256 签名。"""
        signature = request.headers.get("X-Hub-Signature-256", "")
        if not signature:
            return False
        # 格式: sha256=hexdigest
        expected_hash = signature.split("=", 1)[1] if "=" in signature else ""
        body = asyncio.get_event_loop().run_until_complete(request.read())
        computed = hmac.new(
            secret.encode(), body, hashlib.sha256
        ).hexdigest()
        return hmac.compare_digest(computed, expected_hash)

    def _build_event(self, route_name: str, body: str, headers) -> Optional[MessageEvent]:
        """将 webhook 请求转换为 MessageEvent。"""
        try:
            payload = json.loads(body) if body else {}
        except json.JSONDecodeError:
            payload = {"raw": body}

        event_type = headers.get("X-GitHub-Event") or headers.get("X-Gitlab-Event") or "webhook"

        return MessageEvent(
            chat_id=f"webhook:{route_name}:general",
            text=f"[Webhook {event_type}] {route_name}",
            metadata={"route": route_name, "payload": payload, "headers": dict(headers)},
        )
