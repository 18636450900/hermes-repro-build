"""Agent 核心层——上下文引擎（自动补全/压缩状态）。

中文学习注释：
生产版 context_engine.py 处理复杂的自动补全逻辑：
- 当上下文接近限制时，触发压缩
- 生成"当前状态"消息插入对话
- 协调 memory provider 的 on_pre_compress 钩子
repro 版简化为：提供状态查询接口。
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

# 上下文限制常量
DEFAULT_CONTEXT_LIMIT = 128_000    # token 数
COMPRESSION_THRESHOLD = 0.8        # 达到 80% 触发压缩


class ContextEngine:
    """上下文引擎：管理对话长度，决定是否触发压缩。

    核心指标：
    - context_usage: 当前 token 使用量（近似）
    - should_compress: 是否应该触发压缩
    - automatic_compaction_status: 压缩状态消息
    """

    def __init__(self, context_limit: int = DEFAULT_CONTEXT_LIMIT):
        self._context_limit = context_limit
        self._current_usage = 0
        self._compressing = False

    def estimate_usage(self, messages: List[Dict]) -> int:
        """估算消息列表的 token 用量（简化版：按字符数/4 估算）。"""
        total_chars = sum(len(str(m.get("content", ""))) for m in messages)
        return total_chars // 4  # 粗略估算：1 token ≈ 4 chars

    def update_usage(self, messages: List[Dict]) -> None:
        """更新当前使用量。"""
        self._current_usage = self.estimate_usage(messages)

    @property
    def should_compress(self) -> bool:
        """是否需要压缩。"""
        return (self._current_usage / self._context_limit) > COMPRESSION_THRESHOLD

    @property
    def compression_ratio(self) -> float:
        """当前使用比例。"""
        return self._current_usage / self._context_limit if self._context_limit > 0 else 0

    def automatic_compaction_status_message(self) -> Optional[str]:
        """生成自动压缩状态消息（插入到对话中）。"""
        if not self.should_compress:
            return None
        return (
            f"[系统提示] 对话上下文已达到 {self.compression_ratio:.0%} 限制，"
            f"即将触发自动压缩以释放空间。"
        )

    def sanitize_memory_context(self, context: str) -> str:
        """清理记忆上下文中的敏感信息。"""
        # 简化版：去除可能的 API key 模式
        import re
        return re.sub(r'(api[_-]?key|token|secret)["\']?\s*[:=]\s*["\']?[A-Za-z0-9+/=]{20,}',
                      r'\1: "***REDACTED***"', context)