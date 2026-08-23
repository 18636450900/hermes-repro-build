"""委派实时日志模块（复现版补充）。

⚠️ [REPRO-ADDED] 此文件为复现版补充，生产版为 tools/delegation_live_log.py。
【作用】流式输出子代理的执行日志。
【为什么需要】生产版调试和监控委派执行的核心功能。
【实现策略】缓冲输出 + 进度指示器 + 错误聚合。
"""

import logging
import threading
import time
from collections import deque
from datetime import datetime
from typing import Any, Callable, Deque, Dict, List, Optional

logger = logging.getLogger(__name__)

# 日志级别映射
LOG_LEVELS = {
    "DEBUG": 10,
    "INFO": 20,
    "WARNING": 30,
    "ERROR": 40,
    "CRITICAL": 50,
}


class LiveLogEntry:
    """实时日志条目。"""

    def __init__(self, level: str, message: str, subagent_id: str = "",
                 timestamp: Optional[float] = None):
        self.level = level
        self.message = message
        self.subagent_id = subagent_id
        self.timestamp = timestamp or time.time()

    def to_dict(self) -> Dict:
        return {
            "level": self.level,
            "message": self.message,
            "subagent_id": self.subagent_id,
            "timestamp": self.timestamp,
            "datetime": datetime.fromtimestamp(self.timestamp).isoformat(),
        }

    def __str__(self) -> str:
        return f"[{self.level}] [{self.subagent_id}] {self.message}"


class LiveLogStream:
    """实时日志流。

    为什么独立类：便于测试和替换输出后端。
    """

    def __init__(self, max_entries: int = 1000,
                 output_callback: Optional[Callable] = None):
        self.max_entries = max_entries
        self.output_callback = output_callback
        self._entries: Deque[LiveLogEntry] = deque(maxlen=max_entries)
        self._lock = threading.Lock()
        self._subagent_logs: Dict[str, Deque[LiveLogEntry]] = {}

    def log(self, level: str, message: str, subagent_id: str = ""):
        """记录日志条目。

        Args:
            level: 日志级别
            message: 日志消息
            subagent_id: 子代理 ID（可选）
        """
        entry = LiveLogEntry(level, message, subagent_id)

        with self._lock:
            self._entries.append(entry)

            # 按子代理分组
            if subagent_id:
                self._subagent_logs.setdefault(subagent_id, deque(maxlen=500))
                self._subagent_logs[subagent_id].append(entry)

        # 输出回调
        if self.output_callback:
            try:
                self.output_callback(entry)
            except Exception as e:
                logger.error(f"日志输出回调失败: {e}")

    def get_recent(self, limit: int = 50,
                   subagent_id: Optional[str] = None) -> List[Dict]:
        """获取最近的日志条目。

        Args:
            limit: 最大数量
            subagent_id: 按子代理过滤（可选）

        Returns:
            List[Dict]: 日志条目列表
        """
        with self._lock:
            if subagent_id:
                entries = list(self._subagent_logs.get(subagent_id, []))
            else:
                entries = list(self._entries)

        # 倒序（最新的在前）
        entries.reverse()
        return [e.to_dict() for e in entries[:limit]]

    def get_subagent_ids(self) -> List[str]:
        """获取所有子代理 ID。

        Returns:
            List[str]: 子代理 ID 列表
        """
        with self._lock:
            return list(self._subagent_logs.keys())

    def clear(self, subagent_id: Optional[str] = None):
        """清空日志。

        Args:
            subagent_id: 按子代理清空（可选）
        """
        with self._lock:
            if subagent_id:
                self._subagent_logs.pop(subagent_id, None)
            else:
                self._entries.clear()
                self._subagent_logs.clear()

    def get_stats(self) -> Dict:
        """获取日志统计。

        Returns:
            Dict: 统计信息
        """
        with self._lock:
            return {
                "total_entries": len(self._entries),
                "subagent_count": len(self._subagent_logs),
                "subagent_ids": list(self._subagent_logs.keys()),
            }


class ProgressIndicator:
    """进度指示器。

    为什么独立类：可复用于其他进度显示场景。
    """

    def __init__(self, total: Optional[int] = None,
                 output_callback: Optional[Callable] = None):
        self.total = total
        self.current = 0
        self.output_callback = output_callback
        self._spinner_chars = "⠋⠙⠹⠸⠼⠴⠦⠧"
        self._spinner_idx = 0

    def update(self, current: int, message: str = ""):
        """更新进度。

        Args:
            current: 当前进度
            message: 附加消息
        """
        self.current = current
        percent = f"{current * 100 // self.total if self.total else 0}%"
        spinner = self._spinner_chars[self._spinner_idx % len(self._spinner_chars)]
        self._spinner_idx += 1

        progress_str = f"{spinner} [{current}/{self.total or '?'}] {percent}"
        if message:
            progress_str += f" - {message}"

        if self.output_callback:
            self.output_callback(progress_str)

    def finish(self, message: str = "完成"):
        """标记完成。"""
        if self.output_callback:
            self.output_callback(f"✓ {message}")


# 全局日志流实例
_log_stream: Optional[LiveLogStream] = None


def get_log_stream() -> LiveLogStream:
    """获取全局日志流实例。"""
    global _log_stream
    if _log_stream is None:
        _log_stream = LiveLogStream()
    return _log_stream


def reset_log_stream():
    """重置全局日志流（用于测试）。"""
    global _log_stream
    _log_stream = None


def log_info(message: str, subagent_id: str = ""):
    """便捷函数：记录 INFO 日志。"""
    get_log_stream().log("INFO", message, subagent_id)


def log_error(message: str, subagent_id: str = ""):
    """便捷函数：记录 ERROR 日志。"""
    get_log_stream().log("ERROR", message, subagent_id)


# 导出公共接口
__all__ = [
    "LiveLogEntry",
    "LiveLogStream",
    "ProgressIndicator",
    "get_log_stream",
    "reset_log_stream",
    "log_info",
    "log_error",
]
