"""会话全文搜索（重现版）：FTS5 虚拟表 + 搜索方法。"""

from typing import Any, Dict, List

# ============================================================
# 中文学习注释：
# 作用：SessionSearchMixin——给 SessionDB 提供 search_messages()，
#   基于 SQLite FTS5 虚拟表做全文检索。
# 为什么 FTS5：LIKE 无法做多关键词/相关性排序；FTS5 是 SQLite 内置方案。
# 中文切分词：FTS5 默认按空格切，中文整句=一个 token，搜索效果差。
#   生产版用原生扩展 native/fts5_cjk 分词（见 15_原生与协议）；
#   重现版先用简单方案（词频排序），并留 TODO 注明升级路径。
# ============================================================


class SessionSearchMixin:
    """混入 SessionDB 的全文搜索能力。"""

    def _ensure_fts(self) -> None:
        """惰性建 FTS5 虚拟表 + 触发器 + 回填（保持数据同步）。

        为什么触发器：FTS 表内容必须与 messages 表一致——
        用 AFTER INSERT 触发器自动同步新消息，业务代码不用手动维护两份。
        为什么回填：触发器只覆盖「建表之后」的插入；若建表前已有消息
        （本模块真实场景：append 发生在 ensure 之前），必须把存量消息
        也塞进索引，否则旧消息永远搜不到（真实踩坑）。
        """
        conn = self.conn  # type: ignore[attr-defined]
        conn.executescript(
            """
            CREATE VIRTUAL TABLE IF NOT EXISTS messages_fts USING fts5(
                content, content='messages', content_rowid='id',
                tokenize='unicode61'
            );
            CREATE TRIGGER IF NOT EXISTS messages_ai AFTER INSERT ON messages BEGIN
                INSERT INTO messages_fts(rowid, content) VALUES (new.id, new.content);
            END;
            """
        )
        # 回填存量消息（INSERT OR IGNORE：rowid 冲突即跳过，天然幂等）
        conn.execute(
            """
            INSERT OR IGNORE INTO messages_fts(rowid, content)
            SELECT id, content FROM messages WHERE content IS NOT NULL
            """
        )
        conn.commit()

    def search_messages(self, query: str, limit: int = 20) -> List[Dict[str, Any]]:
        """跨会话全文搜索，返回消息 dict 列表（按相关性排序）。

        重现版分词策略：把 query 按空格/标点拆成词，用 OR 连接——
        对中文仍是整句单 token（效果有限）；升级路径：
        加载 native/fts5_cjk 后把 tokenize 换成 'cjk' 即可。
        """
        self._ensure_fts()
        terms = [t for t in __import__("re").split(r"[\s,，。！？]+", query) if t]
        if not terms:
            return []
        fts_query = " OR ".join(f'"{t}"' for t in terms)
        rows = self.conn.execute(  # type: ignore[attr-defined]
            """SELECT m.*, bm25(messages_fts) AS rank
               FROM messages_fts JOIN messages m ON m.id = messages_fts.rowid
               WHERE messages_fts MATCH ? ORDER BY rank LIMIT ?""",
            (fts_query, limit),
        )
        out = []
        for r in rows:
            d = dict(r)
            d.pop("rank", None)
            if d.get("tool_calls"):
                d["tool_calls"] = __import__("json").loads(d["tool_calls"])
            out.append(d)
        return out