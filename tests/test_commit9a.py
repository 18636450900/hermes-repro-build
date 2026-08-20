"""Commit 9a 验收测试：平台适配器 ABC。"""

import pytest

from gateway.platforms.base import BaseAdapter


def test_base_adapter_is_abstract():
    """BaseAdapter 是抽象基类，不能直接实例化。"""
    with pytest.raises(TypeError):
        BaseAdapter()


def test_concrete_adapter_must_implement_methods():
    """具体子类必须实现所有抽象方法。"""
    with pytest.raises(TypeError):

        class IncompleteAdapter(BaseAdapter):
            pass

        IncompleteAdapter()


def test_complete_adapter():
    """完整实现的适配器可以实例化。"""
    class TestAdapter(BaseAdapter):
        async def start(self):
            pass

        async def stop(self):
            pass

        async def get_platform_name(self):
            return "test"

        async def handle_message(self, message):
            return "response"

    adapter = TestAdapter()
    assert adapter is not None