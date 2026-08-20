"""Commit 15a 验收测试：ACP（Agent Communication Protocol）协议解析。"""

import pytest

from acp.protocol import ACPMessage, parse_acp_message, build_acp_response


def test_acp_message_dataclass():
    """ACPMessage 数据类字段完整。"""
    msg = ACPMessage(
        id="test-1",
        type="request",
        payload={"action": "chat", "message": "hello"},
    )
    assert msg.id == "test-1"
    assert msg.type == "request"
    assert msg.payload["action"] == "chat"


def test_parse_valid_message():
    """解析有效消息成功。"""
    raw = '{"id":"1","type":"request","payload":{"action":"status"}}'
    msg = parse_acp_message(raw)
    assert msg is not None
    assert msg.action == "status"


def test_parse_invalid_json():
    """无效 JSON 返回 None。"""
    assert parse_acp_message("not json") is None


def test_build_response():
    """构建响应消息正确。"""
    resp = build_acp_response(request_id="1", result={"ok": True})
    assert resp.id == "1"
    assert resp.type == "response"
    assert resp.result == {"ok": True}


def test_build_error_response():
    """构建错误响应正确。"""
    resp = build_acp_response(request_id="2", error="fail")
    assert resp.type == "error"
    assert resp.error == "fail"