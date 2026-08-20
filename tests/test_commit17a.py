"""Commit 17a 验收测试：Agent 核心层（速率限制/凭证/记忆/错误分类）。"""

import pytest

from agent.rate_limit_tracker import RateLimitTracker, RateLimitBucket
from agent.credential_pool import CredentialPool
from agent.memory_manager import MemoryManager, LocalMemoryProvider
from agent.error_classifier import classify_api_error, FailoverReason, should_retry
from agent.prompt_cache_boundary import register_stable_prefix, get_cache_plan
from agent.context_engine import ContextEngine


def test_rate_limit_bucket():
    """RateLimitBucket 计算正确。"""
    import time
    bucket = RateLimitBucket(limit=100, remaining=80, reset_at=time.time() + 3600)
    assert bucket.used == 20
    assert bucket.usage_pct == 20.0
    assert not bucket.is_expired


def test_rate_limit_tracker_records():
    """RateLimitTracker 记录响应头。"""
    tracker = RateLimitTracker()
    tracker.record_response("openai", {
        "x-ratelimit-limit-requests": "1000",
        "x-ratelimit-remaining-requests": "999",
        "x-ratelimit-reset-requests": "60",
    })
    usage = tracker.get_usage("openai")
    assert usage["limit"] == 1000
    assert usage["remaining"] == 999


def test_credential_pool_rotates():
    """CredentialPool 轮转选择 key。"""
    pool = CredentialPool("test")
    pool.add_key("key1")
    pool.add_key("key2")
    pool.add_key("key3")

    # 连续调用应返回不同 key
    keys = [pool.get_key() for _ in range(6)]
    assert len(set(keys)) >= 2  # 至少轮换两个


def test_credential_pool_blocks_failed():
    """CredentialPool 屏蔽高频失败的 key。"""
    pool = CredentialPool("test")
    pool.add_key("good")
    pool.add_key("bad")

    # 让 bad key 失败 4 次
    for _ in range(4):
        pool.record_failure("bad")

    # 之后应只返回 good
    assert pool.get_key() == "good"


def test_memory_manager_sync_and_prefetch():
    """MemoryManager 同步和预取。"""
    mgr = MemoryManager()
    mgr.add_provider(LocalMemoryProvider())

    # 同步
    mgr.sync("用户问: 什么是 Python?", "助手答: Python 是编程语言")

    # 预取
    results = mgr.prefetch("Python 教程")
    assert len(results) >= 1
    assert "Python" in results[0]["user"]


def test_error_classifier_429():
    """429 状态码分类为 RATE_LIMIT。"""
    assert classify_api_error(429) == FailoverReason.RATE_LIMIT
    assert classify_api_error(500) == FailoverReason.SERVER_ERROR
    assert classify_api_error(200) == FailoverReason.NONE


def test_should_retry():
    """重试决策正确。"""
    assert should_retry(FailoverReason.RATE_LIMIT, max_retries=3)
    assert not should_retry(FailoverReason.CONTEXT_TOO_LARGE)


def test_prompt_cache_boundary():
    """缓存边界注册和查找。"""
    register_stable_prefix("system_prompt_prefix_12345")
    messages = [{"role": "system", "content": "system_prompt_prefix_12345..."}]
    plan = get_cache_plan(messages)
    assert plan["messages"][0].get("cache_control") is not None


def test_context_engine_compress_threshold():
    """ContextEngine 压缩阈值判断。"""
    engine = ContextEngine(context_limit=1000)
    # 模拟大量消息
    big_messages = [{"role": "user", "content": "x" * 500} for _ in range(10)]
    engine.update_usage(big_messages)
    assert engine.should_compress
    assert engine.automatic_compaction_status_message() is not None