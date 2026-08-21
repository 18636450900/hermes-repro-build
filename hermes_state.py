"""会话持久化（重现版）：SessionDB 主类。

中文学习注释：
生产版 hermes_state.py 125行，实现：
- 会话 CRUD（create/list/get）
- 消息读写（append/get）
- 用量统计（add_usage/usage_totals）
- FTS5 全文搜索混入（SessionSearchMixin）

repro 版简化为：单文件 + SQLite，无 SchemaMixin。

【为什么用 SQLite】——轻量级选择：
- 零配置，文件即数据库
- 适合个人 AI 助手场景（单用户、中小规模）
- 生产版支持 PostgreSQL/Redis，这里保留迁移接口
"""

import sqlite3
import uuid
from typing import Any, List, Dict, Optional

from hermes_state_common import connect
from hermes_state_search import SessionSearchMixin
from hermes_time import iso_now


class SessionDB(SessionSearchMixin):
    """SQLite 会话库——一个实例持有一个数据库连接。

    【会话表设计】：
    - id: UUID，全局唯一标识
    - title: 会话标题（用户可编辑）
    - created_at/updated_at: 时间戳，用于排序和展示
    - archived: 软删除标志，方便恢复

    【消息表设计】：
    - role: user/assistant/tool 三种角色
    - content: 文本内容（tool 消息存执行结果）
    - tool_name: 工具名（仅 tool 消息）
    - tool_calls: JSON 字符串（仅 assistant 消息）
    """

    def __init__(self, db_path: str = "hermes_state.db", check_same_thread: bool = True):
        self.db_path = db_path
        # check_same_thread=False 允许跨线程访问（Web 仪表盘需要）
        self.conn: sqlite3.Connection = connect(db_path, check_same_thread=check_same_thread)
        self._init_schema()

    def _init_schema(self):
        """初始化数据库表结构。

        【为什么用 executescript】——一次性建多张表：
        - sessions: 会话元数据
        - messages: 对话消息（含工具调用）
        - session_model_usage: 用量统计
        - messages_fts: FTS5 全文搜索索引（懒创建）
        """
        self.conn.executescript("""
            CREATE TABLE IF NOT EXISTS sessions (
                id TEXT PRIMARY KEY,
                title TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                archived INTEGER DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL,
                role TEXT NOT NULL CHECK(role IN ('user', 'assistant', 'tool')),
                content TEXT,
                tool_name TEXT,
                tool_calls TEXT,
                created_at TEXT NOT NULL,
                FOREIGN KEY(session_id) REFERENCES sessions(id)
            );

            CREATE TABLE IF NOT EXISTS session_model_usage (
                session_id TEXT PRIMARY KEY,
                input_tokens INTEGER DEFAULT 0,
                output_tokens INTEGER DEFAULT 0,
                api_calls INTEGER DEFAULT 0,
                FOREIGN KEY(session_id) REFERENCES sessions(id)
            );
        """)

    # ---- 会话操作 ----

    def create_session(self, title: str = "") -> str:
        """新建会话，返回 session_id。

        【UUID 生成】——为什么用 uuid4：
        - 全局唯一，避免碰撞
        - 不可预测，防止枚举攻击
        - 长度固定（36字符），便于传输
        """
        session_id = str(uuid.uuid4())
        now = iso_now()
        self.conn.execute(
            "INSERT INTO sessions (id, title, created_at, updated_at) VALUES (?,?,?,?)",
            (session_id, title, now, now),
        )
        self.conn.commit()
        return session_id

    def list_sessions(self, include_archived: bool = False) -> List[Dict[str, Any]]:
        """列出会话（默认不含归档，按更新时间倒序）。

        【include_archived】——为什么默认隐藏归档：
        - 归档会话是「历史」，用户当前不关心
        - 需要时可手动展开（如「查看所有历史」）
        - 保持列表简洁，提升用户体验
        """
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

    # ---- 消息操作 ----

    def append_message(
        self,
        session_id: str,
        role: str,
        content: Optional[str] = None,
        tool_name: Optional[str] = None,
        tool_calls: Optional[List[Dict[str, Any]]] = None,
    ) -> int:
        """追加一条消息，返回消息 ID。

        【为什么统一表+可空列】——三个角色共用一张表：
        - user 消息：只有 content，tool_name/tool_calls 为 NULL
        - assistant 消息：只有 content，可能带 tool_calls（JSON 字符串）
        - tool 消息：tool_name 非空，content 是工具执行结果
        用一张表建模最简，避免三张表的 JOIN 复杂度（生产版同思路）

        【为什么 tool_calls 存 JSON 字符串】——SQLite 没有原生 JSON 类型：
        - 序列化成 JSON 存入 TEXT 列
        - 读取时反序列化回 dict/list
        - 这样工具调用结构（id/name/arguments）可以完整保留

        【为什么 updated_at 要随消息刷新】——列表排序依赖它：
        - 会话列表按 updated_at DESC 排序，展示「最近活跃」
        - 每次写消息都要更新时间戳，否则「新建消息但时间没变」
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
        """按序读取会话全部消息（重建对话上下文的唯一数据源）。

        【为什么按 id 排序】——保证消息顺序：
        - SQLite 不保证插入顺序（除非显式 ORDER BY）
        - id 是自增主键，天然有序
        - 对话重建必须保持原始顺序
        """
        rows = self.conn.execute(
            "SELECT * FROM messages WHERE session_id=? ORDER BY id", (session_id,)
        )
        out = []
        for r in rows:
            d = dict(r)
            # tool_calls 存的是 JSON 字符串，需要反序列化
            if d.get("tool_calls"):
                d["tool_calls"] = __import__("json").loads(d["tool_calls"])
            out.append(d)
        return out

    # ---- 用量统计 ----

    def add_usage(self, session_id: str, input_tokens: int, output_tokens: int) -> None:
        """累加一次调用的 token 用量（/usage 统计的数据源）。

        【ON CONFLICT】——为什么用 upsert：
        - 同一会话可能有多次调用
        - INSERT OR UPDATE 模式方便累加
        - 避免重复插入导致统计错误
        """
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
        """全库用量汇总。

        【SUM 聚合】——跨会话统计：
        - 可用于「本月消耗」看板
        - 也可用于配额限制检查
        - 生产版还支持按模型分组统计
        """
        row = self.conn.execute(
            "SELECT SUM(input_tokens) i, SUM(output_tokens) o, SUM(api_calls) c FROM session_model_usage"
        ).fetchone()
        return {
            "input_tokens": row["i"] or 0,
            "output_tokens": row["o"] or 0,
            "api_calls": row["c"] or 0,
        }
