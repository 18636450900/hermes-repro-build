"""Commit 17b 验收测试：工具层（terminal/code_execution/delegate）。"""

import pytest
import json

from tools.terminal_tool import terminal_tool, _is_blocked_command
from tools.code_execution_tool import code_execution_tool
from tools.delegate_tool import delegate_tool, batch_delegate_tool


def test_terminal_tool_simple():
    """终端工具执行简单命令。"""
    result = terminal_tool("echo hello")
    assert result["success"]
    assert "hello" in result["stdout"]


def test_terminal_tool_blocked():
    """危险命令被拦截。"""
    result = terminal_tool("rm -rf /")
    assert not result["success"]
    assert "blocked" in result["error"].lower()


def test_terminal_tool_timeout():
    """超时命令正确处理。"""
    result = terminal_tool("sleep 10", timeout=1)
    assert not result["success"]
    assert "timeout" in result["error"].lower()


def test_code_execution_simple():
    """代码执行工具运行简单脚本。"""
    code = "result({'output': 'ok'})"
    result = code_execution_tool(code)
    assert result["success"]


def test_code_execution_error():
    """代码执行错误返回 trace。"""
    code = "raise ValueError('test error')"
    result = code_execution_tool(code)
    assert not result["success"]
    assert "ValueError" in result.get("traceback", "")


def test_delegate_tool_single():
    """单个子代理委托。"""
    result_json = delegate_tool(goal="测试任务", role="leaf")
    result = json.loads(result_json)
    assert "subagent_id" in result
    assert result["state"] in ("SUCCEEDED", "PENDING")


def test_delegate_tool_batch():
    """批量子代理委托。"""
    tasks = [
        {"goal": "任务1"},
        {"goal": "任务2"},
    ]
    result_json = batch_delegate_tool(tasks)
    results = json.loads(result_json)
    assert len(results) == 2
    assert all("subagent_id" in r for r in results)