"""Web 仪表盘（重现版 13a：REST API + 会话管理）。"""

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


# ============================================================
# 中文学习注释：
# 作用：Web 仪表盘 REST API——会话列表、新建、历史查询、对话。
# 为什么用 stdlib http.server：重现版不引入 Flask/FastAPI，零依赖验证思路。
# 生产版用 FastAPI + WebSocket（见官网架构）。
# 13a：REST API；13b 补 WebSocket 实时推送。
# ============================================================


class WebDashboard:
    """Web 仪表盘服务器（REST API）。"""

    def __init__(self, state_db: SessionDB, host: str = "127.0.0.1", port: int = 8080):
        self._db = state_db
        self._host = host
        self._port = port
        self._server: Optional[ThreadingHTTPServer] = None
        self._thread: Optional[threading.Thread] = None

    def start(self) -> None:
        """启动 HTTP 服务（后台线程）。"""
        handler = _make_handler(self._db)
        self._server = ThreadingHTTPServer((self._host, self._port), handler)
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()
        logger.info(f"WebDashboard started at http://{self._host}:{self._port}")

    def stop(self) -> None:
        """停止 HTTP 服务。"""
        if self._server:
            self._server.shutdown()
            self._server = None
        if self._thread:
            self._thread.join(timeout=2)
            self._thread = None
        logger.info("WebDashboard stopped")

    @property
    def url(self) -> str:
        return f"http://{self._host}:{self._port}"


def _make_handler(db: SessionDB):
    """工厂函数：创建请求处理器类（访问闭包中的 db）。"""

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
            # list_sessions 返回 dict 列表，直接序列化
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
            msgs = db.list_messages(session_id)
            self._send_json(msgs)

        def _send_json(self, data: Any, status: int = 200):
            body = json.dumps(data, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    return Handler