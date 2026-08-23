"""计费用量追踪测试。"""

import pytest
from agent.billing_usage import BillingUsageTracker, BudgetExceededError, get_usage_tracker, reset_usage_tracker


class TestBillingUsageTracker:
    """测试 BillingUsageTracker 类。"""

    def test_record_and_stats(self):
        """记录和统计应正常工作。"""
        tracker = BillingUsageTracker(budget_limit_usd=100.0)
        tracker.record_usage(
            model="gpt-4o",
            provider="openai",
            input_tokens=1000,
            output_tokens=500,
            cost_usd=0.0035,
            duration_ms=500,
        )

        stats = tracker.get_session_stats()
        assert stats["total_calls"] == 1
        assert stats["total_cost_usd"] == 0.0035
        assert stats["total_tokens"] == 1500

    def test_budget_exceeded(self):
        """预算超限应抛出异常。"""
        tracker = BillingUsageTracker(budget_limit_usd=0.01)
        tracker.record_usage(
            model="gpt-4o",
            provider="openai",
            input_tokens=10000,
            output_tokens=5000,
            cost_usd=0.004,
            duration_ms=1000,
        )
        # 第二次调用会使总费用达到 0.008，未超限
        tracker.record_usage(
            model="gpt-4o",
            provider="openai",
            input_tokens=10000,
            output_tokens=5000,
            cost_usd=0.004,
            duration_ms=1000,
        )
        # 第三次调用会使总费用超过 0.01
        with pytest.raises(BudgetExceededError):
            tracker.record_usage(
                model="gpt-4o",
                provider="openai",
                input_tokens=1000,
                output_tokens=500,
                cost_usd=0.002,
                duration_ms=100,
            )

    def test_reset(self):
        """重置应清空记录。"""
        tracker = BillingUsageTracker()
        tracker.record_usage(
            model="gpt-4o",
            provider="openai",
            input_tokens=100,
            output_tokens=50,
            cost_usd=0.00035,
            duration_ms=100,
        )
        tracker.reset()

        stats = tracker.get_session_stats()
        assert stats["total_calls"] == 0
        assert stats["total_cost_usd"] == 0.0

    def test_get_records(self):
        """获取记录应正确。"""
        tracker = BillingUsageTracker()
        tracker.record_usage(
            model="gpt-4o",
            provider="openai",
            input_tokens=100,
            output_tokens=50,
            cost_usd=0.00035,
            duration_ms=100,
        )

        records = tracker.get_records()
        assert len(records) == 1
        assert records[0]["model"] == "gpt-4o"


class TestGlobalFunctions:
    """测试全局函数。"""

    def teardown_method(self, method):
        """每个测试后重置全局状态。"""
        reset_usage_tracker()

    def test_get_singleton(self):
        """应返回单例实例。"""
        tracker1 = get_usage_tracker()
        tracker2 = get_usage_tracker()
        assert tracker1 is tracker2

    def test_reset_clears_singleton(self):
        """重置后应创建新实例。"""
        tracker1 = get_usage_tracker()
        reset_usage_tracker()
        tracker2 = get_usage_tracker()
        assert tracker1 is not tracker2
