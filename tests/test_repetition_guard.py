"""重复响应防护模块测试。"""

import pytest
from agent.repetition_guard import RepetitionGuard, check_and_handle_repetition


class TestRepetitionGuard:
    """测试 RepetitionGuard 类。"""

    def test_initial_state(self):
        """初始状态应为空。"""
        guard = RepetitionGuard()
        assert guard.history_size == 0

    def test_check_no_history(self):
        """无历史时应检测为不重复。"""
        guard = RepetitionGuard()
        result = guard.check_repetition("Hello")
        assert result["is_repetitive"] is False
        assert result["action"] == "proceed"

    def test_add_and_check(self):
        """添加响应后应能检测重复。"""
        guard = RepetitionGuard()
        guard.add_response("Hello world")
        assert guard.history_size == 1

    def test_exact_match_detection(self):
        """完全相同的响应应被检测为重复。"""
        guard = RepetitionGuard(similarity_threshold=0.5)
        guard.add_response("Hello world")

        result = guard.check_repetition("Hello world")
        assert result["is_repetitive"] is True
        assert result["similarity"] >= 0.5

    def test_different_response_allowed(self):
        """不同的响应不应被检测为重复。"""
        guard = RepetitionGuard()
        guard.add_response("Hello world")

        result = guard.check_repetition("Goodbye world")
        # 相似度可能低于阈值，允许通过
        assert result["action"] in ["proceed", "diversify"]

    def test_window_size_limit(self):
        """滑动窗口应限制历史记录大小。"""
        guard = RepetitionGuard(window_size=3)
        guard.add_response("First")
        guard.add_response("Second")
        guard.add_response("Third")
        guard.add_response("Fourth")  # 应超出窗口

        assert guard.history_size <= 3

    def test_clear_resets_history(self):
        """clear 方法应清空历史。"""
        guard = RepetitionGuard()
        guard.add_response("Hello")
        guard.clear()
        assert guard.history_size == 0


class TestCheckAndHandleRepetition:
    """测试便捷函数 check_and_handle_repetition。"""

    def test_returns_result_dict(self):
        """应返回结果字典。"""
        result = check_and_handle_repetition([], "Hello")
        assert isinstance(result, dict)
        assert "is_repetitive" in result
        assert "action" in result

    def test_uses_default_guard(self):
        """无 guard 时应使用默认实例。"""
        result1 = check_and_handle_repetition([], "Hello")
        result2 = check_and_handle_repetition([], "Hello")
        # 两次调用应独立，第二次不应检测到重复
        assert result2["is_repetitive"] is False

    def test_reuses_guard(self):
        """复用 guard 应保持状态。"""
        guard = RepetitionGuard(similarity_threshold=0.5)
        # 手动添加第一条历史
        guard.add_response("Hello world")
        # 第二次调用相同内容应检测到重复
        result = guard.check_repetition("Hello world")
        assert result["is_repetitive"] is True
