import pytest
from unittest.mock import patch, MagicMock, AsyncMock
import asyncio


@pytest.mark.asyncio
async def test_browser_tool_init():
    """测试浏览器工具初始化"""
    from tools.browser_tool import BrowserTool

    tool = BrowserTool(headless=True)
    assert tool.headless == True
    assert tool.browser is None
    assert tool.page is None


@pytest.mark.asyncio
async def test_browser_tool_close():
    """测试浏览器工具关闭"""
    from tools.browser_tool import BrowserTool

    tool = BrowserTool()
    # 没有浏览器时应该不报错
    await tool.close()
    assert tool.browser is None


def test_browser_navigate_sync():
    """测试同步导航函数"""
    from tools.browser_tool import browser_navigate

    # 应该返回错误消息（因为没有真实浏览器）
    result = browser_navigate("https://example.com")
    assert "playwright" in result.lower() or "error" in result.lower() or "not installed" in result.lower()


def test_browser_screenshot_sync():
    """测试同步截图函数"""
    from tools.browser_tool import browser_screenshot

    result = browser_screenshot()
    assert "error" in result.lower() or "not installed" in result.lower()


def test_browser_click_sync():
    """测试同步点击函数"""
    from tools.browser_tool import browser_click

    result = browser_click("#some-selector")
    assert "error" in result.lower() or "not installed" in result.lower()


def test_browser_fill_sync():
    """测试同步填写函数"""
    from tools.browser_tool import browser_fill

    result = browser_fill("input", "test value")
    assert "error" in result.lower() or "not installed" in result.lower()


def test_browser_get_content_sync():
    """测试同步获取内容函数"""
    from tools.browser_tool import browser_get_content

    result = browser_get_content()
    assert "error" in result.lower() or "not installed" in result.lower()


def test_tavily_search_without_key():
    """测试 Tavily 搜索无 API Key"""
    from tools.tavily_search_tool import TavilySearchTool

    tool = TavilySearchTool()
    result = tool.search("test query")
    assert "TAVILY_API_KEY" in result or "error" in result.lower()


def test_image_generation_without_key():
    """测试图像生成无 API Key"""
    from tools.image_generation_tool import ImageGenerationTool

    tool = ImageGenerationTool()
    result = tool.generate("a cat")
    assert "OPENAI_API_KEY" in result or "error" in result.lower()


def test_whisper_without_key():
    """测试 Whisper 无 API Key"""
    from tools.whisper_tool import WhisperTranscriptionTool

    tool = WhisperTranscriptionTool()
    result = tool.transcribe("/nonexistent/file.mp3")
    assert "OPENAI_API_KEY" in result or "error" in result.lower()


def test_tts_without_key():
    """测试 TTS 无 API Key"""
    from tools.tts_tool import TTSTool

    tool = TTSTool()
    result = tool.speak("hello world")
    assert "OPENAI_API_KEY" in result or "error" in result.lower()


def test_mcp_connect_unknown_server():
    """测试 MCP 连接未知服务器"""
    from tools.mcp_tool import mcp_connect_server

    result = mcp_connect_server("unknown_server")
    assert "Unknown server" in result


def test_mcp_list_tools_unknown_server():
    """测试 MCP 列出工具未知服务器"""
    from tools.mcp_tool import mcp_list_tools

    result = mcp_list_tools("unknown_server")
    assert "Unknown server" in result
