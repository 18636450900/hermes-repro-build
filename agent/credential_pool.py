"""Agent 核心层——凭证池。

中文学习注释：
生产版支持多 provider key 轮换、自动 failover。
repro 版简化为：管理一组 key，每次调用随机选一个。
"""

from __future__ import annotations

import logging
import random
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)


class CredentialPool:
    """凭证池：管理多个 API key，支持 failover。

    设计要点：
    - 同一 provider 可以有多个 key（主备轮转）
    - 某个 key 失败后自动切换到下一个
    - 记录每个 key 的失败次数，避免频繁重试失效 key
    """

    def __init__(self, provider: str):
        self.provider = provider
        self._keys: List[str] = []
        self._failures: Dict[str, int] = {}
        self._index = 0

    def add_key(self, key: str) -> None:
        """添加一个 API key。"""
        if key not in self._keys:
            self._keys.append(key)
            logger.info(f"[{self.provider}] Added credential (total: {len(self._keys)})")

    def get_key(self) -> Optional[str]:
        """获取一个可用的 key（跳过高失败次数的）。"""
        if not self._keys:
            return None
        # 过滤掉失败超过 3 次的 key
        healthy = [k for k in self._keys if self._failures.get(k, 0) < 3]
        if not healthy:
            healthy = self._keys  # 全部失效时仍可用
        # 轮转选择
        self._index = (self._index + 1) % len(healthy)
        return healthy[self._index]

    def record_failure(self, key: str) -> None:
        """记录某个 key 的失败。"""
        self._failures[key] = self._failures.get(key, 0) + 1
        logger.warning(f"[{self.provider}] Key failed (count: {self._failures[key]})")

    def record_success(self, key: str) -> None:
        """记录某个 key 的成功，重置失败计数。"""
        self._failures[key] = 0

    @property
    def size(self) -> int:
        return len(self._keys)