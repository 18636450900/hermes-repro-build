"""TUI Gateway 传输层——stdio JSON-RPC。

中文学习注释：
生产版 tui_gateway/transport.py 219 行，实现：
- StdioTransport：读写 stdin/stdout 的 JSON-RPC 消息
- WebSocketTransport：WebSocket 双向通信
- bind_transport/reset_transport：全局传输上下文管理

repro 版简化为：基于队列的内存传输（模拟 stdio）。

【为什么用队列模拟 stdio】——便于测试：
- 真实 stdio 难以在单元测试中模拟
- 用 Queue 可以预置输入、断言输出
- 生产版同样需要测试，但用 subprocess 模拟
"""

from __future__ import annotations

import json
import logging
import queue
import threading
from typing import Any, Callable, Dict, List, Optional

logger = logging.getLogger(__name__)


class Transport:
    """传输基类——抽象 JSON-RPC 消息通道。

    【为什么有基类】——方便扩展其他传输方式：
    - StdioTransport：stdin/stdout（当前实现）
    - WebSocketTransport：WebSocket（未来扩展）
    - HTTPTransport：HTTP POST（未来扩展）
    统一接口，引擎层不需要感知具体传输方式
    """

    def send(self, message: Dict[str, Any]) -> None:
        """发送消息。"""
        raise NotImplementedError

    def receive(self, timeout: Optional[float] = None) -> Optional[Dict[str, Any]]:
        """接收消息。"""
        raise NotImplementedError

    def is_alive(self) -> bool:
        return True


class StdioTransport(Transport):
    """标准输入输出传输（模拟版，实际生产版用 sys.stdin/stdout）。

    设计要点：
    - 生产版：直接读写 sys.stdin/stdout，每行一条 JSON
    - repro 版：用 queue 模拟，支持多线程测试
    """

    def __init__(self, input_queue: Optional[queue.Queue] = None,
                 output_queue: Optional[queue.Queue] = None):
        self._input = input_queue or queue.Queue()
        self._output = output_queue or queue.Queue()
        self._running = False
        self._recv_thread: Optional[threading.Thread] = None

    def send(self, message: Dict[str, Any]) -> None:
        """发送 JSON-RPC 响应到输出队列。"""
        self._output.put(message)
        logger.debug(f"Sent: {message.get('id', '?')}")

    def receive(self, timeout: Optional[float] = None) -> Optional[Dict[str, Any]]:
        """从输入队列接收 JSON-RPC 请求。"""
        try:
            raw = self._input.get(timeout=timeout)
            if isinstance(raw, str):
                return json.loads(raw)
            return raw
        except queue.Empty:
            return None

    def start_listening(self, handler: Callable[[Dict], None]) -> None:
        """启动接收线程（生产版用于阻塞读取 stdin）。"""
        self._running = True

        def _loop():
            while self._running:
                msg = self.receive(timeout=0.1)
                if msg:
                    handler(msg)

        self._recv_thread = threading.Thread(target=_loop, daemon=True)
        self._recv_thread.start()

    def stop(self) -> None:
        """停止传输。"""
        self._running = False


class JsonRpcGatewayClient:
    """JSON-RPC 客户端（供前端/其他进程使用）。

    生产版：apps/shared/JsonRpcGatewayClient.ts
    repro 版：Python 模拟版。

    【为什么区分 request 和 notify】：
    - request：需要等待响应，用于方法调用
    - notify：无需响应，用于事件通知（如状态更新）
    这样前端可以同时发送命令和接收推送
    """

    def __init__(self, transport: StdioTransport):
        self._transport = transport
        self._request_id = 0
        self._callbacks: Dict[int, Callable] = {}

    def request(self, method: str, params: Optional[Dict] = None,
                timeout: float = 30.0) -> Any:
        """发送 JSON-RPC 请求并等待响应。

        【request_id 的作用】：
        - 每个请求有唯一 ID，响应时用 id 匹配
        - 自增计数器保证 ID 不重复
        - 支持并发请求（多个 request 同时发出）
        """
        self._request_id += 1
        req_id = self._request_id
        request = {
            "jsonrpc": "2.0",
            "method": method,
            "params": params or {},
            "id": req_id,
        }
        self._transport.send(request)

        # 等待响应（简化：轮询输入队列，模拟服务端回写）
        import time
        start = time.time()
        while time.time() - start < timeout:
            try:
                resp = self._transport._input.get(timeout=0.1)
                if isinstance(resp, dict) and resp.get("id") == req_id:
                    if "error" in resp:
                        raise RuntimeError(resp["error"]["message"])
                    return resp.get("result")
            except queue.Empty:
                continue
        raise TimeoutError(f"Request {method} timed out")

    def notify(self, method: str, params: Optional[Dict] = None) -> None:
        """发送通知（无需响应）。"""
        self._transport.send({
            "jsonrpc": "2.0",
            "method": method,
            "params": params or {},
        })
