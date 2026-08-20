"""会话持久化（重现版）：SessionDB 主类。"""

import sqlite3
import uuid
from typing import Any, List, Dict, Optional

from hermes_state_common import connect
from hermes_state_search import SessionSearchMixin
from hermes_time import iso_now

# ============================================================
# 中文学习注释：
# 作用：会话数据的读写入口——写消息、读消息、用量统计。
# 为什么 mixin 组合：搜索是独立横切面（SessionSearchMixin），拆开各自
#   演进；生产版同样手法（SessionDB(SearchMixin, SchemaMixin, ...)）。
# ============================================================


class SessionDB(SessionSearchMixin):
    """SQLite 会话库——一个实例持有一个数据库连接。"""

    def __init__(self, db_path: str = "hermes_state.db", check_same_thread: bool = True):
        self.db_path = db_path
        self.conn: sqlite3.Connection = connect(db_path, check_same_thread=check_same_thread)

    # ---- 会话 ----

    def create_session(self, title: str = "") -> str:
        """新建会话，返回 session_id。"""
        session_id = str(uuid.uuid4())
        now = iso_now()
        self.conn.execute(
            "INSERT INTO sessions (id, title, created_at, updated_at) VALUES (?,?,?,?)",
            (session_id, title, now, now),
        )
        self.conn.commit()
        return session_id

    def list_sessions(self, include_archived: bool = False) -> List[Dict[str, Any]]:
        """列出会话（默认不含归档，按更新时间倒序）。"""
        q = "SELECT * FROM sessions"
        if not include_archived:
            q += " WHERE archived = 0"
        q += " ORDER BY updated_at DESC"
        return [dict(r) for r in self.conn.execute(q)]

    def get_session(self, session_id: str) -> Optional[Dict[str, Any]]:
        """按 ID 获取单个会话。"""
        row = self.conn.execute(
            "SELECT * FROM sessions WHERE id = ?", (session_id,)
        ).fetchone()
        return dict(row) if row else None

    # ---- 消息 ----

    def append_message(
        self,
        session_id: str,
        role: str,
        content: Optional[str] = None,
        tool_name: Optional[str] = None,
        tool_calls: Optional[List[Dict[str, Any]]] = None,
    ) -> int:
        """追加一条消息，返回消息 ID。

        为什么分角色存：user/assistant/tool 三类消息的字段不同
        （tool 带工具名与结果，assistant 带 tool_calls），
        统一表 + 可空列是最简单的建模。
        """
        cur = self.conn.execute(
            "INSERT INTO messages (session_id, role, content, tool_name, tool_calls, created_at)"
            " VALUES (?,?,?,?,?,?)",
            (
                session_id,
                role,
                content,
                tool_name,
                __import__("json").dumps(tool_calls) if tool_calls else None,
                iso_now(),
            ),
        )
        # 会话 updated_at 随消息刷新——列表排序与「最近活跃」判断依赖它
        self.conn.execute(
            "UPDATE sessions SET updated_at=? WHERE id=?", (iso_now(), session_id)
        )
        self.conn.commit()
        return cur.lastrowid

    def get_messages(self, session_id: str) -> List[Dict[str, Any]]:
        """按序读取会话全部消息（重建对话上下文的唯一数据源）。"""
        rows = self.conn.execute(
            "SELECT * FROM messages WHERE session_id=? ORDER BY id", (session_id,)
        )
        out = []
        for r in rows:
            d = dict(r)
            if d.get("tool_calls"):
                d["tool_calls"] = __import__("json").loads(d["tool_calls"])
            out.append(d)
        return out

    # ---- 用量 ----

    def add_usage(self, session_id: str, input_tokens: int, output_tokens: int) -> None:
        """累加一次调用的 token 用量（/usage 统计的数据源）。"""
        self.conn.execute(
            """INSERT INTO session_model_usage (session_id, input_tokens, output_tokens, api_calls)
               VALUES (?,?,?,1)
               ON CONFLICT(session_id) DO UPDATE SET
                 input_tokens=input_tokens+excluded.input_tokens,
                 output_tokens=output_tokens+excluded.output_tokens,
                 api_calls=api_calls+1""",
            (session_id, input_tokens, output_tokens),
        )
        self.conn.commit()

    def usage_totals(self) -> Dict[str, int]:
        """全库用量汇总。"""
        row = self.conn.execute(
            "SELECT SUM(input_tokens) i, SUM(output_tokens) o, SUM(api_calls) c FROM session_model_usage"
        ).fetchone()
        return {
            "input_tokens": row["i"] or 0,
            "output_tokens": row["o"] or 0,
            "api_calls": row["c"] or 0,
        }