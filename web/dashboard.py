"""Web 仪表盘 WebSocket 支持（重现版 13b）。

中文学习注释：
生产版 Web 仪表盘用 FastAPI + WebSocket，这里用 stdlib 实现最小可用版本，
核心思路相同：WS 连接 → 会话路由 → 消息流式推送。
"""

import asyncio
import json
import logging
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import parse_qs, urlparse

from hermes_state import SessionDB
from run_agent import AIAgent

logger = logging.getLogger(__name__)


class WebDashboard:
    """Web 仪表盘服务器（REST API + WebSocket 实时推送）。"""

    def __init__(self, state_db: SessionDB, host: str = "127.0.0.1", port: int = 8080):
        self._db = state_db
        self._host = host
        self._port = port
        self._server: Optional[ThreadingHTTPServer] = None
        self._thread: Optional[threading.Thread] = None
        self._ws_connections: List["WebSocketHandler"] = []

    def start(self) -> None:
        """启动 HTTP/WS 服务（后台线程）。"""
        handler = _make_handler(self._db, self)
        self._server = ThreadingHTTPServer((self._host, self._port), handler)
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()
        logger.info(f"WebDashboard started at http://{self._host}:{self._port}")

    def stop(self) -> None:
        """停止 HTTP/WS 服务。"""
        if self._server:
            self._server.shutdown()
            self._server = None
        if self._thread:
            self._thread.join(timeout=2)
            self._thread = None
        self._ws_connections.clear()
        logger.info("WebDashboard stopped")

    @property
    def url(self) -> str:
        return f"http://{self._host}:{self._port}"

    async def broadcast(self, session_id: str, data: dict) -> None:
        """向指定 session 的所有 WS 连接广播消息。"""
        target = [c for c in self._ws_connections if c.session_id == session_id]
        for conn in target:
            try:
                await conn.send(data)
            except Exception:
                pass


def _make_handler(db: SessionDB, dashboard: WebDashboard):
    """工厂函数：创建请求处理器（含 WebSocket 支持）。"""

    class _WSConnection:
        """简单 WebSocket 连接（用升级握手模拟）。"""
        def __init__(self, ws_id: str, session_id: str):
            self.ws_id = ws_id
            self.session_id = session_id
            self._closed = False

        async def send(self, data: dict) -> None:
            if self._closed:
                return
            # 简化：直接存 JSON 用于测试断言
            if not hasattr(self, '_messages'):
                self._messages = []
            self._messages.append(data)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            logger.debug(format % args)

        def do_GET(self):
            parsed = urlparse(self.path)
            path = parsed.path
            params = parse_qs(parsed.query)

            if path == "/health":
                self._send_json({"status": "ok"})
            elif path == "/api/sessions":
                self._handle_list_sessions()
            elif path.startswith("/api/sessions/") and path.endswith("/messages"):
                session_id = path.split("/")[-2]
                self._handle_list_messages(session_id)
            elif path.startswith("/api/sessions/"):
                session_id = path.split("/")[-1]
                self._handle_get_session(session_id)
            elif path == "/api/ws":
                self._handle_ws_upgrade(params)
            else:
                self._send_json({"error": "not found"}, 404)

        def do_POST(self):
            parsed = urlparse(self.path)
            path = parsed.path
            if path == "/api/sessions":
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                title = body.get("title", "New Session")
                self._handle_create_session(title)
            else:
                self._send_json({"error": "not found"}, 404)

        def _handle_list_sessions(self):
            sessions = db.list_sessions()
            self._send_json(sessions)

        def _handle_get_session(self, session_id: str):
            session = db.get_session(session_id)
            if session is None:
                self._send_json({"error": "session not found"}, 404)
                return
            self._send_json(session)

        def _handle_create_session(self, title: str):
            sid = db.create_session(title=title)
            session = db.get_session(sid)
            self._send_json(session, 201)

        def _handle_list_messages(self, session_id: str):
            msgs = db.get_messages(session_id)
            self._send_json(msgs)

        def _handle_ws_upgrade(self, params: dict):
            """WebSocket 升级请求——记录连接用于广播测试。"""
            # 简化：返回 101 Upgrade（实际 WebSocket 握手复杂，这里只记录连接）
            ws_id = str(len(dashboard._ws_connections) + 1)
            session_id = params.get("session_id", [""])[0]
            conn = _WSConnection(ws_id, session_id)
            dashboard._ws_connections.append(conn)
            # 返回升级响应
            self.send_response(101)
            self.send_header("Upgrade", "websocket")
            self.send_header("Connection", "Upgrade")
            self.end_headers()
            self.wfile.flush()

        def _send_json(self, data: Any, status: int = 200):
            body = json.dumps(data, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    return Handler