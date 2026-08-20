"""Commit 5b 验收测试：引擎工具调用循环——执行→回填→再请求。"""

from typing import Any, Dict, List, Optional

import pytest

from run_agent import AIAgent


class FakeTransport:
    """按预设序列返回补全结果的假传输（不联网）。

    为什么用假传输而非 httpx Mock：需要「第一轮返回工具调用、第二轮返回
    纯文本」的序列行为，FakeTransport 直接返回 dict 更清晰。
    """

    def __init__(self, responses: List[Dict[str, Any]]):
        self.responses = list(responses)
        self.calls: List[Dict[str, Any]] = []  # 记录每次收到的 messages（断言用）

    def complete(self, messages, tools=None):
        self.calls.append({"messages": list(messages), "tools": tools})
        return self.responses.pop(0)


def _make_agent(tmp_path, transport, tool_registry=None):
    a = AIAgent(
        provider="local",
        model="local-model",
        api_key=None,
        base_url="https://mock/v1",
        db_path=str(tmp_path / "test.db"),
    )
    a.transport = transport
    if tool_registry is not None:
        a.tool_registry = tool_registry
    return a


def _tool_call_event(name="get_weather", args=None):
    return {
        "text": "",
        "tool_calls": [{"type": "tool_call", "id": "call_1", "name": name, "arguments": args or {}}],
        "usage": {"input_tokens": 10, "output_tokens": 5},
    }


def _text_event(text="最终答案：晴，25°C"):
    return {"text": text, "tool_calls": [], "usage": {"input_tokens": 10, "output_tokens": 5}}


def test_tool_loop_executes_and_continues(tmp_path):
    """工具调用→执行→回填→第二轮无工具→结束。"""
    transport = FakeTransport([_tool_call_event(), _text_event("答案：晴")])
    agent = _make_agent(
        tmp_path,
        transport,
        tool_registry={"get_weather": lambda args: f"晴，{args.get('city', '')} 25°C"},
    )
    result = agent.run_conversation("北京天气？")

    assert result["iterations"] == 2
    assert len(result["tool_calls"]) == 1
    assert result["tool_calls"][0]["name"] == "get_weather"
    assert result["final_response"] == "答案：晴"
    assert result.get("truncated") is None

    # 第二轮请求的消息里必须包含 tool 结果（回填验证）
    second_call = transport.calls[1]["messages"]
    tool_msgs = [m for m in second_call if m["role"] == "tool"]
    assert len(tool_msgs) == 1
    assert "晴" in tool_msgs[0]["content"]
    assert tool_msgs[0]["tool_call_id"] == "call_1"


def test_tool_results_persisted(tmp_path):
    """工具结果以 role=tool 落库（会话可重建）。"""
    transport = FakeTransport([_tool_call_event(), _text_event()])
    agent = _make_agent(tmp_path, transport, tool_registry={"get_weather": lambda a: "晴"})
    agent.run_conversation("天气")

    roles = [m["role"] for m in agent.db.get_messages(agent.session_id)]
    assert roles == ["user", "assistant", "tool", "assistant"]
    tool_msg = [m for m in agent.db.get_messages(agent.session_id) if m["role"] == "tool"][0]
    assert tool_msg["tool_name"] == "get_weather"


def test_unregistered_tool_returns_placeholder(tmp_path):
    """未注册工具不中断对话，回填占位结果。"""
    transport = FakeTransport([_tool_call_event("unknown_tool"), _text_event("继续吧")])
    agent = _make_agent(tmp_path, transport)  # 不注入 registry
    result = agent.run_conversation("做点事")

    assert result["final_response"] == "继续吧"
    second_call = transport.calls[1]["messages"]
    tool_msgs = [m for m in second_call if m["role"] == "tool"]
    assert "未注册" in tool_msgs[0]["content"]


def test_max_iterations_truncates(tmp_path):
    """模型永远要工具 → max_iterations 截断，不抛错。"""
    transport = FakeTransport([_tool_call_event()] * 5)  # 永远工具调用
    agent = _make_agent(tmp_path, transport, tool_registry={"get_weather": lambda a: "晴"})
    agent.max_iterations = 3
    result = agent.run_conversation("一直查")

    assert result["truncated"] is True
    assert result["iterations"] == 3


def test_tool_exception_reported_back(tmp_path):
    """工具抛异常 → 回填错误信息而非中断对话。"""
    def boom(args):
        raise RuntimeError("服务挂了")

    transport = FakeTransport([_tool_call_event(), _text_event()])
    agent = _make_agent(tmp_path, transport, tool_registry={"get_weather": boom})
    result = agent.run_conversation("查天气")

    assert result["iterations"] == 2
    second_call = transport.calls[1]["messages"]
    tool_msgs = [m for m in second_call if m["role"] == "tool"]
    assert "执行失败" in tool_msgs[0]["content"]