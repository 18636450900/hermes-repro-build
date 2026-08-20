"""TUI Gateway 方法层——会话/提示/工具管理。

中文学习注释：
生产版 tui_gateway/methods_*.py 实现：
- methods_prompt.py: prompt.submit/cancel/streaming
- methods_session.py: session.list/resume/new
- methods_tools.py: tool.list/approve/respond

repro 版：合并为一个文件，实现核心方法。
"""

from __future__ import annotations

import json
import logging
import uuid
from typing import Any, Callable, Dict, List, Optional

logger = logging.getLogger(__name__)


class TuiGatewayMethods:
    """TUI JSON-RPC 方法集合。

    生产版拆分为多个 methods_*.py 文件。
    repro 版合并，便于理解接口结构。
    """

    def __init__(self, agent_factory: Optional[Callable] = None):
        self._agent_factory = agent_factory
        self._sessions: Dict[str, Dict[str, Any]] = {}
        self._pending_approvals: Dict[str, Dict[str, Any]] = {}

    # ===== Session 方法 =====

    def session_list(self) -> List[Dict[str, Any]]:
        """列出所有会话。"""
        return list(self._sessions.values())

    def session_new(self, title: str = "New Chat") -> Dict[str, Any]:
        """创建新会话。"""
        session_id = f"session-{uuid.uuid4().hex[:8]}"
        session = {
            "id": session_id,
            "title": title,
            "created_at": __import__("time").time(),
            "messages": [],
        }
        self._sessions[session_id] = session
        logger.info(f"Created session: {session_id}")
        return session

    def session_resume(self, session_id: str) -> Optional[Dict[str, Any]]:
        """恢复会话。"""
        return self._sessions.get(session_id)

    # ===== Prompt 方法 =====

    def prompt_submit(self, session_id: str, text: str) -> Dict[str, Any]:
        """提交提示词，返回流式事件生成器。"""
        session = self._sessions.get(session_id)
        if not session:
            session = self.session_new()

        event = {
            "type": "message.delta",
            "session_id": session_id,
            "content": text,
        }
        logger.info(f"Submitted prompt to {session_id}: {text[:50]}...")
        return event

    def prompt_cancel(self, session_id: str) -> Dict[str, Any]:
        """取消当前提示。"""
        return {"type": "message.cancel", "session_id": session_id}

    # ===== Tool 方法 =====

    def tool_list(self) -> List[str]:
        """列出可用工具。"""
        from tools.registry import registry
        return list(registry.list_tools().keys())

    def approval_request(self, tool_name: str, args: Dict,
                         task_id: str = "") -> Dict[str, Any]:
        """请求工具调用审批。"""
        approval_id = f"approval-{uuid.uuid4().hex[:8]}"
        self._pending_approvals[approval_id] = {
            "id": approval_id,
            "tool": tool_name,
            "args": args,
            "task_id": task_id,
            "pending": True,
        }
        return {
            "type": "approval.request",
            "approval_id": approval_id,
            "tool": tool_name,
            "message": f"需要批准: {tool_name}({json.dumps(args, ensure_ascii=False)[:50]})",
        }

    def approval_respond(self, approval_id: str, approved: bool) -> Dict[str, Any]:
        """响应审批请求。"""
        approval = self._pending_approvals.pop(approval_id, None)
        if approval:
            approval["pending"] = False
            approval["approved"] = approved
        return {"type": "approval.respond", "approval_id": approval_id,
                "approved": approved}

    # ===== 工具回调注册 =====

    def register_callback(self, method: str, handler: Callable) -> None:
        """注册自定义回调方法。"""
        setattr(self, f"_cb_{method}", handler)