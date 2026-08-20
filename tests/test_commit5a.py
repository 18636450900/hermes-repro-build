"""Commit 5a 验收测试：引擎骨架——构造/单轮问答/会话持久化/重置。"""

import pytest

from run_agent import AIAgent


@pytest.fixture()
def agent(tmp_path):
    """用本地提供商（免密钥）+ 注入 mock 传输，不联网。"""
    a = AIAgent(
        provider="local",
        model="local-model",
        api_key=None,
        base_url="https://mock/v1",
        db_path=str(tmp_path / "test.db"),
    )
    return a


def _inject_text_transport(agent, text="你好！我是助手。"):
    """给 agent 注入返回固定文本的 mock client（httpx MockTransport）。"""
    import httpx
    import json

    def handler(request: httpx.Request) -> httpx.Response:
        body = f"data: {json.dumps({'choices': [{'delta': {'content': text}}]})}\n\n"
        body += "data: [DONE]\n\n"
        return httpx.Response(200, text=body)

    agent.transport.client = httpx.Client(transport=httpx.MockTransport(handler))


def test_construct_with_local_provider(agent):
    assert agent.provider == "local"
    assert agent.session_id  # 自动创建了会话
    assert agent.transport.model == "local-model"


def test_unknown_provider_raises(tmp_path):
    with pytest.raises(ValueError, match="未知提供商"):
        AIAgent(provider="nope", db_path=str(tmp_path / "t.db"))


def test_requires_key_provider_without_key_raises(tmp_path):
    """openai 需密钥——不给 key 必须报错（防误用）。"""
    with pytest.raises(ValueError, match="需要 api_key"):
        AIAgent(provider="openai", api_key=None, db_path=str(tmp_path / "t.db"))


def test_chat_returns_final_text(agent):
    _inject_text_transport(agent)
    reply = agent.chat("你好")
    assert reply == "你好！我是助手。"


def test_messages_persisted_to_session(agent):
    _inject_text_transport(agent)
    agent.chat("第一条")
    agent.chat("第二条")
    msgs = agent.db.get_messages(agent.session_id)
    roles = [m["role"] for m in msgs]
    # 2 条 user + 2 条 assistant，交替落库
    assert roles == ["user", "assistant", "user", "assistant"]
    assert msgs[-1]["content"] == "你好！我是助手。"


def test_reset_session_state_clears_messages(agent):
    _inject_text_transport(agent)
    agent.chat("hello")
    assert len(agent.db.get_messages(agent.session_id)) == 2
    agent.reset_session_state()
    assert agent.db.get_messages(agent.session_id) == []