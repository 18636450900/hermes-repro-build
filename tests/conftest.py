"""测试共享 fixtures（重现版 16a：conftest）。

中文学习注释：
pytest 自动发现 conftest.py，其中的 fixtures 对所有测试文件可用。
关键设计：_isolate_hermes_home 确保每个测试有独立的 HERMES_HOME。
"""

import os
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest


@pytest.fixture(autouse=True)
def _isolate_hermes_home(tmp_path, monkeypatch):
    """自动隔离 HERMES_HOME：每个测试用独立临时目录。

    为什么：测试不能写 ~/.hermes/（会污染用户配置 + CI 环境问题）。
    生产版也用此模式：test 目录外有单独的 .hermes-test-home。
    """
    home = tmp_path / ".hermes"
    home.mkdir()
    monkeypatch.setenv("HERMES_HOME", str(home))
    # 同时 mock Path.home() 让 get_hermes_home() 也指向这里
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    return home


@pytest.fixture
def fake_agent_factory(monkeypatch):
    """工厂 fixture：返回一个 fake AIAgent 构造器。

    为什么用工厂而非直接返回 agent：不同测试需要不同返回值的 agent，
    工厂可以让每个测试定制 behavior。
    """
    from run_agent import AIAgent

    def _factory(return_value: str = "好的，我来回复你", **kwargs):
        agent = MagicMock(spec=AIAgent)
        agent.run_conversation.return_value = {
            "final_response": return_value,
            "messages": [],
        }
        agent.session_id = "test-session"
        return agent

    return _factory