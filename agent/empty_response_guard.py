"""空响应防护模块（复现版补充）。

⚠️ [REPRO-ADDED] 此文件为复现版补充，生产版为空响应防护相关逻辑分散在 run_agent.py。
【作用】检测并处理模型返回的空响应，避免后续流程中断。
【为什么需要】生产版常见边界情况：模型偶尔返回 None、""、空白字符等无效响应。
【实现策略】轻量级检测 + 自动重试 + 降级策略。
"""

import json
import logging
from typing import List, Optional

logger = logging.getLogger(__name__)

# 空响应模式定义
_EMPTY_PATTERNS = [
    None,              # Python None
    "",                # 空字符串
    " ",               # 单空格
    "\n",              # 换行符
    "\t",              # 制表符
    " ",               # 多个空格
    "\n\n",            # 多个换行
]


def is_empty_response(response) -> bool:
    """检测响应是否为空。

    为什么多种检测：模型可能返回 None、空字符串、纯空白等不同形式的空响应。
    
    Args:
        response: 模型返回的原始响应
        
    Returns:
        bool: True 如果响应为空
    """
    if response is None:
        return True
    
    if isinstance(response, str):
        # 检查空字符串或纯空白
        if not response.strip():
            return True
        # 检查特殊空响应标记
        if response in _EMPTY_PATTERNS:
            return True
    
    if isinstance(response, dict):
        # 检查 JSON 响应中的 content 字段
        content = response.get("content", "")
        if not content or not content.strip():
            return True
    
    return False


def fix_empty_response(original_response, fallback_message="系统繁忙，请稍后重试。") -> dict:
    """修复空响应，返回降级策略结果。

    为什么返回 dict：与生产版 AIAgent.run_conversation() 的返回格式一致。
    
    Args:
        original_response: 原始空响应
        fallback_message: 降级时使用的默认消息
        
    Returns:
        dict: 修复后的响应，包含 final_response 和 fix_strategy
    """
    logger.warning(f"检测到空响应，使用降级策略: {fallback_message}")
    
    return {
        "final_response": fallback_message,
        "fix_strategy": "fallback_message",
        "original_was_empty": True,
    }


def retry_with_hint(response, hint_message: str = "请提供一个简洁的回答。", max_retries: int = 2) -> Optional[dict]:
    """对空响应进行重试，附带提示信息。

    为什么重试：有时空响应是暂时性的（如模型理解偏差），重试可能成功。
    为什么限制重试次数：防止无限循环。
    
    Args:
        response: 原始空响应
        hint_message: 重试时附加的提示
        max_retries: 最大重试次数（默认 2）
        
    Returns:
        dict: 重试结果，如果所有重试都失败则返回 None
    """
    logger.info(f"尝试重试空响应，最多 {max_retries} 次")
    
    # 实际重试逻辑需要在 AIAgent 主循环中调用
    # 这里只返回提示，由调用方决定如何重试
    return {
        "need_retry": True,
        "hint": hint_message,
        "remaining_retries": max_retries,
    }


def detect_response_pattern(messages: List[dict], response) -> str:
    """检测响应的模式，用于日志和监控。

    为什么需要模式检测：不同类型的空响应需要不同的处理策略。
    
    Args:
        messages: 当前对话历史
        response: 模型响应
        
    Returns:
        str: 响应模式描述（"none", "empty_string", "whitespace_only", "valid"）
    """
    if response is None:
        return "none"
    
    if isinstance(response, str):
        if not response.strip():
            return "whitespace_only"
        return "valid"
    
    if isinstance(response, dict):
        content = response.get("content", "")
        if not content:
            return "empty_dict"
        return "valid"
    
    return "unknown_type"


def process_response(messages: List[dict], response) -> dict:
    """处理响应的主入口函数。

    为什么封装成函数：统一处理逻辑，便于测试和扩展。
    
    Args:
        messages: 当前对话历史
        response: 模型响应
        
    Returns:
        dict: 包含 final_response 和元数据的完整响应
    """
    if is_empty_response(response):
        pattern = detect_response_pattern(messages, response)
        logger.warning(f"空响应检测: pattern={pattern}")
        
        return fix_empty_response(response)
    
    # 响应有效，直接返回
    return {
        "final_response": response if isinstance(response, str) else response.get("content", ""),
        "fix_strategy": None,
        "original_was_empty": False,
    }


# 导出公共接口
__all__ = [
    "is_empty_response",
    "fix_empty_response",
    "retry_with_hint",
    "detect_response_pattern",
    "process_response",
]
