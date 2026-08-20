"""微信 WeChat 平台适配器（简化版）。

中文学习注释：
生产版 weixin.py 2449 行，实现：
- 长轮询 getupdates 获取消息
- AES-128-ECB 加密 CDN 协议处理媒体文件
- context_token 机制（每次回复必须带上最新的 token）
- QR 码登录辅助

repro 版简化为：模拟长轮询 + 简化消息处理。
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
from typing import Any, Dict, List, Optional

from gateway.platforms.base import BaseAdapter, MessageEvent, MessageType, SendResult

logger = logging.getLogger(__name__)


class WeixinAdapter(BaseAdapter):
    """微信个人号适配器（mock 模式）。

    生产版使用腾讯 iLink Bot API，这里简化为：
    - mock_mode=True 时：模拟收到消息
    - mock_mode=False 时：需要真实 API token
    """

    def __init__(self, bot_token: str = "", mock_mode: bool = True):
        super().__init__()
        self._token = bot_token
        self._mock_mode = mock_mode
        self._context_token = f"wx_ctx_{int(time.time())}"
        self._last_update_id = 0

    async def get_platform_name(self) -> str:
        return "weixin"

    async def start(self) -> None:
        """启动长轮询循环（mock 模式跳过）。"""
        if self._mock_mode:
            logger.info("[Weixin] Mock mode: simulating message poll")
        else:
            logger.info("[Weixin] Starting real long-poll")

    async def stop(self) -> None:
        """停止适配器。"""
        logger.info("[Weixin] Stopped")

    async def handle_message(self, raw: str) -> Optional[MessageEvent]:
        """处理收到的微信消息。

        生产版：解析 iLink Bot JSON，提取 content/mediadata/context_token。
        repro 版：简化为从 JSON 提取 text。
        """
        try:
            data = json.loads(raw)
            msg_type = data.get("type", "text")
            content = data.get("content", "")
            sender = data.get("from", "unknown")

            # context_token 更新（生产版关键机制）
            if "context_token" in data:
                self._context_token = data["context_token"]

            return MessageEvent(
                message_id=str(data.get("id", self._last_update_id)),
                chat_id=sender,
                text=content,
                message_type=MessageType.TEXT,
                raw=raw,
            )
        except (json.JSONDecodeError, KeyError) as e:
            logger.warning(f"[Weixin] Failed to parse message: {e}")
            return None

    async def send(self, event: MessageEvent, text: str) -> SendResult:
        """发送消息到微信。

        生产版：通过 iLink Bot API 发送，需要带上 context_token。
        repro 版：mock 返回成功。
        """
        logger.debug(f"[Weixin] Sending to {event.chat_id}: {text[:50]}...")
        return SendResult(success=True, message_id=f"wx_resp_{int(time.time())}")

    def get_context_token(self) -> str:
        """获取当前 context_token（每次回复必须携带）。"""
        return self._context_token