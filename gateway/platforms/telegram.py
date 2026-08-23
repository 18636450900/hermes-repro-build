"""Telegram 平台适配器（重现版 9b：mock 模式）。"""

import asyncio
import logging
from typing import Any, Dict, Optional

from gateway.platforms.base import BaseAdapter

logger = logging.getLogger(__name__)


class TelegramAdapter(BaseAdapter):
    """Telegram Bot 适配器（mock 模式用于测试，无需真实 bot token）。

    为什么支持 mock 模式：重现版不需要真实 Telegram API 调用，
    通过设置 TELEGRAM_BOT_TOKEN=mocker 进入 mock 模式进行测试。
    生产版需要真实的 bot token 和 webhooks/long polling。
    """

    def __init__(self, bot_token: str = "", loop: Optional[asyncio.AbstractEventLoop] = None):
        self._bot_token = bot_token
        self._is_mock = bot_token == "mocker" or not bot_token
        self._loop = loop
        self._running = False
        self._poll_task: Optional[asyncio.Task] = None

    async def start(self) -> None:
        """启动 Telegram 监听（mock 模式直接返回）。"""
        if self._is_mock:
            logger.info("Telegram adapter started in mock mode")
            self._running = True
            return

        # 生产版：启动 long polling 或 webhook
        logger.info(f"Telegram adapter starting with token: {self._bot_token[:8]}...")
        self._running = True
        # self._poll_task = asyncio.create_task(self._poll_updates())

    async def stop(self) -> None:
        """停止 Telegram 监听。"""
        self._running = False
        if self._poll_task:
            self._poll_task.cancel()
            try:
                await self._poll_task
            except asyncio.CancelledError:
                pass
        logger.info("Telegram adapter stopped")

    async def get_platform_name(self) -> str:
        """返回平台名称。"""
        return "telegram"

    async def handle_message(self, message: Dict[str, Any]) -> Optional[str]:
        """处理收到的消息，返回 agent 响应。

        参数:
            message: Telegram 消息格式（简化）
                     {
                         "message_id": int,
                         "from": {"id": int, "is_bot": bool, "first_name": str},
                         "chat": {"id": int, "type": str},
                         "date": int,
                         "text": str,
                     }

        返回:
            agent 响应文本，如果无需响应则返回 None
        """
        if not self._running:
            return None

        # 提取文本和会话信息
        text = message.get("text", "").strip()
        if not text:
            return None

        # 过滤机器人自己发的消息
        from_user = message.get("from", {})
        if from_user.get("is_bot", False):
            return None

        # 构造 session_key（基于 chat id）
        chat_id = message.get("chat", {}).get("id")
        session_key = f"telegram:{chat_id}"

        logger.info(f"Received message from {session_key}: {text[:50]}...")

        # 调用网关 runner 处理消息（如果已绑定）
        if hasattr(self, '_gateway_runner') and self._gateway_runner:
            # 消息转发给 runner 处理
            return None

        # 默认返回占位响应（测试用 mock 模式）
        return f"[Mock Telegram Response] 收到消息: {text}"