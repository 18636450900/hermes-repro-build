"""Commit 13a 验收测试：Web 仪表盘 REST API。"""

import json
import pytest
import urllib.request
from unittest.mock import MagicMock

from hermes_state import SessionDB
from web.dashboard import WebDashboard


@pytest.fixture
def db(tmp_path):
    """创建临时 SessionDB。"""
    return SessionDB(db_path=tmp_path / "test.db")


@pytest.fixture
def dashboard(db, tmp_path):
    """启动 Web 仪表盘（随机端口），DB 允许跨线程。"""
    import random
    port = random.randint(18000, 19999)
    # 重新创建允许跨线程的 DB
    from hermes_state_common import connect
    db.conn.close()
    db.conn = connect(str(tmp_path / "test.db"), check_same_thread=False)
    d = WebDashboard(db, port=port)
    d.start()
    yield d
    d.stop()


@pytest.fixture
def base_url(dashboard):
    return dashboard.url


def test_api_list_sessions_empty(base_url):
    """空数据库中 sessions 列表为空。"""
    resp = urllib.request.urlopen(f"{base_url}/api/sessions")
    data = json.loads(resp.read())
    assert data == []


def test_api_create_session(base_url):
    """创建会话返回新会话信息。"""
    body = json.dumps({"title": "测试会话"}).encode("utf-8")
    req = urllib.request.Request(
        f"{base_url}/api/sessions",
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    resp = urllib.request.urlopen(req)
    assert resp.status == 201
    data = json.loads(resp.read())
    assert data["title"] == "测试会话"
    assert "id" in data


def test_api_get_session_not_found(base_url):
    """获取不存在的会话返回 404（urllib 会抛 HTTPError）。"""
    with pytest.raises(urllib.error.HTTPError) as exc_info:
        urllib.request.urlopen(f"{base_url}/api/sessions/nonexistent")
    assert exc_info.value.code == 404


def test_api_list_sessions_after_create(base_url, db):
    """创建会话后可在列表中看到。"""
    # 创建
    body = json.dumps({"title": "可见会话"}).encode("utf-8")
    req = urllib.request.Request(
        f"{base_url}/api/sessions",
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    urllib.request.urlopen(req)

    # 列表
    resp = urllib.request.urlopen(f"{base_url}/api/sessions")
    data = json.loads(resp.read())
    titles = [s["title"] for s in data]
    assert "可见会话" in titles


def test_api_health_check(base_url):
    """健康检查端点返回 200。"""
    resp = urllib.request.urlopen(f"{base_url}/health")
    assert resp.status == 200
    data = json.loads(resp.read())
    assert data["status"] == "ok"