"""Commit 12a 验收测试：TUI 基础功能。"""

import pytest
import asyncio

from tui.ui import SimpleTUI


@pytest.fixture
def tui():
    """创建 TUI 实例。"""
    return SimpleTUI()


def test_initial_state(tui):
    """初始状态正确。"""
    assert tui._running is False
    assert tui._messages == []
    assert tui.show_status()


def test_start_stop(tui):
    """启动/停止正常。"""
    tui.start()
    assert tui._running is True
    tui.stop()
    assert tui._running is False


def test_add_and_get_messages(tui):
    """添加和获取消息正常。"""
    tui.add_message("user", "Hello")
    tui.add_message("assistant", "Hi there")
    
    messages = tui.get_messages()
    assert len(messages) == 2
    assert messages[0]["role"] == "user"
    assert messages[0]["content"] == "Hello"
    assert messages[1]["role"] == "assistant"
    assert messages[1]["content"] == "Hi there"


def test_clear_messages(tui):
    """清空消息正常。"""
    tui.add_message("user", "Test")
    assert len(tui.get_messages()) == 1
    
    tui.clear_messages()
    assert tui.get_messages() == []


@pytest.mark.asyncio
async def test_handle_input_when_running(tui):
    """运行中处理输入返回响应。"""
    tui.start()
    response = await tui.handle_input("Hello")
    assert response is not None
    assert "Hello" in response


@pytest.mark.asyncio
async def test_handle_input_when_not_running(tui):
    """未运行时处理输入返回 None。"""
    # tui._running = False by default
    response = await tui.handle_input("Hello")
    assert response is None


def test_status_contains_info(tui):
    """状态文本包含关键信息。"""
    tui.start()
    status = tui.show_status()
    assert "Hermes Agent TUI" in status
    assert "Running" in status