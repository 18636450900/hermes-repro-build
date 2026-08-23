"""TUI 基础（重现版 12a：状态展示 + 简单对话流）。"""

import asyncio
import logging
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


class SimpleTUI:
    """简化版 TUI——状态展示 + 简单对话流。

    为什么简化：生产版 TUI 基于 Ink（React）+ JSON-RPC 过 stdio，
    重现版先做一个可运行的终端版本，核心交互逻辑相通。
    12a：状态展示；12b 补完整对话流。
    """

    def __init__(self, agent=None):
        self._agent = agent
        self._messages: List[Dict[str, str]] = []
        self._running = False

    def set_agent(self, agent) -> None:
        """绑定 agent 实例。"""
        self._agent = agent

    def start(self) -> None:
        """启动 TUI（标记为运行中）。"""
        self._running = True
        logger.info("SimpleTUI started")

    def stop(self) -> None:
        """停止 TUI。"""
        self._running = False
        logger.info("SimpleTUI stopped")

    def show_status(self) -> str:
        """返回当前状态文本（用于渲染）。"""
        status_lines = [
            "╔══════════════════════════════╗",
            "║      Hermes Agent TUI        ║",
            "║──────────────────────────────║",
            f"║ Status: {'● Running' if self._running else '○ Stopped':<20} ║",
            f"║ Messages: {len(self._messages):<22} ║",
            "╚══════════════════════════════╝",
        ]
        return "\n".join(status_lines)

    def add_message(self, role: str, content: str) -> None:
        """添加一条消息到对话历史。"""
        self._messages.append({"role": role, "content": content})

    def clear_messages(self) -> None:
        """清空对话历史。"""
        self._messages.clear()

    def get_messages(self) -> List[Dict[str, str]]:
        """获取对话历史。"""
        return self._messages

    async def handle_input(self, user_input: str) -> Optional[str]:
        """处理用户输入，返回 agent 响应（如果有）。

        为什么 asyncio：与生产版 TUI 事件循环兼容。
        """
        if not self._running:
            return None

        self.add_message("user", user_input)

        # 调用 agent 处理消息（如果有绑定的 agent）
        if self._agent:
            try:
                result = self._agent.run_conversation(user_input)
                response = result.get("final_response", str(result))
            except Exception as exc:
                logger.error(f"TUI agent error: {exc}")
                response = f"[Error] {exc}"
        else:
            # 无 agent 时返回占位响应（用于测试和演示）
            response = f"[TUI Response] Received: {user_input}"

        self.add_message("assistant", response)
        return response
