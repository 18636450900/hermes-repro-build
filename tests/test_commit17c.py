"""Commit 17c 验收测试：网关层（平台注册 + 微信适配器）。"""

import asyncio
import json

import pytest

from gateway.platforms.base import BaseAdapter, MessageEvent, MessageType, SendResult
from gateway.platform_registry import PlatformRegistry
from gateway.platforms.weixin import WeixinAdapter


def test_platform_registry_register_and_get():
    """平台注册表注册和获取。"""
    registry = PlatformRegistry()

    class FakeAdapter(BaseAdapter):
        async def get_platform_name(self) -> str:
            return "fake"

        async def start(self):
            pass

        async def stop(self):
            pass

        async def handle_message(self, raw):
            return None

        async def send(self, event, text):
            return SendResult(success=True)

    registry.register("fake", FakeAdapter)
    assert "fake" in registry.list_registered()
    assert registry.get_adapter_class("fake") is FakeAdapter


def test_platform_registry_create_instance():
    """平台注册表创建实例。"""
    registry = PlatformRegistry()

    class SimpleAdapter(BaseAdapter):
        async def get_platform_name(self) -> str:
            return "simple"

        async def start(self):
            pass

        async def stop(self):
            pass

        async def handle_message(self, raw):
            return None

        async def send(self, event, text):
            return SendResult(success=True)

    registry.register("simple", SimpleAdapter)
    instance = registry.create_instance("simple")
    assert instance is not None
    assert asyncio.run(instance.get_platform_name()) == "simple"
    # 缓存检查
    assert registry.get_instance("simple") is instance


@pytest.mark.asyncio
async def test_weixin_adapter_mock():
    """微信适配器 mock 模式。"""
    adapter = WeixinAdapter(mock_mode=True)
    await adapter.start()

    # 模拟收到消息
    raw_msg = json.dumps({
        "id": "123",
        "type": "text",
        "content": "你好",
        "from": "user1",
    })
    event = await adapter.handle_message(raw_msg)
    assert event is not None
    assert event.text == "你好"
    assert event.chat_id == "user1"

    # 发送消息
    result = await adapter.send(event, "回复")
    assert result.success

    await adapter.stop()


@pytest.mark.asyncio
async def test_weixin_context_token():
    """微信适配器 context_token 更新机制。"""
    adapter = WeixinAdapter(mock_mode=True)
    await adapter.start()

    # 带 context_token 的消息
    raw_msg = json.dumps({
        "id": "456",
        "type": "text",
        "content": "测试",
        "from": "user2",
        "context_token": "new_token_123",
    })
    await adapter.handle_message(raw_msg)
    assert adapter.get_context_token() == "new_token_123"

    await adapter.stop()