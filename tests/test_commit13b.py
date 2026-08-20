"""Commit 13b 验收测试：WebSocket 广播。"""

import pytest
import urllib.request
import json

from hermes_state import SessionDB
from web.dashboard import WebDashboard


@pytest.fixture
def db(tmp_path):
    return SessionDB(db_path=str(tmp_path / "test_ws.db"))


@pytest.fixture
def dashboard(db, tmp_path):
    """启动 Web 仪表盘（随机端口），DB 允许跨线程。"""
    import random
    port = random.randint(18000, 19999)
    # 重新创建允许跨线程的 DB（同 13a 修复）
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
    import http.client
    conn = http.client.HTTPConnection(base_url.replace("http://", ""))
    conn.request("GET", "/api/ws?session_id=sess-1")
    resp = conn.getresponse()
    # 101 Switching Protocols = 升级成功
    assert resp.status == 101
    resp.read()  # consume body
    conn.close()


def test_ws_broadcast(base_url, dashboard):
    """广播消息到指定 session 的连接。"""
    import asyncio

    # 先建立 WS 连接
    import http.client
    conn = http.client.HTTPConnection(base_url.replace("http://", ""))
    conn.request("GET", "/api/ws?session_id=sess-1")
    resp = conn.getresponse()
    resp.read()
    conn.close()

    # 等连接注册完成
    import time
    time.sleep(0.1)

    # 广播
    async def _broadcast():
        await dashboard.broadcast("sess-1", {"type": "delta", "text": "hello"})

    asyncio.run(_broadcast())

    # 查找连接的 message
    for c in dashboard._ws_connections:
        if c.session_id == "sess-1":
            assert hasattr(c, '_messages')
            assert len(c._messages) > 0
            assert c._messages[-1] == {"type": "delta", "text": "hello"}
            break


def test_api_sessions_after_ws(base_url, dashboard):
    """WS 连接后 REST API 仍正常工作。"""
    resp = urllib.request.urlopen(f"{base_url}/api/sessions")
    data = json.loads(resp.read())
    assert isinstance(data, list)