"""Commit 18a 验收测试：TUI Gateway + ACP Adapter。"""

import json
import pytest

from tui_gateway.transport import StdioTransport, JsonRpcGatewayClient
from tui_gateway.methods import TuiGatewayMethods
from acp_adapter.core import AcpServer, AcpSession, AcpToolRegistry


def test_stdio_transport_send_receive():
    """StdioTransport 发送接收消息。"""
    import queue
    input_q = queue.Queue()
    output_q = queue.Queue()

    transport = StdioTransport(input_queue=input_q, output_queue=output_q)
    transport.send({"jsonrpc": "2.0", "method": "test"})

    resp = output_q.get(timeout=1)
    assert resp["method"] == "test"


def test_json_rpc_client_request():
    """JSON-RPC 客户端发送请求。"""
    import queue
    input_q = queue.Queue()
    output_q = queue.Queue()

    transport = StdioTransport(input_queue=input_q, output_queue=output_q)
    client = JsonRpcGatewayClient(transport)

    # 模拟收到响应
    input_q.put({"jsonrpc": "2.0", "id": 1, "result": "ok"})

    result = client.request("test_method", {"x": 1}, timeout=1)
    assert result == "ok"


def test_tui_methods_session():
    """TUI Gateway 会话管理方法。"""
    methods = TuiGatewayMethods()

    # 创建会话
    session = methods.session_new("Test Chat")
    assert "id" in session
    assert session["title"] == "Test Chat"

    # 列出会话
    sessions = methods.session_list()
    assert len(sessions) >= 1

    # 恢复会话
    resumed = methods.session_resume(session["id"])
    assert resumed is not None
    assert resumed["title"] == "Test Chat"


def test_tui_methods_prompt():
    """TUI Gateway 提示提交方法。"""
    methods = TuiGatewayMethods()
    session = methods.session_new()

    event = methods.prompt_submit(session["id"], "Hello")
    assert event["type"] == "message.delta"
    assert event["content"] == "Hello"


def test_tui_methods_approval():
    """TUI Gateway 审批方法。"""
    methods = TuiGatewayMethods()

    req = methods.approval_request("terminal", {"command": "ls"})
    assert req["type"] == "approval.request"
    assert "approval_id" in req

    resp = methods.approval_respond(req["approval_id"], True)
    assert resp["approved"] is True


def test_acp_session():
    """ACP 会话管理。"""
    session = AcpSession("test-session", "client-1")
    session.add_message("user", "Hi")
    session.add_message("assistant", "Hello")

    ctx = session.get_context()
    assert ctx["message_count"] == 2
    assert ctx["last_role"] == "assistant"


def test_acp_tool_registry():
    """ACP 工具注册与调用。"""
    registry = AcpToolRegistry()

    def echo_tool(x: str) -> str:
        return f"echo: {x}"

    registry.register("echo", {"type": "string"}, handler=echo_tool)
    tools = registry.list_tools()
    assert len(tools) == 1
    assert tools[0]["name"] == "echo"

    result = registry.call_tool("echo", {"x": "hello"})
    assert result == "echo: hello"


def test_acp_server():
    """ACP 服务器完整流程。"""
    server = AcpServer()

    # 创建会话
    session = server.create_session("vscode")
    assert session.id.startswith("acp-")

    # 注册工具
    def calc_tool(a: int, b: int, op: str = "+") -> int:
        if op == "+": return a + b
        if op == "-": return a - b
        return 0

    server.register_tool("calc",
                         {"type": "object", "properties": {"a": {"type": "number"}}},
                         handler=calc_tool)

    # 调用工具
    result = server.handle_tool_call(session.id, "calc", {"a": 1, "b": 2, "op": "+"})
    assert result["success"]
    assert result["result"] == 3