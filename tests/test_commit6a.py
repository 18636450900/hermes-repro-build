"""Commit 6a 验收测试：工具注册中心。"""

import pytest

from tools.registry import ToolEntry, get_tool, get_tool_to_toolset_map, list_tools, register


@pytest.fixture(autouse=True)
def clean_registry():
    """每个测试前清空注册表（隔离）。"""
    import tools.registry as reg

    reg._registry.clear()
    yield
    reg._registry.clear()


def test_register_and_get():
    register("echo", toolset="safe", handler=lambda a: a, description="回显")
    t = get_tool("echo")
    assert t is not None
    assert t.toolset == "safe"
    assert t.description == "回显"


def test_register_overrides():
    register("echo", description="v1")
    register("echo", description="v2")
    assert get_tool("echo").description == "v2"


def test_list_tools_by_toolset():
    register("a", toolset="safe")
    register("b", toolset="web")
    register("c", toolset="safe")
    assert [t.name for t in list_tools("safe")] == ["a", "c"]
    assert [t.name for t in list_tools()] == ["a", "b", "c"]


def test_toolset_map():
    register("a", toolset="safe")
    register("b", toolset="web")
    assert get_tool_to_toolset_map() == {"a": "safe", "b": "web"}


def test_missing_tool_returns_none():
    assert get_tool("不存在的工具") is None


def test_to_openai_tool_format():
    register(
        "get_weather",
        schema={"type": "object", "properties": {"city": {"type": "string"}}},
        description="查天气",
    )
    ot = get_tool("get_weather").to_openai_tool()
    assert ot["type"] == "function"
    assert ot["function"]["name"] == "get_weather"
    assert ot["function"]["parameters"]["properties"]["city"]["type"] == "string"


def test_handler_invocation():
    register("add", handler=lambda args: args["a"] + args["b"])
    assert get_tool("add").handler({"a": 1, "b": 2}) == 3