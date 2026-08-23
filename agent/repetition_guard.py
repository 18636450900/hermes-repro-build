"""重复响应防护模块（复现版补充）。

⚠️ [REPRO-ADDED] 此文件为复现版补充，生产版为 agent/repetition_guard.py。
【作用】检测并去重连续的相似响应，防止模型陷入循环。
【为什么需要】模型有时会生成重复内容（如连续输出相同工具调用、相同回复）。
【实现策略】滑动窗口 + N-gram 相似度检测。
"""

import hashlib
import logging
from collections import deque
from typing import Deque, List, Optional

logger = logging.getLogger(__name__)

# 重复检测参数
DEFAULT_WINDOW_SIZE = 5      # 窗口大小：最近 N 轮
DEFAULT_SIMILARITY_THRESHOLD = 0.85  # 相似度阈值：>85% 视为重复


class RepetitionGuard:
    """重复响应检测器。

    为什么使用滑动窗口：只关注最近 N 轮，避免历史对话影响检测。
    为什么计算 hash：快速比较，避免每次比较整个响应内容。
    """

    def __init__(self, window_size: int = DEFAULT_WINDOW_SIZE,
                 similarity_threshold: float = DEFAULT_SIMILARITY_THRESHOLD):
        self.window_size = window_size
        self.similarity_threshold = similarity_threshold
        self._recent_responses: Deque[str] = deque(maxlen=window_size)
        self._recent_hashes: Deque[str] = deque(maxlen=window_size)

    def add_response(self, response: str) -> bool:
        """添加响应到滑动窗口。

        Args:
            response: 新响应内容
            
        Returns:
            bool: True 如果响应已添加成功
        """
        response_hash = self._compute_hash(response)
        self._recent_responses.append(response)
        self._recent_hashes.append(response_hash)
        return True

    def check_repetition(self, new_response: str) -> dict:
        """检查新响应是否与历史响应重复。

        为什么检查重复：检测模型循环生成的场景。
        为什么返回 dict：提供详细的结果信息（是否重复、相似度、建议操作）。
        
        Args:
            new_response: 待检查的新响应
            
        Returns:
            dict: 检测结果
                - is_repetitive: bool
                - similarity: float
                - matched_index: int (匹配的历史响应索引)
                - action: str (recommendation)
        """
        if not self._recent_responses:
            return {
                "is_repetitive": False,
                "similarity": 0.0,
                "matched_index": -1,
                "action": "proceed",
            }

        new_hash = self._compute_hash(new_response)
        similarity_scores = []

        # 计算与新响应的相似度
        for i, existing_hash in enumerate(self._recent_hashes):
            score = self._calculate_similarity(new_hash, existing_hash)
            similarity_scores.append((i, score))

        # 找出最高相似度
        if similarity_scores:
            best_match_index, best_similarity = max(similarity_scores, key=lambda x: x[1])
        else:
            best_match_index, best_similarity = -1, 0.0

        # 判断是否重复
        is_repetitive = best_similarity >= self.similarity_threshold

        if is_repetitive:
            logger.warning(f"检测到重复响应！相似度={best_similarity:.2f}, "
                          f"匹配历史索引={best_match_index}")
            return {
                "is_repetitive": True,
                "similarity": best_similarity,
                "matched_index": best_match_index,
                "action": "diversify",
            }

        # 不重复，添加到窗口
        self.add_response(new_response)
        return {
            "is_repetitive": False,
            "similarity": best_similarity,
            "matched_index": -1,
            "action": "proceed",
        }

    def _compute_hash(self, text: str) -> str:
        """计算文本的简化 hash（用于快速比较）。

        为什么用 hash：完整字符串比较开销大，hash 足够区分不同文本。
        
        Args:
            text: 输入文本
            
        Returns:
            str: hash 值
        """
        # 简化：去除空白，取前 200 字符
        simplified = text.strip()[:200]
        return hashlib.md5(simplified.encode()).hexdigest()

    def _calculate_similarity(self, hash1: str, hash2: str) -> float:
        """计算两个 hash 的相似度（简化版：基于字符匹配）。

        为什么简化：生产版使用编辑距离或语义相似度，这里用 hash 前缀匹配。
        
        Args:
            hash1: 第一个 hash
            hash2: 第二个 hash
            
        Returns:
            float: 相似度 (0.0 - 1.0)
        """
        if hash1 == hash2:
            return 1.0

        # 简化相似度：比较 hash 前缀长度
        min_len = min(len(hash1), len(hash2))
        match_len = 0
        for i in range(min_len):
            if hash1[i] == hash2[i]:
                match_len += 1
            else:
                break

        return match_len / min_len if min_len > 0 else 0.0

    def clear(self):
        """清空历史记录。

        何时调用：新对话开始时。
        """
        self._recent_responses.clear()
        self._recent_hashes.clear()

    @property
    def history_size(self) -> int:
        """返回当前历史记录数量。

        Returns:
            int: 历史记录数量
        """
        return len(self._recent_responses)


def check_and_handle_repetition(messages: List[dict], new_response: str,
                                 guard: Optional[RepetitionGuard] = None) -> dict:
    """检测并处理重复响应的主入口函数。

    为什么封装成函数：统一处理逻辑，便于测试和扩展。
    
    Args:
        messages: 当前对话历史
        new_response: 新响应内容
        guard: 可选的 RepetitionGuard 实例（用于复用）
        
    Returns:
        dict: 检测结果
    """
    if guard is None:
        guard = RepetitionGuard()

    return guard.check_repetition(new_response)


# 导出公共接口
__all__ = [
    "RepetitionGuard",
    "check_and_handle_repetition",
    "DEFAULT_WINDOW_SIZE",
    "DEFAULT_SIMILARITY_THRESHOLD",
]
