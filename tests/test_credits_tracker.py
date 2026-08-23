"""积分追踪器测试。"""

import pytest
from agent.credits_tracker import CreditsTracker, InsufficientCreditsError, get_credits_tracker, reset_credits_tracker


class TestCreditsTracker:
    """测试 CreditsTracker 类。"""

    def test_add_and_consume(self):
        """充值和消耗应正常工作。"""
        tracker = CreditsTracker(initial_balance=100.0)

        # 充值
        balance = tracker.add_credits(50.0, reason="充值")
        assert balance == 150.0

        # 消耗
        balance = tracker.consume_credits(30.0, reason="API调用")
        assert balance == 120.0

    def test_insufficient_credits(self):
        """积分不足应抛出异常。"""
        tracker = CreditsTracker(initial_balance=10.0)

        with pytest.raises(InsufficientCreditsError):
            tracker.consume_credits(20.0)

    def test_get_balance(self):
        """获取余额应正确。"""
        tracker = CreditsTracker(initial_balance=50.0)
        assert tracker.get_balance() == 50.0

    def test_get_transaction_history(self):
        """交易历史应正确。"""
        tracker = CreditsTracker(initial_balance=100.0)
        tracker.add_credits(50.0)
        tracker.consume_credits(30.0)

        history = tracker.get_transaction_history()
        assert len(history) == 2
        assert history[0]["change"] == 50.0
        assert history[1]["change"] == -30.0

    def test_get_stats(self):
        """统计信息应正确。"""
        tracker = CreditsTracker(initial_balance=100.0)
        tracker.add_credits(50.0)
        tracker.consume_credits(30.0)

        stats = tracker.get_stats()
        assert stats["current_balance"] == 120.0
        assert stats["total_added"] == 50.0
        assert stats["total_consumed"] == 30.0
        assert stats["transaction_count"] == 2

    def test_low_balance_warning(self):
        """低余额初始化时应记录警告。"""
        # 这是一个 warning 测试，不抛出异常
        tracker = CreditsTracker(initial_balance=5.0, low_balance_threshold=10.0)
        assert tracker.get_balance() == 5.0
        assert tracker.get_stats()["is_low_balance"] is True

    def test_reset(self):
        """重置应清空数据。"""
        tracker = CreditsTracker(initial_balance=100.0)
        tracker.add_credits(50.0)
        tracker.reset(initial_balance=0.0)

        assert tracker.get_balance() == 0.0
        assert tracker.get_stats()["transaction_count"] == 0


class TestGlobalFunctions:
    """测试全局函数。"""

    def teardown_method(self, method):
        """每个测试后重置全局状态。"""
        reset_credits_tracker()

    def test_get_singleton(self):
        """应返回单例实例。"""
        tracker1 = get_credits_tracker()
        tracker2 = get_credits_tracker()
        assert tracker1 is tracker2

    def test_reset_clears_singleton(self):
        """重置后应创建新实例。"""
        tracker1 = get_credits_tracker()
        reset_credits_tracker()
        tracker2 = get_credits_tracker()
        assert tracker1 is not tracker2
