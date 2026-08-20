"""Agent 核心层——上下文压缩。

中文学习注释：
生产版 conversation_compression.py 实现：
- 当上下文接近限制时，用辅助模型摘要中间轮次
- 保护首尾（system prompt + 最新对话）
- 剪枝工具输出（去掉大段日志）
repro 版简化为：按消息数量截断 + 人工摘要占位。
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional, Tuple

from agent.context_engine import ContextEngine, DEFAULT_CONTEXT_LIMIT

logger = logging.getLogger(__name__)

# 压缩阈值：保留头尾消息数
HEAD_KEEP = 5      # 保留 system + 前 4 条
TAIL_KEEP = 10     # 保留最后 10 条
SUMMARY_MAX_CHARS = 2000  # 摘要最大字符数


class CompressionState:
    """压缩状态（用于调试和日志）。"""

    def __init__(self):
        self.compressed_at: Optional[float] = None
        self.original_count: int = 0
        self.compressed_count: int = 0
        self.summary_text: str = ""


def check_compression_model_feasibility(aux_model: str = "") -> bool:
    """检查辅助模型是否适合压缩（生产版会检查 aux context window ≥ main threshold）。"""
    # repro 版：只要有辅助模型就认为可行
    return bool(aux_model)


def compress_context(
    messages: List[Dict[str, Any]],
    engine: Optional[ContextEngine] = None,
    aux_model: str = "",
) -> Tuple[List[Dict[str, Any]], str, CompressionState]:
    """压缩上下文消息列表。

    返回：(压缩后消息, 摘要文本, 压缩状态)

    压缩策略：
    1. 保留 system prompt + 前 HEAD_KEEP 条
    2. 中间部分替换为摘要
    3. 保留最后 TAIL_KEEP 条
    """
    state = CompressionState()
    state.original_count = len(messages)

    if len(messages) <= HEAD_KEEP + TAIL_KEEP:
        return messages, "", state

    # 分割
    head = messages[:HEAD_KEEP]
    tail = messages[-TAIL_KEEP:]
    middle = messages[HEAD_KEEP:-TAIL_KEEP]

    # 生成摘要（repro 版简化为长度截断，生产版用 LLM 摘要）
    summary_parts = []
    for msg in middle:
        content = str(msg.get("content", ""))[:300]
        role = msg.get("role", "unknown")
        summary_parts.append(f"[{role}]: {content[:100]}...")

    summary_text = "\n".join(summary_parts)[:SUMMARY_MAX_CHARS]
    state.summary_text = summary_text
    state.compressed_count = len(head) + 1 + len(tail)  # +1 是摘要消息
    state.compressed_at = __import__("time").time()

    # 插入摘要消息
    summary_msg = {
        "role": "system",
        "content": f"## 历史对话摘要（已压缩）\n{summary_text}",
    }

    compressed = head + [summary_msg] + tail
    logger.info(f"Compressed {state.original_count} → {state.compressed_count} messages")

    return compressed, summary_text, state