"""Commit 7b 验收测试：交互式 CLI（prompt 序列模拟）+ 引擎 switch_model。"""

import pytest

import cli


@pytest.fixture()
def fake_agent_factory(monkeypatch):
    """把 cli 里的 AIAgent 换成记录型假实现。"""
    import run_agent as ra

    calls = {"conversations": [], "switches": [], "resets": 0, "kwargs": None}

    class FakeAgent:
        def __init__(self, **kw):
            calls["kwargs"] = kw

        def run_conversation(self, text):
            calls["conversations"].append(text)
            return {"final_response": f"回复:{text}", "tool_calls": []}

        def switch_model(self, model, provider):
            calls["switches"].append((model, provider))

        def reset_session_state(self):
            calls["resets"] += 1

    monkeypatch.setattr(ra, "AIAgent", FakeAgent)
    return calls


def _fake_prompt(monkeypatch, inputs):
    """按序列返回输入；耗尽后抛 EOFError 结束循环。"""
    it = iter(inputs)

    def _p(*a, **kw):
        try:
            return next(it)
        except StopIteration:
            raise EOFError

    monkeypatch.setattr(cli, "prompt", _p)


def test_conversation_and_quit(monkeypatch, capsys, fake_agent_factory):
    _fake_prompt(monkeypatch, ["你好", "/quit"])
    assert cli.run_interactive(provider="local") == 0
    out = capsys.readouterr().out
    assert "回复:你好" in out
    assert "再见" in out
    assert fake_agent_factory["conversations"] == ["你好"]


def test_new_and_model_commands(monkeypatch, capsys, fake_agent_factory):
    _fake_prompt(monkeypatch, ["/new", "/model openrouter:gpt-4o", "/quit"])
    cli.run_interactive(provider="local")
    out = capsys.readouterr().out
    assert "已开启新会话" in out
    assert "已切换" in out
    assert fake_agent_factory["resets"] == 1
    assert fake_agent_factory["switches"] == [("gpt-4o", "openrouter")]


def test_unknown_slash_and_help(monkeypatch, capsys, fake_agent_factory):
    _fake_prompt(monkeypatch, ["/nope", "/help", "/quit"])
    cli.run_interactive(provider="local")
    out = capsys.readouterr().out
    assert "未知命令" in out
    assert "可用命令" in out


def test_switch_model_updates_transport(tmp_path):
    """引擎 switch_model：传输被替换为新模型/提供商。"""
    from run_agent import AIAgent

    agent = AIAgent(provider="local", model="m1", base_url="https://mock/v1",
                    db_path=str(tmp_path / "t.db"))
    agent.transport.api_key = "k"  # 模拟已有密钥
    agent.switch_model("gpt-4o", "openai")
    assert agent.provider == "openai"
    assert agent.model == "gpt-4o"
    assert agent.transport.model == "gpt-4o"


def test_switch_model_unknown_provider_raises(tmp_path):
    from run_agent import AIAgent

    agent = AIAgent(provider="local", model="m", base_url="https://mock/v1",
                    db_path=str(tmp_path / "t.db"))
    with pytest.raises(ValueError, match="未知提供商"):
        agent.switch_model("x", "不存在")