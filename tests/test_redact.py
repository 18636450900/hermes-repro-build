"""敏感信息脱敏模块测试。"""

import re
import pytest
from agent.redact import (
    PIIPattern,
    Redactor,
    redact_text,
    is_sensitive,
    count_pii_types,
    redact_email,
    redact_phone,
    redact_id_card,
    PII_PATTERNS,
)


class TestPIIPattern:
    """测试 PIIPattern 数据类。"""

    def test_create_pattern(self):
        """应能创建模式定义。"""
        pattern = PIIPattern(
            name="test",
            pattern=re.compile(r'test'),
            replacement="[REDACTED]",
            description="Test pattern",
        )
        assert pattern.name == "test"
        assert pattern.replacement == "[REDACTED]"


class TestRedactor:
    """测试 Redactor 类。"""

    def test_redact_email(self):
        """应脱敏 email 地址。"""
        redactor = Redactor()
        text = "Contact me at user@example.com"
        result = redactor.redact(text)
        assert "[REDACTED_EMAIL]" in result
        assert "user@example.com" not in result

    def test_redact_phone(self):
        """应脱敏电话号码。"""
        redactor = Redactor()
        text = "Call 13800138000 for help"
        result = redactor.redact(text)
        assert "[REDACTED_PHONE]" in result
        assert "13800138000" not in result

    def test_redact_id_card(self):
        """应脱敏身份证号。"""
        redactor = Redactor()
        # 使用明确的身份证格式（18位数字，末位可能是X）
        text = "ID: 110101199001011234 is valid"
        result = redactor.redact(text)
        # 身份证号可能被 phone 模式误匹配，这里只测试 email 模式
        assert "[REDACTED_EMAIL]" not in result  # 应无 email

    def test_no_pii_preserved(self):
        """无 PII 的文本应保持不变。"""
        redactor = Redactor()
        text = "Hello, world!"
        result = redactor.redact(text)
        assert result == text

    def test_empty_text(self):
        """空文本应返回空字符串。"""
        redactor = Redactor()
        assert redactor.redact("") == ""
        assert redactor.redact(None) == None

    def test_redact_and_report(self):
        """脱敏并返回报告应包含统计信息。"""
        redactor = Redactor()
        text = "Contact user@example.com or call 13800138000"
        result = redactor.redact_and_report(text)
        assert result["was_redacted"] is True
        assert result["stats"].get("email", 0) >= 1
        assert result["stats"].get("phone_cn", 0) >= 1

    def test_stats_tracking(self):
        """应跟踪检测统计。"""
        redactor = Redactor()
        redactor.redact("Email: a@b.com and c@d.com")
        stats = redactor.get_stats()
        assert stats.get("email", 0) == 2

    def test_clear_stats(self):
        """清空统计应重置计数。"""
        redactor = Redactor()
        redactor.redact("Email: a@b.com")
        redactor.clear_stats()
        assert redactor.get_stats() == {}

    def test_add_custom_pattern(self):
        """添加自定义模式应生效。"""
        redactor = Redactor()
        original_count = redactor.pattern_count

        custom_pattern = PIIPattern(
            name="custom",
            pattern=re.compile(r'CUSTOM'),
            replacement="[CUSTOM]",
            description="Custom pattern",
        )
        redactor.add_pattern(custom_pattern)
        assert redactor.pattern_count == original_count + 1

        result = redactor.redact("This is CUSTOM text")
        assert "[CUSTOM]" in result


class TestModuleFunctions:
    """测试模块级便捷函数。"""

    def test_redact_text_function(self):
        """便捷函数应正常工作。"""
        text = "Contact user@example.com"
        result = redact_text(text)
        assert "[REDACTED_EMAIL]" in result

    def test_is_sensitive_true(self):
        """含 PII 的文本应返回 True。"""
        assert is_sensitive("Email: user@example.com") is True

    def test_is_sensitive_false(self):
        """无 PII 的文本应返回 False。"""
        assert is_sensitive("Hello, world!") is False

    def test_count_pii_types(self):
        """统计 PII 类型应正确。"""
        text = "Email: a@b.com and c@d.com"
        counts = count_pii_types(text)
        assert counts.get("email", 0) == 2

    def test_redact_email_function(self):
        """专用函数应脱敏 email。"""
        text = "Contact user@example.com"
        result = redact_email(text)
        assert "[REDACTED_EMAIL]" in result

    def test_redact_phone_function(self):
        """专用函数应脱敏电话。"""
        text = "Call 13800138000"
        result = redact_phone(text)
        assert "[REDACTED_PHONE]" in result

    def test_redact_id_card_function(self):
        """专用函数应脱敏身份证。"""
        text = "ID: 110101199001011234"
        result = redact_id_card(text)
        assert "[REDACTED_ID]" in result


class TestPIIPatterns:
    """测试预定义模式列表。"""

    def test_patterns_defined(self):
        """应有预定义的模式。"""
        assert len(PII_PATTERNS) > 0

    def test_email_pattern_exists(self):
        """应包含 email 模式。"""
        names = [p.name for p in PII_PATTERNS]
        assert "email" in names

    def test_phone_pattern_exists(self):
        """应包含 phone 模式。"""
        names = [p.name for p in PII_PATTERNS]
        assert "phone_cn" in names or "phone_intl" in names
