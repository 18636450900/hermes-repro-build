"""ACP Adapter 核心——服务器、会话、工具注册。

中文学习注释：
生产版 acp_adapter/ 包含：
- server.py (2640行): ACP 服务器主循环
- session.py (695行): ACP 会话管理
- tools.py (1348行): 工具注册与分发

repro 版简化为：单一文件实现核心概念。
"""

from __future__ import annotations

import json
import logging
import threading
import time
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


class AcpSession:
    """单个 ACP 会话。

    生产版 session.py 管理：
    - 会话生命周期（创建/销毁）
    - 消息历史记录
    - 工具调用上下文
    - 认证状态
    """

    def __init__(self, session_id: str, client_id: str = ""):
        self.id = session_id
        self.client_id = client_id
        self.created_at = time.time()
        self.messages: List[Dict[str, Any]] = []
        self._tools: Dict[str, Any] = {}
        self._lock = threading.Lock()

    def add_message(self, role: str, content: str) -> None:
        """添加消息到历史记录。"""
        with self._lock:
            self.messages.append({"role": role, "content": content,
                                  "timestamp": time.time()})

    def get_context(self) -> Dict[str, Any]:
        """获取会话上下文（供工具调用使用）。"""
        return {
            "session_id": self.id,
            "message_count": len(self.messages),
            "last_role": self.messages[-1]["role"] if self.messages else None,
        }


class AcpToolRegistry:
    """ACP 工具注册表。

    生产版 tools.py 1348 行，实现：
    - 工具 schema 注册
    - 工具调用分发
    - 安全权限检查
    """

    def __init__(self):
        self._tools: Dict[str, Dict[str, Any]] = {}

    def register(self, name: str, schema: Dict[str, Any],
                 handler: Optional[Any] = None) -> None:
        """注册工具。"""
        self._tools[name] = {
            "name": name,
            "schema": schema,
            "handler": handler,
        }
        logger.debug(f"Registered ACP tool: {name}")

    def list_tools(self) -> List[Dict[str, Any]]:
        """列出所有注册工具。"""
        return [
            {"name": t["name"], "schema": t["schema"]}
            for t in self._tools.values()
        ]

    def call_tool(self, name: str, args: Dict[str, Any]) -> Any:
        """调用工具。"""
        tool = self._tools.get(name)
        if not tool or not tool.get("handler"):
            raise KeyError(f"Tool not found: {name}")
        return tool["handler"](**args)


class AcpServer:
    """ACP 服务器（简化版）。

    生产版 server.py 2640 行，实现：
    - WebSocket/HTTP 请求处理
    - 认证（OAuth/JWT）
    - 工具调用流式响应
    - 错误处理与重试

    repro 版：内存服务器，支持基本工具调用。
    """

    def __init__(self):
        self._sessions: Dict[str, AcpSession] = {}
        self._tools = AcpToolRegistry()
        self._next_id = 0

    def create_session(self, client_id: str = "") -> AcpSession:
        """创建新会话。"""
        self._next_id += 1
        session_id = f"acp-{self._next_id:04d}"
        session = AcpSession(session_id, client_id)
        self._sessions[session_id] = session
        logger.info(f"Created ACP session: {session_id}")
        return session

    def get_session(self, session_id: str) -> Optional[AcpSession]:
        """获取会话。"""
        return self._sessions.get(session_id)

    def register_tool(self, name: str, schema: Dict[str, Any],
                      handler: Optional[Any] = None) -> None:
        """注册工具。"""
        self._tools.register(name, schema, handler)

    def list_tools(self) -> List[Dict[str, Any]]:
        """列出工具。"""
        return self._tools.list_tools()

    def handle_tool_call(self, session_id: str, tool_name: str,
                         args: Dict[str, Any]) -> Dict[str, Any]:
        """处理工具调用。"""
        session = self._sessions.get(session_id)
        if not session:
            return {"error": "Session not found"}

        try:
            result = self._tools.call_tool(tool_name, args)
            session.add_message("assistant", str(result))
            return {"success": True, "result": result}
        except Exception as exc:
            return {"error": str(exc)}