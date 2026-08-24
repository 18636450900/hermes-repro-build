"""迭代预算控制模块的测试。"""

import pytest
from agent.iteration_budget import IterationBudget, BudgetExceededError


class TestIterationBudget:
    """IterationBudget 测试类。"""
    
    def test_initial_state(self):
        """测试初始状态。"""
        budget = IterationBudget(max_iterations=10)
        assert budget.max_iterations == 10
        assert budget.remaining == 10
        assert budget.consumed == 0
        assert not budget.is_exhausted()
        assert budget.get_usage_percentage() == 0.0
    
    def test_consume_reduces_remaining(self):
        """测试消耗预算减少剩余次数。"""
        budget = IterationBudget(max_iterations=5)
        
        assert budget.consume() is True
        assert budget.remaining == 4
        assert budget.consumed == 1
        
        assert budget.consume() is True
        assert budget.remaining == 3
        assert budget.consumed == 2
    
    def test_consume_returns_false_when_exhausted(self):
        """测试预算耗尽时返回 False。"""
        budget = IterationBudget(max_iterations=2)
        
        assert budget.consume() is True
        assert budget.consume() is True
        assert budget.consume() is False  # 已耗尽
    
    def test_is_exhausted(self):
        """测试耗尽检测。"""
        budget = IterationBudget(max_iterations=1)
        assert not budget.is_exhausted()
        
        budget.consume()
        assert budget.is_exhausted()
    
    def test_reset(self):
        """测试重置。"""
        budget = IterationBudget(max_iterations=5)
        budget.consume()
        budget.consume()
        
        budget.reset()
        assert budget.remaining == 5
        assert budget.consumed == 0
    
    def test_usage_percentage(self):
        """测试使用百分比计算。"""
        budget = IterationBudget(max_iterations=100)
        
        for _ in range(30):
            budget.consume()
        
        assert budget.get_usage_percentage() == 30.0
    
    def test_bool_conversion(self):
        """测试布尔转换。"""
        budget = IterationBudget(max_iterations=5)
        assert bool(budget) is True
        
        for _ in range(5):
            budget.consume()
        assert bool(budget) is False
    
    def test_max_iterations_zero(self):
        """测试 max_iterations 为 0 的情况。"""
        budget = IterationBudget(max_iterations=0)
        assert budget.is_exhausted()
        assert budget.get_usage_percentage() == 100.0
    
    def test_str_representation(self):
        """测试字符串表示。"""
        budget = IterationBudget(max_iterations=10)
        budget.consume()
        
        assert "remaining=9" in str(budget)
        assert "consumed=1" in str(budget)


class TestBudgetExceededError:
    """BudgetExceededError 测试类。"""
    
    def test_exception_message(self):
        """测试异常消息。"""
        error = BudgetExceededError(consumed=10, max_iterations=500)
        assert "10/500" in str(error)
        assert error.consumed == 10
        assert error.max_iterations == 500
