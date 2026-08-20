"""Commit 9c 验收测试：网关 runner。"""

import asyncio
import pytest

from gateway.platforms.base import BaseAdapter
from gateway.runner import GatewayRunner


class FakeAdapter(BaseAdapter):
    """假适配器用于测试。"""

    def __init__(self, name: str = "test"):
        self._name = name
        self._running = False

    async def start(self) -> None:
        self._running = True

    async def stop(self) -> None:
        self._running = False

    async def get_platform_name(self) -> str:
        return self._name

    async def handle_message(self, message):
        return f"response from {self._name}"


@pytest.fixture
def runner(tmp_path):
    """创建网关 runner（使用 mock 适配器）。"""
    return GatewayRunner(
        adapters=[FakeAdapter("adapter1"), FakeAdapter("adapter2")],
        db_path=str(tmp_path / "db.sqlite"),
    )


@pytest.mark.asyncio
async def test_start_stops(runner):
    """start/stop 正常工作。"""
    await runner.start()
    assert runner._running is True
    await runner.stop()
    assert runner._running is False


@pytest.mark.asyncio
async def test_run_during_runtime(runner):
    """run() 持续运行直到 stop()。"""
    loop = asyncio.get_event_loop()
    task = loop.create_task(runner.run())
    await asyncio.sleep(0.1)
    assert runner._running is True
    await runner.stop()
    await asyncio.sleep(0.1)
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass


def test_handle_message_routing(runner):
    """handle_platform_message 路由到对应适配器。"""
    adapter = FakeAdapter("telegram")
    message = {"text": "Hello"}
    result = runner.handle_platform_message(adapter, message)
    assert "telegram" in result.lower()


def test_handle_message_ignored_when_stopped(runner):
    """未启动时不处理消息。"""
    adapter = FakeAdapter("telegram")
    message = {"text": "Hello"}
    result = runner.handle_platform_message(adapter, message)
    assert result is None