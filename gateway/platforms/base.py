"""网关基础架构（重现版 9a：平台适配器 ABC）。"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, Dict, List, Optional


@dataclass
class MessageEvent:
    """一条消息事件。"""
    message_id: str
    chat_id: str
    text: str
    message_type: str  # "text" / "image" / "audio"
    raw: str = ""


@dataclass
class SendResult:
    """发送结果。"""
    success: bool
    message_id: str = ""
    error: str = ""


class MessageType:
    """消息类型常量。"""
    TEXT = "text"
    IMAGE = "image"
    AUDIO = "audio"


class BaseAdapter(ABC):
    """消息平台适配器抽象基类。

    为什么使用 ABC：确保所有平台适配器实现统一的接口，
    便于网关 runner 统一调用。
    """

    @abstractmethod
    async def start(self) -> None:
        """启动适配器服务。"""
        pass

    @abstractmethod
    async def stop(self) -> None:
        """停止适配器服务。"""
        pass

    @abstractmethod
    async def get_platform_name(self) -> str:
        """返回平台名称（如 'telegram'）。"""
        pass

    @abstractmethod
    async def handle_message(self, message: Dict[str, Any]) -> Optional[str]:
        """处理一条消息，返回 agent 响应（如果有）。"""
        pass