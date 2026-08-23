"""定价计算器测试。"""

import pytest
from agent.usage_pricing import PricingCalculator, get_pricing_calculator, reset_pricing_calculator, calculate_cost


class TestPricingCalculator:
    """测试 PricingCalculator 类。"""

    def test_get_rate(self):
        """获取费率应正确。"""
        calc = PricingCalculator()
        rate = calc.get_rate("openai", "gpt-4o")
        assert rate is not None
        assert rate[0] == 2.50  # input rate
        assert rate[1] == 10.00  # output rate

    def test_get_rate_not_found(self):
        """未找到的模型应返回 None。"""
        calc = PricingCalculator()
        rate = calc.get_rate("openai", "unknown-model")
        assert rate is None

    def test_calculate_cost(self):
        """计算费用应正确。"""
        calc = PricingCalculator()
        cost = calc.calculate_cost("openai", "gpt-4o", 1000, 500)
        # 费用 = (1000 * 2.50 + 500 * 10.00) / 1000 = 2.5 + 5.0 = 7.5
        assert cost == 7.5

    def test_calculate_cost_unknown_model(self):
        """未知模型应使用默认费率。"""
        calc = PricingCalculator()
        cost = calc.calculate_cost("openai", "unknown-model", 1000, 500)
        assert cost > 0

    def test_estimate_cost(self):
        """估算费用应工作。"""
        calc = PricingCalculator()
        estimate = calc.estimate_cost("openai", "gpt-4o", 1000)
        assert estimate > 0

    def test_add_custom_pricing(self):
        """添加自定义定价应生效。"""
        calc = PricingCalculator()
        calc.add_custom_pricing("custom", "my-model", 1.0, 2.0)

        rate = calc.get_rate("custom", "my-model")
        assert rate == (1.0, 2.0)

    def test_get_all_models(self):
        """获取所有模型应正确。"""
        calc = PricingCalculator()
        models = calc.get_all_models("openai")
        assert "gpt-4o" in models
        assert "gpt-4o-mini" in models


class TestGlobalFunctions:
    """测试全局函数。"""

    def teardown_method(self, method):
        """每个测试后重置全局状态。"""
        reset_pricing_calculator()

    def test_get_singleton(self):
        """应返回单例实例。"""
        calc1 = get_pricing_calculator()
        calc2 = get_pricing_calculator()
        assert calc1 is calc2

    def test_calculate_cost_function(self):
        """便捷函数应正常工作。"""
        cost = calculate_cost("openai", "gpt-4o", 1000, 500)
        assert cost == 7.5
