"""Agent 核心层——Prompt 缓存边界。

中文学习注释：
Anthropic 的 prompt caching 要求在消息中找到一个"稳定前缀"，
从该位置开始缓存，避免每次请求都重新发送相同内容。
核心机制：注册 stable prefix → 在 cache planner 中标记 breakpoint。
"""

from __future__ import annotations

import logging
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)


# 全局注册表：stable prefix → 标记位置
_prefix_registry: Dict[str, int] = {}


def register_stable_prefix(prefix: str) -> None:
    """注册一个稳定前缀（skill webhook/cron builder 调用）。

    为什么：skill 和 cron 消息由 builder 拼接，只有 builder 知道
    稳定部分（scaffold）和易变部分（payload）的字节边界。
    注册后，cache planner 可以精确放置 cache_control 断点。
    repro 版简化：只记录 prefix 长度。
    """
    if prefix and len(prefix) > 10:
        _prefix_registry[prefix[:50]] = len(prefix)
        logger.debug(f"Registered stable prefix (len={len(prefix)})")


def find_cache_breakpoint(messages: List[Dict]) -> Optional[int]:
    """在所有消息中找到最近的稳定前缀断点。

    返回：第一个包含注册 prefix 的消息索引，None 表示无断点。
    生产版会扫描消息内容匹配 registered prefixes。
    """
    for i, msg in enumerate(messages):
        content = msg.get("content", "")
        if isinstance(content, str) and content:
            for prefix, length in _prefix_registry.items():
                if prefix[:30] in content:
                    return i
    return None


def get_cache_plan(messages: List[Dict], tools: Optional[List] = None) -> Dict:
    """生成缓存计划：标记哪些消息段需要 cache_control。

    生产版：4 个 breakpoint（system prefix、system end、last 2 non-system）。
    repro 版：简化为只标记第一条系统消息。
    """
    plan = {"messages": [], "tools": tools or []}
    for i, msg in enumerate(messages):
        new_msg = dict(msg)
        if msg.get("role") == "system" and i == 0:
            # 第一条 system 消息标记为 cached
            new_msg["cache_control"] = {"type": "ephemeral"}
        plan["messages"].append(new_msg)
    return plan