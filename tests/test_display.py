"""显示逻辑模块测试。"""

import pytest
from agent.display import (
    render_banner,
    render_message,
    render_tool_call,
    render_thinking_indicator,
    render_progress_bar,
    render_summary,
    ConsoleRenderer,
    get_renderer,
)


class TestRenderBanner:
    """测试 render_banner 函数。"""

    def test_default_title(self):
        """默认标题应正确渲染。"""
        result = render_banner()
        assert "Hermes Agent" in result

    def test_custom_title(self):
        """自定义标题应正确渲染。"""
        result = render_banner("Custom Title")
        assert "Custom Title" in result

    def test_contains_border(self):
        """应包含边框字符。"""
        result = render_banner()
        assert "━" in result


class TestRenderMessage:
    """测试 render_message 函数。"""

    def test_user_message(self):
        """用户消息应正确渲染。"""
        result = render_message("user", "Hello")
        assert "USER" in result
        assert "Hello" in result

    def test_assistant_message(self):
        """AI 消息应正确渲染。"""
        result = render_message("assistant", "Hi there")
        assert "ASSISTANT" in result
        assert "Hi there" in result

    def test_tool_message(self):
        """工具消息应正确渲染。"""
        result = render_message("tool", "Tool result")
        assert "TOOL" in result

    def test_long_message_truncated(self):
        """长消息应被截断。"""
        long_text = "x" * 300
        result = render_message("user", long_text)
        assert "..." in result

    def test_indent_control(self):
        """缩进应正确应用。"""
        result = render_message("user", "Hello", indent=4)
        assert "    " in result[:4]


class TestRenderToolCall:
    """测试 render_tool_call 函数。"""

    def test_basic_rendering(self):
        """基本渲染应包含工具名和参数。"""
        result = render_tool_call("search", {"query": "test"})
        assert "search" in result
        assert "query" in result

    def test_with_result(self):
        """带结果的渲染应包含结果信息。"""
        result = render_tool_call("search", {"query": "test"}, "Result")
        assert "Result" in result

    def test_long_result_truncated(self):
        """长结果应被截断。"""
        long_result = "x" * 200
        result = render_tool_call("search", {}, long_result)
        assert "..." in result


class TestRenderThinkingIndicator:
    """测试 render_thinking_indicator 函数。"""

    def test_spinner_character(self):
        """应包含 spinner 字符。"""
        result = render_thinking_indicator(0)
        assert "⠋" in result or "Thinking" in result

    def test_with_tool_name(self):
        """带工具名应显示工具名。"""
        result = render_thinking_indicator(1, "search")
        assert "search" in result


class TestRenderProgressBar:
    """测试 render_progress_bar 函数。"""

    def test_zero_progress(self):
        """零进度应显示 0%。"""
        result = render_progress_bar(0, 100)
        assert "0%" in result

    def test_full_progress(self):
        """满进度应显示 100%。"""
        result = render_progress_bar(100, 100)
        assert "100%" in result

    def test_half_progress(self):
        """一半进度应显示 50%。"""
        result = render_progress_bar(50, 100)
        assert "50%" in result

    def test_zero_total(self):
        """总数为零时应安全处理。"""
        result = render_progress_bar(0, 0)
        assert "0%" in result


class TestConsoleRenderer:
    """测试 ConsoleRenderer 类。"""

    def test_create_instance(self):
        """应能创建实例。"""
        renderer = ConsoleRenderer()
        assert renderer.verbose is True

    def test_verbose_control(self):
        """verbose 控制应生效。"""
        renderer = ConsoleRenderer(verbose=False)
        assert renderer.verbose is False

    def test_get_global_renderer(self):
        """应获取全局渲染器实例。"""
        renderer = get_renderer()
        assert isinstance(renderer, ConsoleRenderer)
