"""Agent 核心层——速率限制追踪。

中文学习注释：
生产版从响应头读取 x-ratelimit-* 字段，这里简化为手动设置的 bucket。
核心概念：每个 provider/model 有独立的 RPM/TPM 窗口，超时自动重置。
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from typing import Dict, Optional

logger = logging.getLogger(__name__)


@dataclass
class RateLimitBucket:
    """一个速率限制窗口（如每分钟请求数）。"""

    limit: int = 0                # 窗口容量
    remaining: int = 0            # 剩余次数
    reset_at: float = 0.0        # 窗口重置时间戳

    @property
    def used(self) -> int:
        return max(0, self.limit - self.remaining)

    @property
    def usage_pct(self) -> float:
        if self.limit <= 0:
            return 0.0
        return (self.used / self.limit) * 100.0

    @property
    def is_expired(self) -> bool:
        """窗口是否已过期（需要重置）。"""
        return time.time() >= self.reset_at

    def refresh(self, headers: Dict[str, str]) -> None:
        """从响应头刷新 bucket（生产版从 x-ratelimit-* 解析）。"""
        for prefix in ("requests", "tokens"):
            limit_key = f"x-ratelimit-limit-{prefix}"
            remain_key = f"x-ratelimit-remaining-{prefix}"
            reset_key = f"x-ratelimit-reset-{prefix}"
            if limit_key in headers:
                try:
                    self.limit = int(headers[limit_key])
                    self.remaining = int(headers.get(remain_key, str(self.limit)))
                    self.reset_at = time.time() + float(headers.get(reset_key, "60"))
                except (ValueError, TypeError):
                    pass


class RateLimitTracker:
    """全局速率限制追踪器。

    为什么需要：API provider 对 RPM/TPM 有限制，超限会返回 429。
    生产版在每次响应时记录 bucket，这里简化为手动模拟。
    """

    def __init__(self):
        self._buckets: Dict[str, RateLimitBucket] = {}

    def record_response(self, provider: str, headers: Dict[str, str]) -> None:
        """记录一次 API 响应的速率限制头。"""
        key = f"{provider}:{time.strftime('%Y%m%d-%H%M')}"
        if key not in self._buckets:
            self._buckets[key] = RateLimitBucket()
        self._buckets[key].refresh(headers)
        logger.debug(f"Rate limit recorded for {provider}: {self._buckets[key].used}/{self._buckets[key].limit}")

    def get_usage(self, provider: str) -> Dict[str, int]:
        """获取指定 provider 的最新用量。"""
        for key, bucket in reversed(list(self._buckets.items())):
            if key.startswith(f"{provider}:"):
                return {"used": bucket.used, "limit": bucket.limit, "remaining": bucket.remaining}
        return {"used": 0, "limit": 0, "remaining": 0}

    def is_exhausted(self, provider: str) -> bool:
        """检查 provider 的速率限制是否已用完。"""
        usage = self.get_usage(provider)
        return usage["remaining"] <= 0 and usage["limit"] > 0