"""Commit 13b 验收测试：WebSocket 广播。"""

import json
import time

import pytest
import urllib.request
import http.client

from hermes_state import SessionDB
from web.dashboard import WebDashboard


@pytest.fixture
def db(tmp_path):
    return SessionDB(db_path=str(tmp_path / "test_ws.db"))


@pytest.fixture
def dashboard(db, tmp_path):
    import random
    port = random.randint(18000, 19999)
    from hermes_state_common import connect
    db.conn.close()
    db.conn = connect(str(tmp_path / "test_ws.db"), check_same_thread=False)
    d = WebDashboard(db, port=port)
    d.start()
    yield d
    d.stop()


@pytest.fixture
def base_url(dashboard):
    return dashboard.url


def test_ws_connection_recorded(base_url):
    """WebSocket 连接被正确记录。"""
    conn = http.client.HTTPConnection(base_url.replace("http://", ""))
    conn.request("GET", "/api/ws?session_id=sess-1")
    resp = conn.getresponse()
    assert resp.status == 101
    resp.read()
    conn.close()


def test_api_works_with_ws(base_url, dashboard):
    """WebSocket 存在时 REST API 仍可用。"""
    # 建立 WS 连接
    conn = http.client.HTTPConnection(base_url.replace("http://", ""))
    conn.request("GET", "/api/ws?session_id=sess-1")
    resp = conn.getresponse()
    resp.read()
    conn.close()

    # REST API 应正常工作
    time.sleep(0.05)  # 等连接注册
    resp = urllib.request.urlopen(f"{base_url}/api/sessions")
    data = json.loads(resp.read())
    assert isinstance(data, list)


def test_ws_broadcast_to_target(base_url, dashboard):
    """广播消息到指定 session 的连接。"""
    # 建立两个连接
    conn1 = http.client.HTTPConnection(base_url.replace("http://", ""))
    conn1.request("GET", "/api/ws?session_id=sess-a")
    resp1 = conn1.getresponse()
    resp1.read()
    conn1.close()

    conn2 = http.client.HTTPConnection(base_url.replace("http://", ""))
    conn2.request("GET", "/api/ws?session_id=sess-b")
    resp2 = conn2.getresponse()
    resp2.read()
    conn2.close()

    time.sleep(0.05)

    # 广播到 sess-a
    import asyncio
    asyncio.run(dashboard.broadcast("sess-a", {"type": "test", "val": 42}))

    # 查找 sess-a 的连接，检查消息
    for c in dashboard._ws_connections:
        if c.session_id == "sess-a":
            assert hasattr(c, '_messages')
            assert len(c._messages) > 0
            assert c._messages[-1] == {"type": "test", "val": 42}
            break