"""Commit 12b 验收测试：TUI 完整对话流（含 agent 集成）。"""

import asyncio
import pytest
from unittest.mock import MagicMock, patch

from tui.ui import SimpleTUI


@pytest.fixture
def fake_agent():
    """伪造 agent，返回固定响应。"""
    agent = MagicMock()
    agent.run_conversation.return_value = {
        "final_response": "Hello from fake agent!",
        "messages": [
            {"role": "user", "content": "test"},
            {"role": "assistant", "content": "Hello from fake agent!"},
        ],
    }
    return agent


def test_tui_with_agent(fake_agent):
    """TUI 绑定 agent 后状态正确。"""
    tui = SimpleTUI(agent=fake_agent)
    tui.set_agent(fake_agent)
    assert tui._agent is fake_agent


@pytest.mark.asyncio
async def test_handle_input_calls_agent(fake_agent):
    """运行时输入 → 调用 agent.run_conversation。"""
    tui = SimpleTUI(agent=fake_agent)
    tui.start()

    response = await tui.handle_input("你好")

    # 检查 agent 被调用（而不是返回占位响应）
    fake_agent.run_conversation.assert_called_once_with("你好")
    messages = tui.get_messages()
    assert len(messages) == 2
    assert messages[0]["role"] == "user"
    assert messages[0]["content"] == "你好"
    assert messages[1]["role"] == "assistant"


@pytest.mark.asyncio
async def test_tui_preserves_messages_across_calls(fake_agent):
    """多次输入累积对话历史。"""
    tui = SimpleTUI(agent=fake_agent)
    tui.start()

    await tui.handle_input("第一句")
    await tui.handle_input("第二句")

    messages = tui.get_messages()
    assert len(messages) == 4
    assert messages[0]["content"] == "第一句"
    assert messages[2]["content"] == "第二句"


def test_clear_messages_resets_history(fake_agent):
    """清空消息后历史为空。"""
    tui = SimpleTUI(agent=fake_agent)
    tui.start()
    # 使用 asyncio.run 而非 get_event_loop()，兼容 Python 3.10+
    asyncio.run(tui.handle_input("test"))
    assert len(tui.get_messages()) == 2

    tui.clear_messages()
    assert tui.get_messages() == []