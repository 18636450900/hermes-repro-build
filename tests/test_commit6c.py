"""Commit 6c 验收测试：首批真实工具自注册 + 引擎端到端接入。"""

import importlib

import pytest

import tools  # 触发自注册
import tools.clarify_tool
import tools.file_tools
from run_agent import AIAgent
from tools.registry import get_tool, list_tools


@pytest.fixture(autouse=True)
def re_registered():
    """每测试前重置注册表并重新触发工具注册。

    为什么需要：6a/6b 的清理型 fixture 会清空 _registry，而模块级注册
    只在首次 import 执行一次——不清则后续测试拿到空表（真实踩坑）。
    reload 子模块会重新执行模块级 register()。
    """
    import tools.registry as reg

    reg._registry.clear()
    importlib.reload(tools.clarify_tool)
    importlib.reload(tools.file_tools)
    yield


def test_tools_auto_registered_on_import():
    """import tools 包 → clarify/file 工具自注册完成。"""
    assert get_tool("ask_user") is not None
    assert get_tool("read_file") is not None
    names = {t.name for t in list_tools()}
    assert {"ask_user", "read_file"} <= names


def test_read_file_handles_missing(tmp_path):
    assert "文件不存在" in get_tool("read_file").handler({"path": str(tmp_path / "nope.txt")})


def test_read_file_returns_content(tmp_path):
    f = tmp_path / "hello.txt"
    f.write_text("你好世界", encoding="utf-8")
    result = get_tool("read_file").handler({"path": str(f)})
    assert result == "你好世界"


def test_ask_user_returns_placeholder():
    result = get_tool("ask_user").handler({"question": "要查哪个城市？", "choices": ["北京", "上海"]})
    assert "需用户回答" in result
    assert "北京" in result


# ---- 引擎端到端：真实注册表工具被调用 ----

class FakeTransport:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def complete(self, messages, tools=None):
        self.calls.append(list(messages))
        return self.responses.pop(0)


def _tool_call(name, args):
    return {
        "text": "",
        "tool_calls": [{"type": "tool_call", "id": "c1", "name": name, "arguments": args}],
        "usage": {"input_tokens": 1, "output_tokens": 1},
    }


def test_engine_calls_real_registry_tool(tmp_path):
    """引擎不注入 registry → 走真实注册表（read_file 被真实执行）。"""
    target = tmp_path / "data.txt"
    target.write_text("内容ABC", encoding="utf-8")

    transport = FakeTransport(
        [
            _tool_call("read_file", {"path": str(target)}),
            {"text": "我看到内容ABC了", "tool_calls": [], "usage": {"input_tokens": 1, "output_tokens": 1}},
        ]
    )
    agent = AIAgent(
        provider="local", model="m", base_url="https://mock/v1",
        db_path=str(tmp_path / "db.sqlite"),
    )
    agent.transport = transport  # 不注入 tool_registry → 走编排层

    result = agent.run_conversation("读文件")
    assert result["final_response"] == "我看到内容ABC了"
    # 第二轮请求里必须包含真实工具结果
    tool_msgs = [m for m in transport.calls[1] if m["role"] == "tool"]
    assert "内容ABC" in tool_msgs[0]["content"]