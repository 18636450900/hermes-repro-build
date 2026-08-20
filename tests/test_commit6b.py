"""Commit 6b 验收测试：工具集解析 + 编排层过滤/分发。"""

import pytest

import model_tools
import tools.registry as reg
from toolsets import TOOLSETS, get_all_toolsets, resolve_toolset


@pytest.fixture(autouse=True)
def fresh_registry():
    """隔离注册表；6b 测试自注册固定工具集。"""
    reg._registry.clear()
    TOOLSETS["safe"]["tools"] = ["echo", "get_weather"]
    TOOLSETS["web"]["tools"] = ["fetch_url"]
    yield
    reg._registry.clear()


def _seed_tools():
    reg.register("echo", toolset="safe", handler=lambda a: a.get("text", ""))
    reg.register("get_weather", toolset="safe", handler=lambda a: "晴")
    reg.register("fetch_url", toolset="web", handler=lambda a: "<html>")
    reg.register("run_python", toolset="debugging", handler=lambda a: "ok")


def test_resolve_toolset_flat():
    assert resolve_toolset("safe") == ["echo", "get_weather"]


def test_resolve_toolset_with_include():
    # web 内含 safe（include 递归展开）
    assert set(resolve_toolset("web")) == {"echo", "get_weather", "fetch_url"}


def test_resolve_toolset_cyclic_include_safe():
    """循环 include 不无限递归（防 A→B→A 死循环）。"""
    TOOLSETS["loop_a"] = {"tools": [], "include": ["loop_b"]}
    TOOLSETS["loop_b"] = {"tools": [], "include": ["loop_a"]}
    assert resolve_toolset("loop_a") == []


def test_get_all_toolsets():
    assert set(get_all_toolsets()) >= {"safe", "web", "debugging"}


def test_get_tool_definitions_filters_by_toolset():
    _seed_tools()
    defs = model_tools.get_tool_definitions(enabled_toolsets=["safe"])
    names = {d["function"]["name"] for d in defs}
    assert names == {"echo", "get_weather"}  # web/debugging 的工具被过滤


def test_get_tool_definitions_none_returns_all():
    _seed_tools()
    assert len(model_tools.get_tool_definitions()) == 4


def test_dispatch_calls_handler():
    _seed_tools()
    assert model_tools.dispatch("echo", {"text": "hi"}) == "hi"


def test_dispatch_unregistered_placeholder():
    assert "未注册" in model_tools.dispatch("nope", {})


def test_dispatch_handler_exception_reported():
    def boom(a):
        raise RuntimeError("挂了")

    reg.register("boom", handler=boom)
    assert "执行失败" in model_tools.dispatch("boom", {})