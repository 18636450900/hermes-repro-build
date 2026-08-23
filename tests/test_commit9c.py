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
    await runner.start()  # 先启动
    loop = asyncio.get_event_loop()
    task = loop.create_task(runner.run())
    await asyncio.sleep(0.1)
    assert runner._running is True, "启动后应保持运行状态"
    await runner.stop()
    await asyncio.sleep(0.1)
    # stop 已设置 _running = False，task 被取消
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass


@pytest.mark.asyncio
async def test_handle_message_routing(runner):
    """handle_platform_message 路由到对应适配器。"""
    await runner.start()  # 先启动
    adapter = FakeAdapter("telegram")
    message = {"text": "Hello"}
    result = await runner.handle_platform_message(adapter, message)
    # 网关会调用 AIAgent，但由于没有 API key，会使用 mock 响应
    assert result is not None


@pytest.mark.asyncio
async def test_handle_message_ignored_when_stopped(runner):
    """未启动时不处理消息。"""
    # runner 默认未启动（_running = False）
    adapter = FakeAdapter("telegram")
    message = {"text": "Hello"}
    result = await runner.handle_platform_message(adapter, message)
    assert result is None