"""Commit 14a 验收测试：桌面 JSON-RPC 后端。"""

import pytest
import json

from desktop.backend import JsonRpcDispatcher, DesktopBackend


def test_jsonrpc_dispatch_registered_method():
    """分注册方法正常调用。"""
    dispatcher = JsonRpcDispatcher()
    dispatcher.register("echo", lambda x: f"echo:{x}")

    response = dispatcher.dispatch({"jsonrpc": "2.0", "method": "echo", "params": {"x": "hello"}, "id": 1})
    assert response == {"jsonrpc": "2.0", "result": "echo:hello", "id": 1}


def test_jsonrpc_dispatch_not_found():
    """未注册方法返回 -32601。"""
    dispatcher = JsonRpcDispatcher()
    response = dispatcher.dispatch({"jsonrpc": "2.0", "method": "missing", "id": 2})
    assert response["error"]["code"] == -32601


def test_jsonrpc_batch_request():
    """批量请求（id=None 时省略 id 字段）。"""
    dispatcher = JsonRpcDispatcher()
    dispatcher.register("ping", lambda: "pong")
    response = dispatcher.dispatch({"jsonrpc": "2.0", "method": "ping"})
    assert "id" not in response
    assert response["result"] == "pong"


def test_desktop_backend_chat():
    """桌面后端 chat 方法返回响应。"""
    rpc = JsonRpcDispatcher()
    backend = DesktopBackend(rpc)
    result = json.loads(backend.handle_message(
        json.dumps({"jsonrpc": "2.0", "method": "chat", "params": {"message": "hi", "session_id": "s1"}, "id": 1})
    ))
    assert result["result"]["response"] == "[Desktop] Received: hi"
    assert result["result"]["session_id"] == "s1"


def test_desktop_backend_session_new():
    """桌面后端 session.new 方法返回新会话。"""
    rpc = JsonRpcDispatcher()
    backend = DesktopBackend(rpc)
    result = json.loads(backend.handle_message(
        json.dumps({"jsonrpc": "2.0", "method": "session.new", "params": {"title": "Test Chat"}, "id": 2})
    ))
    assert result["result"]["title"] == "Test Chat"
    assert result["result"]["id"] == "mock-session-id"


def test_desktop_backend_invalid_json():
    """无效 JSON 返回 parse error。"""
    rpc = JsonRpcDispatcher()
    backend = DesktopBackend(rpc)
    result = json.loads(backend.handle_message("not json"))
    assert result["error"]["code"] == -32700