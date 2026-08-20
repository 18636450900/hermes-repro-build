"""Commit 7a 验收测试：CLI 命令树（version/model/config/chat）。"""

import pytest

from hermes_cli.main import main


def test_version(capsys):
    assert main(["version"]) == 0
    assert "hermes" in capsys.readouterr().out


def test_list_tools(capsys):
    assert main(["list-tools"]) == 0
    out = capsys.readouterr().out
    assert "ask_user" in out and "read_file" in out


def test_model_list(capsys):
    assert main(["model", "--list"]) == 0
    out = capsys.readouterr().out
    assert "openai" in out and "openrouter" in out


def test_config(capsys):
    assert main(["config"]) == 0
    assert "state_db" in capsys.readouterr().out


def test_chat_runs_with_mock_transport(monkeypatch, capsys, tmp_path):
    """chat 子命令：monkeypatch AIAgent 为假实现，断言输出。"""
    import run_agent as ra

    class FakeAgent:
        def __init__(self, **kw):
            pass

        def run_conversation(self, q):
            return {"final_response": f"回答:{q}", "tool_calls": []}

    monkeypatch.setattr(ra, "AIAgent", FakeAgent)
    assert main(["chat", "你好", "--provider", "local"]) == 0
    assert "回答:你好" in capsys.readouterr().out


def test_unknown_command_returns_2(capsys):
    with pytest.raises(SystemExit):
        main(["不存在的命令"])