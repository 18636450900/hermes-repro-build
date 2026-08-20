"""会话库表结构定义（重现版）。"""

import sqlite3
from pathlib import Path

# ============================================================
# 中文学习注释：
# 作用：核心表的 CREATE TABLE 全在这——表结构是「契约」，与操作逻辑
#   （hermes_state.py）分离，改表也不污染读写代码。
# 为什么 SQLite：单机强一致需求，零运维、单文件备份（生产版同款选择，
#   见上级拆解 05_状态与记忆_STATE.md）。
# ============================================================

SCHEMA_DDL = """
CREATE TABLE IF NOT EXISTS sessions (
    id              TEXT PRIMARY KEY,        -- 会话 ID（uuid）
    title           TEXT DEFAULT '',          -- 会话标题（首条消息自动生成）
    created_at      TEXT NOT NULL,            -- 创建时间（ISO）
    updated_at      TEXT NOT NULL,            -- 最后活动时间
    archived        INTEGER DEFAULT 0         -- 归档标记（1=归档，不进默认列表）
);

CREATE TABLE IF NOT EXISTS messages (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id      TEXT NOT NULL REFERENCES sessions(id),
    role            TEXT NOT NULL,            -- user / assistant / tool
    content         TEXT,                     -- 文本内容（tool 时为工具结果）
    tool_name       TEXT,                     -- 工具名（role=tool 时）
    tool_calls      TEXT,                     -- 工具调用 JSON（role=assistant 时）
    created_at      TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_messages_session ON messages(session_id, id);

CREATE TABLE IF NOT EXISTS session_model_usage (
    session_id      TEXT PRIMARY KEY,
    input_tokens    INTEGER DEFAULT 0,
    output_tokens   INTEGER DEFAULT 0,
    api_calls       INTEGER DEFAULT 0
);

CREATE TABLE IF NOT EXISTS schema_version (
    version         INTEGER NOT NULL
);
"""


def connect(db_path: str, check_same_thread: bool = True) -> sqlite3.Connection:
    """打开（不存在则创建）会话库，建表并启用 WAL。

    check_same_thread：生产版默认 True（单线程安全）；
      Web 仪表盘/测试场景传 False（跨线程使用）。
    为什么 WAL：读写并发比默认 journal 模式好（生产版同款选择）。
    """
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path, check_same_thread=check_same_thread)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.executescript(SCHEMA_DDL)
    conn.commit()
    return conn