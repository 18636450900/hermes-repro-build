"""敏感信息脱敏模块（复现版补充）。

⚠️ [REPRO-ADDED] 此文件为复现版补充，生产版为 agent/redact.py。
【作用】自动检测并遮蔽 email、phone、credit card 等 PII（个人身份信息）。
【为什么需要】生产版隐私保护核心功能，防止敏感信息泄露到日志或响应中。
【实现策略】正则匹配 + 占位符替换 + 上下文感知。
"""

import logging
import re
from typing import Dict, List, Optional, Pattern
from dataclasses import dataclass

logger = logging.getLogger(__name__)

# PII 模式定义
@dataclass
class PIIPattern:
    """PII 模式定义。

    为什么使用 dataclass：结构化定义，便于扩展和管理。
    """
    name: str
    pattern: Pattern
    replacement: str
    description: str


# 预定义的 PII 模式
PII_PATTERNS: List[PIIPattern] = [
    # Email 地址
    PIIPattern(
        name="email",
        pattern=re.compile(r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}'),
        replacement="[REDACTED_EMAIL]",
        description="电子邮件地址",
    ),
    # 电话号码（中国手机号）
    PIIPattern(
        name="phone_cn",
        pattern=re.compile(r'1[3-9]\d{9}'),
        replacement="[REDACTED_PHONE]",
        description="中国大陆手机号码",
    ),
    # 电话号码（国际格式）
    PIIPattern(
        name="phone_intl",
        pattern=re.compile(r'\+?1?\d{9,15}'),
        replacement="[REDACTED_PHONE]",
        description="国际电话号码",
    ),
    # 身份证号（中国）
    PIIPattern(
        name="id_card_cn",
        pattern=re.compile(r'\d{17}[\dXx]'),
        replacement="[REDACTED_ID]",
        description="中国大陆身份证号码",
    ),
    # 信用卡号（简化检测）
    PIIPattern(
        name="credit_card",
        pattern=re.compile(r'\b\d{4}[\s-]?\d{4}[\s-]?\d{4}[\s-]?\d{4}\b'),
        replacement="[REDACTED_CC]",
        description="信用卡号码",
    ),
    # IP 地址
    PIIPattern(
        name="ip_address",
        pattern=re.compile(r'\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b'),
        replacement="[REDACTED_IP]",
        description="IP 地址",
    ),
    # API Key（简化检测）
    PIIPattern(
        name="api_key",
        pattern=re.compile(r'(api[_-]?key|apikey|access[_-]?token|secret)[\s]*[:=][\s]*["\']?[a-zA-Z0-9_-]{20,}["\']?'),
        replacement=r"\1=[REDACTED_KEY]",
        description="API 密钥或令牌",
    ),
    # URL 中的认证信息
    PIIPattern(
        name="url_creds",
        pattern=re.compile(r'(https?://)([^:@\s]+):([^@\s]+)@'),
        replacement=r"\1[REDACTED_USER]:[REDACTED_PASS]@",
        description="URL 中的用户名密码",
    ),
]


class Redactor:
    """敏感信息脱敏器。

    为什么独立类：便于测试和替换（如 mock 正则）。
    """

    def __init__(self, patterns: Optional[List[PIIPattern]] = None,
                 strict_mode: bool = False):
        """初始化脱敏器。

        Args:
            patterns: 自定义 PII 模式列表，None 使用默认
            strict_mode: 严格模式（更多检测，更多误报）
        """
        self._patterns = patterns if patterns is not None else PII_PATTERNS
        self._strict_mode = strict_mode
        self._stats: Dict[str, int] = {}

    def redact(self, text: str) -> str:
        """对文本进行脱敏处理。

        Args:
            text: 输入文本
            
        Returns:
            str: 脱敏后的文本
        """
        if not text:
            return text

        result = text
        for pattern in self._patterns:
            matches = pattern.pattern.findall(result)
            if matches:
                self._stats[pattern.name] = self._stats.get(pattern.name, 0) + len(matches)
                result = pattern.pattern.sub(pattern.replacement, result)

        return result

    def redact_and_report(self, text: str) -> Dict:
        """脱敏处理并返回报告。

        为什么返回报告：便于监控和审计。

        Args:
            text: 输入文本
            
        Returns:
            Dict: 包含脱敏结果和统计信息
        """
        original_text = text
        redacted_text = self.redact(text)

        return {
            "original_length": len(original_text),
            "redacted_length": len(redacted_text),
            "redacted_text": redacted_text,
            "stats": dict(self._stats),
            "was_redacted": original_text != redacted_text,
        }

    def get_stats(self) -> Dict[str, int]:
        """获取脱敏统计信息。

        Returns:
            Dict[str, int]: PII 类型 -> 检测次数
        """
        return dict(self._stats)

    def clear_stats(self):
        """清空统计信息（用于重置）。"""
        self._stats.clear()

    @property
    def pattern_count(self) -> int:
        """获取已注册的 PII 模式数量。"""
        return len(self._patterns)

    def add_pattern(self, pattern: PIIPattern):
        """添加自定义 PII 模式。

        Args:
            pattern: 新的 PII 模式
        """
        self._patterns.append(pattern)
        logger.info(f"添加自定义 PII 模式: {pattern.name}")


def redact_text(text: str, strict: bool = False) -> str:
    """快速脱敏函数（便捷接口）。

    为什么提供快捷函数：常用场景无需创建实例。

    Args:
        text: 输入文本
        strict: 是否使用严格模式
        
    Returns:
        str: 脱敏后的文本
    """
    redactor = Redactor(strict_mode=strict)
    return redactor.redact(text)


def is_sensitive(text: str) -> bool:
    """检查文本是否包含敏感信息。

    Args:
        text: 输入文本
        
    Returns:
        bool: True 如果包含敏感信息
    """
    redactor = Redactor()
    return redactor.redact(text) != text


def count_pii_types(text: str) -> Dict[str, int]:
    """统计文本中各类型 PII 的数量。

    Args:
        text: 输入文本
        
    Returns:
        Dict[str, int]: PII 类型 -> 数量
    """
    redactor = Redactor()
    redactor.redact(text)
    return redactor.get_stats()


# 便捷函数
def redact_email(text: str) -> str:
    """脱敏 email 地址。"""
    pattern = next(p for p in PII_PATTERNS if p.name == "email")
    return pattern.pattern.sub(pattern.replacement, text)


def redact_phone(text: str) -> str:
    """脱敏电话号码。"""
    # 中国手机号
    text = re.sub(r'1[3-9]\d{9}', '[REDACTED_PHONE]', text)
    # 国际格式
    text = re.sub(r'\+?1?\d{9,15}', '[REDACTED_PHONE]', text)
    return text


def redact_id_card(text: str) -> str:
    """脱敏身份证号。"""
    return re.sub(r'\d{17}[\dXx]', '[REDACTED_ID]', text)


# 导出公共接口
__all__ = [
    "PIIPattern",
    "Redactor",
    "redact_text",
    "is_sensitive",
    "count_pii_types",
    "redact_email",
    "redact_phone",
    "redact_id_card",
    "PII_PATTERNS",
]
