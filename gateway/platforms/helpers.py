"""网关平台通用辅助函数（复现版补充）。

⚠️ [REPRO-ADDED] 此文件为复现版补充，生产版为 gateway/platforms/helpers.py（942行）。
【作用】提取跨平台重复逻辑：消息去重、文本批处理、Markdown 清理等。
【为什么下沉】这些是跨平台痛点，集中一处避免每个适配器重复实现和口径漂移。

参考生产版 gateway/platforms/helpers.py（942行），复现版简化为常用功能。
"""

import asyncio
import json
import logging
import re
import time
from pathlib import Path
from typing import Dict, Optional

logger = logging.getLogger(__name__)

# ============================================================
# 消息去重
# ============================================================


class MessageDeduplicator:
    """TTL-based 消息去重缓存。

    【用途】防止同一消息被多次处理（如 webhook 重试、网络重发）。
    【设计】FIFO 过期策略，超过 max_size 时按时间淘汰最旧的。

    使用示例：
        dedup = MessageDeduplicator()
        if dedup.is_duplicate("msg_123"):
            return  # 跳过重复
    """

    def __init__(self, max_size: int = 2000, ttl_seconds: float = 300):
        self._seen: Dict[str, float] = {}
        self._max_size = max_size
        self._ttl = ttl_seconds

    def is_duplicate(self, msg_id: str) -> bool:
        """判断消息是否已在 TTL 窗口内出现过。"""
        if not msg_id:
            return False
        now = time.time()
        if msg_id in self._seen:
            if now - self._seen[msg_id] < self._ttl:
                return True
            # 条目已过期，移除
            del self._seen[msg_id]
        self._seen[msg_id] = now
        # 超出容量时按时间淘汰最旧的
        if len(self._seen) > self._max_size:
            cutoff = now - self._ttl
            self._seen = {
                k: v for k, v in self._seen.items() if v > cutoff
            }
            if len(self._seen) > self._max_size:
                newest = sorted(
                    self._seen.items(), key=lambda x: x[1]
                )[-self._max_size:]
                self._seen = dict(newest)
        return False

    def discard(self, msg_id: str) -> None:
        """主动释放消息 ID（用于取消/失败的手动释放）。"""
        self._seen.pop(msg_id, None)


# ============================================================
# Markdown 清理
# ============================================================

# 预编译正则提升性能
_RE_BOLD = re.compile(r"\*\*(.+?)\*\*", re.DOTALL)
_RE_ITALIC_STAR = re.compile(r"\*(.+?)\*", re.DOTALL)
_RE_BOLD_UNDER = re.compile(r"\b__(?![\s_])(.+?)(?<![\\s_])__\b", re.DOTALL)
_RE_ITALIC_UNDER = re.compile(r"\b_(?![\s_])(.+?)(?<![\\s_])_\b", re.DOTALL)
_RE_CODE_BLOCK = re.compile(r"```[a-zA-Z0-9_+-]*\n?")
_RE_INLINE_CODE = re.compile(r"`(.+?)`")
_RE_HEADING = re.compile(r"^#{1,6}\s+", re.MULTILINE)
_RE_LINK = re.compile(r"\[([^\]]+)\]\([^\)]+\)")
_RE_MULTI_NEWLINE = re.compile(r"\n{3,}")


def strip_markdown(text: str) -> str:
    """剥离 Markdown 格式，用于纯文本平台（SMS、邮件等）。

    【为什么需要】不同平台对富文本支持不同：
    - 微信/SMS 需要纯文本
    - 电报/Slack 支持 Markdown
    - 统一在这里处理，避免各适配器重复实现

    【性能】预编译正则，避免每次调用重新编译。
    """
    if not text:
        return ""
    text = _RE_BOLD.sub(r"\1", text)
    text = _RE_ITALIC_STAR.sub(r"\1", text)
    text = _RE_BOLD_UNDER.sub(r"\1", text)
    text = _RE_ITALIC_UNDER.sub(r"\1", text)
    text = _RE_CODE_BLOCK.sub("", text)
    text = _RE_INLINE_CODE.sub(r"\1", text)
    text = _RE_HEADING.sub("", text)
    text = _RE_LINK.sub(r"\1", text)
    text = _RE_MULTI_NEWLINE.sub("\n\n", text)
    return text.strip()


def escape_markdown_v2(text: str) -> str:
    """转义 Telegram MarkdownV2 特殊字符。

    【为什么需要】Telegram 的 MarkdownV2 格式有特殊的转义要求，
    直接发送包含 * _ [ ] ( ) ~ ` > # + - = | { } . ! 的文本会报错。

    【哪些字符需要转义】
    - 反斜杠 \\
    - 下划线 _
    - 方括号 [ ]
    - 圆括号 ( )
    - 波浪号 ~
    - 反引号 `
    - 大于号 >
    - 井号 #
    - 加号 +
    - 减号 -
    - 等号 =
    - 竖线 |
    - 花括号 { }
    - 点 .
    - 感叹号 !
    """
    ESCAPE_CHARS = r"\_*[]()~`>#+=|-{}.!"
    result = []
    for ch in text:
        if ch in ESCAPE_CHARS:
            result.append(f"\\{ch}")
        else:
            result.append(ch)
    return "".join(result)


# ============================================================
# 文本批处理聚合
# ============================================================


class TextBatchAggregator:
    """聚合快速消息流为单条消息。

    【用途】处理 rapid-fire 事件（如多个短消息同时到达），
    延迟合并后批量发送，减少 API 调用次数。

    【设计】
    - batch_delay: 等待时间（秒），默认 0.6s
    - split_threshold: 长度阈值，超过则用更长等待时间

    使用示例：
        aggregator = TextBatchAggregator(handler=process_message)
        aggregator.enqueue(event, chat_id)
    """

    def __init__(
        self,
        handler,
        *,
        batch_delay: float = 0.6,
        split_delay: float = 2.0,
        split_threshold: int = 4000,
    ):
        self._handler = handler
        self._batch_delay = batch_delay
        self._split_delay = split_delay
        self._split_threshold = split_threshold
        self._pending: Dict[str, str] = {}
        self._pending_tasks: Dict[str, asyncio.Task] = {}

    def is_enabled(self) -> bool:
        return self._batch_delay > 0

    def enqueue(self, text: str, key: str) -> None:
        """添加文本到待处理队列。"""
        existing = self._pending.get(key, "")
        self._pending[key] = f"{existing}\n{text}" if existing else text

        # 取消之前的 flush 任务，启动新的
        prior = self._pending_tasks.get(key)
        if prior and not prior.done():
            prior.cancel()
        self._pending_tasks[key] = asyncio.create_task(self._flush(key))

    async def _flush(self, key: str) -> None:
        """等待后调度处理。"""
        current_task = self._pending_tasks.get(key)
        text = self._pending.pop(key, None)
        if not text:
            return

        # 最后一段较长时使用更长的等待时间
        delay = (
            self._split_delay
            if len(text.split("\n")[-1]) >= self._split_threshold
            else self._batch_delay
        )
        await asyncio.sleep(delay)

        try:
            await self._handler(text)
        except Exception:
            logger.exception("[TextBatchAggregator] Error processing batch for %s", key)

        if self._pending_tasks.get(key) is current_task:
            self._pending_tasks.pop(key, None)

    def cancel_all(self) -> None:
        """取消所有待处理任务。"""
        for task in self._pending_tasks.values():
            if not task.done():
                task.cancel()
        self._pending_tasks.clear()
        self._pending.clear()
