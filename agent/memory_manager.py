"""Agent 核心层——记忆管理器。

中文学习注释：
生产版支持 Honcho（外部）、local（SQLite）两种后端。
repro 版实现本地记忆：simple dict + 查询接口。
核心接口：prefetch（预取相关记忆）、sync（同步新记忆）。
"""

from __future__ import annotations

import json
import logging
import threading
from pathlib import Path
from typing import Any, Dict, List, Optional

from hermes_constants import get_hermes_home

logger = logging.getLogger(__name__)


class MemoryProvider:
    """记忆提供者 ABC（简化版）。

    生产版：honcho_provider.py / memory_provider.py 各实现一个。
    repro 版：只实现 LocalMemoryProvider。
    """

    def prefetch(self, user_message: str) -> List[Dict[str, Any]]:
        """根据用户消息预取相关记忆。"""
        raise NotImplementedError

    def sync(self, user_msg: str, assistant_resp: str) -> None:
        """同步本轮对话的新记忆。"""
        raise NotImplementedError


class LocalMemoryProvider(MemoryProvider):
    """本地 SQLite 记忆（repro 版默认后端）。"""

    def __init__(self, db_path: Optional[Path] = None):
        self._db_path = db_path or get_hermes_home() / "memory.sqlite"
        self._entries: List[Dict[str, Any]] = []
        self._lock = threading.Lock()

    def prefetch(self, user_message: str) -> List[Dict[str, Any]]:
        """返回最近 5 条记忆（repro 版不做语义检索，生产版用 embedding）。"""
        with self._lock:
            return list(reversed(self._entries))[-5:]

    def sync(self, user_msg: str, assistant_resp: str) -> None:
        """保存新记忆条目。"""
        entry = {
            "user": user_msg[:200],
            "assistant": assistant_resp[:200],
            "timestamp": __import__("datetime").datetime.now().isoformat(),
        }
        with self._lock:
            self._entries.append(entry)
        logger.debug(f"Memory synced: {len(self._entries)} entries")


class MemoryManager:
    """记忆管理器——统一入口，生产版 run_agent.py 从这里接入。

    核心流程：
    1. 构建 system prompt 时注入记忆摘要
    2. 每轮对话前 prefetch（获取相关记忆）
    3. 每轮对话后 sync（持久化新记忆）
    """

    def __init__(self):
        self._provider: Optional[MemoryProvider] = None
        self._cache: List[Dict[str, Any]] = []

    def add_provider(self, provider: MemoryProvider) -> None:
        """注册一个记忆提供者（只允许一个）。"""
        if self._provider is not None:
            logger.warning("Only one memory provider allowed; replacing")
        self._provider = provider

    def prefetch(self, user_message: str) -> List[Dict[str, Any]]:
        """预取记忆，填入 turn context。"""
        if self._provider is None:
            return []
        results = self._provider.prefetch(user_message)
        self._cache = results
        return results

    def sync(self, user_msg: str, assistant_resp: str) -> None:
        """同步记忆到持久化存储。"""
        if self._provider is None:
            return
        self._provider.sync(user_msg, assistant_resp)

    def build_system_hint(self) -> str:
        """从记忆构建 system prompt 片段。"""
        if not self._cache:
            return ""
        lines = ["## 相关记忆（从历史对话提取）"]
        for entry in self._cache[-3:]:
            lines.append(f"- 用户: {entry['user']}")
        return "\n".join(lines)