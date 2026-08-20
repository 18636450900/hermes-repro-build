"""Commit 2 验收测试：状态层——建会话/写消息/读取/用量/搜索。"""

import pytest

from hermes_state import SessionDB


@pytest.fixture()
def db(tmp_path):
    """每个测试一个独立临时库（隔离，不碰真实数据）。"""
    return SessionDB(str(tmp_path / "test.db"))


def test_create_and_list_session(db):
    sid = db.create_session(title="第一次对话")
    sessions = db.list_sessions()
    assert len(sessions) == 1
    assert sessions[0]["id"] == sid
    assert sessions[0]["title"] == "第一次对话"


def test_append_and_get_messages(db):
    sid = db.create_session()
    db.append_message(sid, "user", "你好")
    db.append_message(sid, "assistant", "你好！有什么可以帮你？")
    msgs = db.get_messages(sid)
    assert len(msgs) == 2
    assert msgs[0]["role"] == "user"
    assert msgs[1]["content"] == "你好！有什么可以帮你？"


def test_usage_totals(db):
    sid = db.create_session()
    db.add_usage(sid, 100, 50)
    db.add_usage(sid, 30, 10)
    totals = db.usage_totals()
    assert totals["input_tokens"] == 130
    assert totals["output_tokens"] == 60
    assert totals["api_calls"] == 2


def test_search_messages_english_word(db):
    """英文：unicode61 按空格分词，词级搜索正常工作。"""
    sid = db.create_session()
    db.append_message(sid, "user", "hello world, how are you")
    db.append_message(sid, "assistant", "the weather is nice today")
    hits = db.search_messages("weather", limit=5)
    assert len(hits) == 1
    assert hits[0]["content"] == "the weather is nice today"


def test_search_messages_chinese_whole_token(db):
    """中文：unicode61 把连续中文当一个 token，整句搜索可命中。"""
    sid = db.create_session()
    db.append_message(sid, "user", "今天天气怎么样")
    hits = db.search_messages("今天天气怎么样", limit=5)
    assert len(hits) == 1


def test_search_messages_chinese_subword_weak(db):
    """中文子词弱匹配：'天气' 匹配不到 '今天天气怎么样'（token 是整句）。

    这是重现版的已知限制——生产版用 native/fts5_cjk 中文分词器解决
    （见上级拆解 15_原生与协议_NATIVE_ACP.md）。
    """
    sid = db.create_session()
    db.append_message(sid, "user", "今天天气怎么样")
    assert db.search_messages("天气", limit=5) == []


def test_search_no_result(db):
    assert db.search_messages("不存在的词xyz", limit=5) == []