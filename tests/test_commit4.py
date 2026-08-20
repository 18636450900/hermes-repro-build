"""Commit 4 验收测试：传输层——抽象契约 + OpenAI 兼容实现（httpx MockTransport, 不联网）。"""

import json

import httpx
import pytest

from agent.transports.base import ProviderTransport
from agent.transports.chat_completions import ChatCompletionsTransport

# 一段 SSE 流样本（OpenAI 流式格式）：两句文本 + 一个工具调用分片
def _sse_payload() -> str:
    chunks = [
        {"choices": [{"delta": {"content": "你好，"}}]},
        {"choices": [{"delta": {"content": "今天天气不错。"}}]},
        {
            "choices": [
                {
                    "delta": {
                        "tool_calls": [
                            {"index": 0, "id": "call_1", "function": {"name": "get_weather", "arguments": "{\"city\":\"北"}}
                        ]
                    }
                }
            ]
        },
        {
            "choices": [
                {
                    "delta": {
                        "tool_calls": [
                            {"index": 0, "function": {"arguments": "京\"}"}}
                        ]
                    }
                }
            ]
        },
    ]
    lines = "".join(f"data: {json.dumps(c)}\n\n" for c in chunks)
    return lines + "data: [DONE]\n\n"


@pytest.fixture()
def transport():
    return ChatCompletionsTransport(model="gpt-4o", api_key="test-key", base_url="https://mock/v1")


def test_abstract_base_cannot_instantiate():
    with pytest.raises(TypeError):
        ProviderTransport(model="x")  # ABC 带抽象方法，不能直接实例化


def test_stream_text_and_tool_call(transport):
    """流式事件语义：文本增量 + 拼装完成的工具调用 + 用量。"""
    def handler(request: httpx.Request) -> httpx.Response:
        assert "/chat/completions" in str(request.url)
        assert request.headers["Authorization"] == "Bearer test-key"
        return httpx.Response(200, text=_sse_payload())

    transport.client = httpx.Client(transport=httpx.MockTransport(handler))
    events = list(transport.stream_completion([{"role": "user", "content": "hi"}]))
    texts = [e for e in events if e["type"] == "text"]
    calls = [e for e in events if e["type"] == "tool_call"]

    assert "".join(e["delta"] for e in texts) == "你好，今天天气不错。"
    assert len(calls) == 1
    assert calls[0]["name"] == "get_weather"
    assert calls[0]["arguments"] == {"city": "北京"}  # 分片 JSON 被正确拼装解析


def test_complete_aggregates(transport):
    """非流式 complete()：聚合文本、工具调用与用量。"""
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text=_sse_payload())

    transport.client = httpx.Client(transport=httpx.MockTransport(handler))
    result = transport.complete([{"role": "user", "content": "hi"}])
    assert result["text"] == "你好，今天天气不错。"
    assert result["tool_calls"][0]["name"] == "get_weather"


def test_no_tools_payload(transport):
    """不带 tools 时请求体不携带 tools 字段。"""
    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        return httpx.Response(200, text="data: [DONE]\n\n")

    transport.client = httpx.Client(transport=httpx.MockTransport(handler))
    list(transport.stream_completion([{"role": "user", "content": "hi"}]))
    assert "tools" not in captured["body"]
    assert captured["body"]["stream"] is True