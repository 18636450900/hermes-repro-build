"""网关运行器（重现版 9c：多平台协调 + 会话路由）。"""

import asyncio
import logging
from typing import Any, Dict, List, Optional

from gateway.platforms.base import BaseAdapter
from hermes_state import SessionDB

logger = logging.getLogger(__name__)


class GatewayRunner:
    """网关运行器：协调多个平台适配器，管理会话路由。

    为什么使用 asyncio：消息网关是异步 I/O 密集型任务，
    需要同时监听多个平台、处理并发消息。asyncio 是 Python 原生的
    异步框架（生产版同款，见 05_网关架构_GATEWAY.md）。
    """

    def __init__(
        self,
        adapters: List[BaseAdapter],
        db_path: str,
        provider: str = "openai",
        model: str = "",
        api_key: Optional[str] = None,
    ):
        self._adapters = adapters
        self._db_path = db_path
        self._provider = provider
        self._model = model
        self._api_key = api_key
        self._running = False
        self._tasks: List[asyncio.Task] = []

    async def start(self) -> None:
        """启动所有适配器并持续运行。

        为什么逐个启动：每个适配器可能有不同的初始化步骤
        （如连接 WebSocket、建立 WebSocket 连接），
        逐个启动便于错误隔离和日志记录。
        """
        logger.info(f"Starting gateway with {len(self._adapters)} platform(s)")
        self._running = True

        for adapter in self._adapters:
            await adapter.start()
            platform_name = await adapter.get_platform_name()
            logger.info(f"  {platform_name} adapter started")

    async def stop(self) -> None:
        """停止所有适配器。"""
        logger.info("Stopping gateway")
        self._running = False

        for adapter in self._adapters:
            await adapter.stop()

        # 取消所有后台任务
        for task in self._tasks:
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass

    async def run(self) -> None:
        """持续运行网关直到 stop() 被调用。

        为什么用空循环：网关 runner 是"守护进程"角色，
        真正的消息处理在适配器的轮询/回调中完成。
        此方法只负责维持事件循环活跃。
        """
        while self._running:
            await asyncio.sleep(1)

    async def handle_platform_message(
        self, adapter: BaseAdapter, message: Dict[str, Any]
    ) -> Optional[str]:
        """处理来自某个平台的单条消息。

        为什么参数化 adapter：同一 runner 可能服务多个平台，
        需要知道消息来源以便构造正确的 session_key。
        """
        if not self._running:
            return None

        platform_name = await adapter.get_platform_name()
        logger.info(f"Handling message from {platform_name}")

        # 构建 session_key 并调用 AIAgent 处理
        session_key = f"{platform_name}:{message.get('chat_id', 'general')}"
        user_text = message.get("text", "")

        # 从 session_key 获取或创建会话
        db = SessionDB(self._db_path)
        session_id = db.create_session(title=session_key)

        # 调用 agent 处理消息（无 API key 时返回占位响应）
        try:
            from run_agent import AIAgent
            agent = AIAgent(
                provider=self._provider,
                model=self._model,
                api_key=self._api_key,
                session_id=session_id,
            )
            result = agent.run_conversation(user_text)
            return result.get("final_response", str(result))
        except ValueError as exc:
            if "api_key" in str(exc).lower():
                # 没有 API key 时返回占位响应（用于测试和演示）
                return f"[Mock Gateway Response] {user_text}"
            raise