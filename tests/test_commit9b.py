"""Commit 9b 验收测试：Telegram 适配器 mock 模式。"""

import asyncio
import pytest

from gateway.platforms.telegram import TelegramAdapter


@pytest.fixture
def loop():
    """创建事件循环。"""
    return asyncio.new_event_loop()


@pytest.fixture
def mock_adapter(loop):
    """创建 mock 模式的 Telegram 适配器。"""
    return TelegramAdapter(bot_token="mocker", loop=loop)


@pytest.fixture
def real_adapter(loop):
    """创建需要真实 token 的适配器。"""
    return TelegramAdapter(bot_token="123456:ABC-DEF1234ghIkl-zyx57W2v1u123ew11", loop=loop)


@pytest.mark.asyncio
async def test_mock_adapter_start_stop(mock_adapter):
    """mock 模式启动/停止无异常。"""
    await mock_adapter.start()
    assert mock_adapter._running is True
    await mock_adapter.stop()
    assert mock_adapter._running is False


@pytest.mark.asyncio
async def test_get_platform_name(mock_adapter):
    """平台名称为 telegram。"""
    name = await mock_adapter.get_platform_name()
    assert name == "telegram"


@pytest.mark.asyncio
async def test_handle_message_text(mock_adapter):
    """处理文本消息返回响应。"""
    await mock_adapter.start()  # 需要先启动
    message = {
        "message_id": 1,
        "from": {"id": 123, "is_bot": False, "first_name": "Test"},
        "chat": {"id": 456, "type": "private"},
        "date": 1234567890,
        "text": "Hello",
    }
    response = await mock_adapter.handle_message(message)
    assert response is not None
    assert "Hello" in response


@pytest.mark.asyncio
async def test_handle_message_empty_text(mock_adapter):
    """空文本消息返回 None。"""
    message = {
        "message_id": 2,
        "from": {"id": 123, "is_bot": False},
        "chat": {"id": 456, "type": "private"},
        "text": "",
    }
    response = await mock_adapter.handle_message(message)
    assert response is None


@pytest.mark.asyncio
async def test_handle_message_bot_self_filtered(mock_adapter):
    """过滤机器人自己发的消息。"""
    message = {
        "message_id": 3,
        "from": {"id": 999, "is_bot": True, "first_name": "Bot"},
        "chat": {"id": 456, "type": "private"},
        "text": "I am a bot",
    }
    response = await mock_adapter.handle_message(message)
    assert response is None


@pytest.mark.asyncio
async def test_handle_message_when_not_running(mock_adapter):
    """未启动时处理消息返回 None。"""
    message = {
        "message_id": 4,
        "from": {"id": 123, "is_bot": False},
        "chat": {"id": 456, "type": "private"},
        "text": "Test",
    }
    response = await mock_adapter.handle_message(message)
    assert response is None