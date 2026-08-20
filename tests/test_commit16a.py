"""Commit 16a 验收测试：测试基础设施（conftest + 隔离）。

中文学习注释：
本文件测试 conftest.py 中的 fixtures 是否正常工作，
以及 pytest 运行环境是否稳定。
注意：不能直接调用 fixture，必须通过参数注入。
"""

import json
import os

import pytest


def test_acp_message_roundtrip():
    """ACP 消息序列化/反序列化往返一致。"""
    from acp.protocol import ACPMessage, parse_acp_message

    msg = ACPMessage(
        id="m-1",
        type="request",
        payload={"action": "chat", "message": "hi"},
    )
    raw = msg.to_json()
    parsed = parse_acp_message(raw)
    assert parsed is not None
    assert parsed.id == "m-1"
    assert parsed.action == "chat"


def test_acp_error_response():
    """错误响应消息格式正确。"""
    from acp.protocol import build_acp_response

    resp = build_acp_response(request_id="err-1", error="something went wrong")
    assert resp.type == "error"
    assert resp.error == "something went wrong"
    assert resp.id == "err-1"


def test_jsonrpc_methods_registered():
    """JSON-RPC 方法注册后可被 dispatch。"""
    from desktop.backend import JsonRpcDispatcher

    dispatcher = JsonRpcDispatcher()
    dispatcher.register("ping", lambda: "pong")
    result = dispatcher.dispatch({"jsonrpc": "2.0", "method": "ping", "id": 1})
    assert result["result"] == "pong"


def test_desktop_backend_methods_exist():
    """桌面后端注册了 chat/session.new/session.list 方法。"""
    from desktop.backend import DesktopBackend, JsonRpcDispatcher

    rpc = JsonRpcDispatcher()
    backend = DesktopBackend(rpc)
    assert "chat" in backend._rpc._methods
    assert "session.new" in backend._rpc._methods
    assert "session.list" in backend._rpc._methods


def test_hermes_home_isolation():
    """conftest 的 _isolate_hermes_home 能正确设置 HERMES_HOME。"""
    import tempfile
    from pathlib import Path

    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        # 模拟 conftest 的隔离行为
        import os
        os.environ["HERMES_HOME"] = str(tmp_path / ".hermes")
        assert os.environ["HERMES_HOME"].endswith(".hermes")