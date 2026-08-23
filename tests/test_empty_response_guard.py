"""空响应防护模块测试。"""

import pytest
from agent.empty_response_guard import (
    is_empty_response,
    fix_empty_response,
    retry_with_hint,
    detect_response_pattern,
    process_response,
)


class TestIsEmptyResponse:
    """测试 is_empty_response 函数。"""

    def test_none_response(self):
        """None 响应应为空。"""
        assert is_empty_response(None) is True

    def test_empty_string(self):
        """空字符串应为空。"""
        assert is_empty_response("") is True

    def test_whitespace_string(self):
        """纯空白字符串应为空。"""
        assert is_empty_response("   ") is True
        assert is_empty_response("\n\t") is True

    def test_valid_string(self):
        """有效字符串不应为空。"""
        assert is_empty_response("Hello, world!") is False
        assert is_empty_response("  Hello  ") is False

    def test_dict_with_content(self):
        """含内容的字典不应为空。"""
        assert is_empty_response({"content": "Hello"}) is False

    def test_dict_without_content(self):
        """无 content 字段的字典应检测为空。"""
        assert is_empty_response({}) is True

    def test_dict_with_empty_content(self):
        """空 content 字段应为空。"""
        assert is_empty_response({"content": ""}) is True
        assert is_empty_response({"content": "   "}) is True


class TestFixEmptyResponse:
    """测试 fix_empty_response 函数。"""

    def test_returns_fallback(self):
        """应返回降级消息。"""
        result = fix_empty_response(None)
        assert "final_response" in result
        assert result["fix_strategy"] == "fallback_message"
        assert result["original_was_empty"] is True

    def test_custom_fallback(self):
        """应支持自定义降级消息。"""
        result = fix_empty_response(None, fallback_message="Custom fallback")
        assert result["final_response"] == "Custom fallback"


class TestRetryWithHint:
    """测试 retry_with_hint 函数。"""

    def test_returns_retry_info(self):
        """应返回重试信息。"""
        result = retry_with_hint(None)
        assert result["need_retry"] is True
        assert result["remaining_retries"] == 2
        assert "hint" in result

    def test_custom_max_retries(self):
        """应支持自定义最大重试次数。"""
        result = retry_with_hint(None, max_retries=5)
        assert result["remaining_retries"] == 5


class TestDetectResponsePattern:
    """测试 detect_response_pattern 函数。"""

    def test_none_pattern(self):
        """None 响应应返回 'none' 模式。"""
        assert detect_response_pattern([], None) == "none"

    def test_whitespace_pattern(self):
        """空白字符串应返回 'whitespace_only' 模式。"""
        assert detect_response_pattern([], "   ") == "whitespace_only"

    def test_valid_pattern(self):
        """有效字符串应返回 'valid' 模式。"""
        assert detect_response_pattern([], "Hello") == "valid"

    def test_dict_empty_pattern(self):
        """空字典应返回 'empty_dict' 模式。"""
        assert detect_response_pattern([], {}) == "empty_dict"

    def test_dict_valid_pattern(self):
        """有效字典应返回 'valid' 模式。"""
        assert detect_response_pattern([], {"content": "Hello"}) == "valid"


class TestProcessResponse:
    """测试 process_response 主入口函数。"""

    def test_process_none_response(self):
        """处理 None 响应应触发降级。"""
        result = process_response([], None)
        assert result["original_was_empty"] is True
        assert result["fix_strategy"] is not None

    def test_process_valid_response(self):
        """处理有效响应应直接返回。"""
        result = process_response([], "Hello, world!")
        assert result["original_was_empty"] is False
        assert result["fix_strategy"] is None
        assert result["final_response"] == "Hello, world!"

    def test_process_dict_response(self):
        """处理字典响应应提取 content。"""
        result = process_response([], {"content": "Hello"})
        assert result["final_response"] == "Hello"
