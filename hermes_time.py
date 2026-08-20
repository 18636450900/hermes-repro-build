"""时间工具（重现版）。"""

from datetime import datetime, timezone

# ============================================================
# 中文学习注释：
# 作用：时间戳/时区的集中函数——统一「现在是什么时间」的取法。
# 为什么独立：时间处理散落各处容易口径不一（有的用本地时区、有的用 UTC），
#   集中定义让上层模块调用一致。
# ============================================================


def utc_now() -> datetime:
    """UTC 当前时间（带时区）。"""
    return datetime.now(timezone.utc)


def iso_now() -> str:
    """ISO 8601 格式的当前时间戳（消息/执行记录落库用）。"""
    return utc_now().isoformat()


def epoch_seconds() -> float:
    """Unix 时间戳（秒，速率限制/超时计算用）。"""
    return utc_now().timestamp()