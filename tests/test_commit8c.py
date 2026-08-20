"""Commit 8c 验收测试：CLI /skills 命令。"""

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


def test_skills_list(capsys, fake_agent_factory, monkeypatch):
    """测试 /skills --list 命令输出技能列表。"""
    _fake_prompt(monkeypatch, ["/skills --list", "/quit"])
    cli.run_interactive(provider="local")
    out = capsys.readouterr().out
    assert "ascii-art" in out
    assert "code-review" in out
    assert "Generate ASCII art" in out


def test_skills_show(capsys, fake_agent_factory, monkeypatch):
    """测试 /skills --show ascii-art 显示技能详情。"""
    _fake_prompt(monkeypatch, ["/skills --show ascii-art", "/quit"])
    cli.run_interactive(provider="local")
    out = capsys.readouterr().out
    assert "ASCII Art" in out or "ascii-art" in out.lower()


def test_skills_show_not_found(capsys, fake_agent_factory, monkeypatch):
    """测试 /skills --show 不存在的技能。"""
    _fake_prompt(monkeypatch, ["/skills --show nonexistent", "/quit"])
    cli.run_interactive(provider="local")
    out = capsys.readouterr().out
    assert "不存在" in out


def test_skills_in_help(capsys, fake_agent_factory, monkeypatch):
    """测试 /help 包含 /skills 命令。"""
    _fake_prompt(monkeypatch, ["/help", "/quit"])
    cli.run_interactive(provider="local")
    out = capsys.readouterr().out
    assert "/skills" in out