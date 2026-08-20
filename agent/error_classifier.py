"""Agent 核心层——错误分类器。

中文学习注释：
生产版 classify_api_error() 根据 HTTP 状态码 + 错误消息判断是否需要重试/切换模型。
repro 版简化为：429=速率限制，500=服务端错误，其他=客户端错误。
"""

from __future__ import annotations

import enum
import logging
from typing import Optional

logger = logging.getLogger(__name__)


class FailoverReason(enum.Enum):
    """故障转移原因。"""
    RATE_LIMIT = "rate_limit"
    SERVER_ERROR = "server_error"
    CONTEXT_TOO_LARGE = "context_too_large"
    AUTH_ERROR = "auth_error"
    NONE = "none"


def classify_api_error(status_code: int, error_message: str = "") -> FailoverReason:
    """根据 HTTP 状态码分类错误原因。

    为什么需要分类：
    - 429 需要等待 + 切换备用 key
    - 500 可以重试
    - 413 (context too large) 需要触发压缩
    - 401 需要重新认证
    """
    if status_code == 429:
        return FailoverReason.RATE_LIMIT
    elif status_code == 500:
        return FailoverReason.SERVER_ERROR
    elif status_code in (413, 400) and "too long" in error_message.lower():
        return FailoverReason.CONTEXT_TOO_LARGE
    elif status_code == 401:
        return FailoverReason.AUTH_ERROR
    elif status_code >= 500:
        return FailoverReason.SERVER_ERROR
    else:
        return FailoverReason.NONE


def should_retry(reason: FailoverReason, max_retries: int = 3) -> bool:
    """判断是否应该重试。"""
    if reason == FailoverReason.RATE_LIMIT:
        return max_retries > 0  # 限速需要等窗口重置
    elif reason == FailoverReason.SERVER_ERROR:
        return max_retries > 0
    elif reason == FailoverReason.CONTEXT_TOO_LARGE:
        return False  # 压缩后重试
    else:
        return False