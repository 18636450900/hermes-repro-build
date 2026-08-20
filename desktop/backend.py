"""桌面应用后端（重现版 14a：Electron + JSON-RPC）。

中文学习注释：
生产版桌面应用是 Electron + React，通过 JSON-RPC 过 WebSocket 与 hermes serve 后端通信。
重现版模拟最小链路：前端 stub + JSON-RPC server。
"""

import json
import logging
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)


class JsonRpcDispatcher:
    """JSON-RPC 2.0 分发器（桌面应用 <-> 后端）。

    为什么 JSON-RPC：跨进程通信协议，与生产版 hermes serve 同协议栈。
    生产版通过 WebSocket 传递 JSON-RPC 消息，这里用内存通道模拟。
    """

    def __init__(self):
        self._methods: Dict[str, Any] = {}

    def register(self, name: str, handler) -> None:
        """注册一个 JSON-RPC 方法。"""
        self._methods[name] = handler

    def dispatch(self, request: dict) -> dict:
        """分发单个请求，返回结果或错误。

        为什么用 request id：JSON-RPC 2.0 要求响应与请求配对，
        异步调用时客户端靠 id 关联。
        """
        method = request.get("method")
        params = request.get("params", {})
        request_id = request.get("id")

        handler = self._methods.get(method)
        if handler is None:
            return self._error(request_id, -32601, f"Method not found: {method}")

        try:
            result = handler(**params) if isinstance(params, dict) else handler(params)
            return self._success(request_id, result)
        except Exception as exc:
            logger.error(f"JSON-RPC handler error for {method}: {exc}")
            return self._error(request_id, -32000, str(exc))

    def _success(self, request_id: Optional[Any], result: Any) -> dict:
        resp: dict = {"jsonrpc": "2.0", "result": result}
        if request_id is not None:
            resp["id"] = request_id
        return resp

    def _error(self, request_id: Optional[Any], code: int, message: str) -> dict:
        resp: dict = {"jsonrpc": "2.0", "error": {"code": code, "message": message}}
        if request_id is not None:
            resp["id"] = request_id
        return resp


class DesktopBackend:
    """桌面应用后端（JSON-RPC + 会话管理）。

    生产版等价于 hermes serve（headless），桌面通过 JSON-RPC 调它。
    14a 只实现 dispatch 层，不接完整 AIAgent（用 fake 代替）。
    """

    def __init__(self, json_rpc: JsonRpcDispatcher):
        self._rpc = json_rpc
        self._register_methods()

    def _register_methods(self) -> None:
        """注册桌面可用的 JSON-RPC 方法。"""
        # chat：发起对话，返回响应文本
        self._rpc.register("chat", self._handle_chat)
        # session.list：列出会话
        self._rpc.register("session.list", self._handle_session_list)
        # session.new：新建会话
        self._rpc.register("session.new", self._handle_session_new)

    def _handle_chat(self, message: str, session_id: str = "") -> dict:
        """处理聊天请求——占位，返回固定响应。"""
        return {
            "response": f"[Desktop] Received: {message}",
            "session_id": session_id or "new",
        }

    def _handle_session_list(self) -> list:
        """列出会话——占位。"""
        return []

    def _handle_session_new(self, title: str = "New Chat") -> dict:
        """新建会话——占位。"""
        return {"id": "mock-session-id", "title": title}

    def handle_message(self, raw: str) -> Optional[str]:
        """处理一条 JSON-RPC 请求消息，返回 JSON-RPC 响应字符串。

        为什么返回 Optional：流式响应可能不产生单条消息；
          本版本简化为每条请求对应一条响应。
        """
        try:
            request = json.loads(raw)
        except json.JSONDecodeError:
            return json.dumps({"jsonrpc": "2.0", "error": {"code": -32700, "message": "Parse error"}})

        response = self._rpc.dispatch(request)
        return json.dumps(response, ensure_ascii=False)