"""Commit 5c 验收测试：main() 命令行入口（fire 包装 + 输出捕获）。"""

import io
import sys
from contextlib import redirect_stdout

import pytest

import run_agent


@pytest.fixture(autouse=True)
def _isolate_db(tmp_path, monkeypatch):
    """所有测试用临时库，互不污染。"""
    monkeypatch.setattr(run_agent, "DEFAULT_STATE_DB", str(tmp_path / "cli.db"))


def test_main_runs_query_and_prints_reply(monkeypatch, capsys):
    """main(query=...) → 构造 agent → 打印回复。"""
    captured = {}

    class FakeAgent:
        def __init__(self, **kwargs):
            captured["kwargs"] = kwargs

        def run_conversation(self, q):
            return {"final_response": f"回复:{q}", "tool_calls": []}

    monkeypatch.setattr(run_agent, "AIAgent", FakeAgent)
    run_agent.main(query="你好", provider="local")
    out = capsys.readouterr().out
    assert "回复:你好" in out


def test_main_max_turns_passed_to_agent(monkeypatch):
    """max_turns 应作为 max_iterations 传给 AIAgent（CLI 更保守的语义）。"""
    captured = {}

    class FakeAgent:
        def __init__(self, **kwargs):
            captured["kwargs"] = kwargs

        def run_conversation(self, q):
            return {"final_response": "ok", "tool_calls": []}

    monkeypatch.setattr(run_agent, "AIAgent", FakeAgent)
    run_agent.main(query="hi", provider="local", max_turns=5)
    assert captured["kwargs"]["max_iterations"] == 5


def test_main_no_query_prints_usage(capsys):
    run_agent.main(provider="local")
    out = capsys.readouterr().out
    assert "用法" in out


def test_main_truncated_warns(monkeypatch, capsys):
    class FakeAgent:
        def __init__(self, **kwargs):
            pass

        def run_conversation(self, q):
            return {"final_response": "部分结果", "tool_calls": [], "truncated": True}

    monkeypatch.setattr(run_agent, "AIAgent", FakeAgent)
    run_agent.main(query="x", provider="local")
    assert "截断" in capsys.readouterr().out


def test_fire_importable():
    """fire 已在依赖中，__main__ 块可 import（不实际触发）。"""
    import fire

    assert hasattr(fire, "Fire")