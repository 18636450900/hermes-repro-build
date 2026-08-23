"""用量定价模块（复现版补充）。

⚠️ [REPRO-ADDED] 此文件为复现版补充，生产版为 agent/usage_pricing.py。
【作用】根据不同模型、提供商的费率计算实际费用。
【为什么需要】生产版成本透明化工具。
【实现策略】费率表 + 动态查询 + 费用计算。
"""

import logging
from typing import Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

# 模型费率表（每 1K tokens 的费用，美元）
# 来源：各提供商官方定价（截至 2024 年）
PRICING_TABLE: Dict[str, Dict[str, Dict[str, float]]] = {
    "openai": {
        "gpt-4o": {"input": 2.50, "output": 10.00},
        "gpt-4o-mini": {"input": 0.15, "output": 0.60},
        "gpt-4-turbo": {"input": 10.00, "output": 30.00},
        "gpt-3.5-turbo": {"input": 0.50, "output": 1.50},
        "claude-3-opus": {"input": 15.00, "output": 75.00},
        "claude-3-sonnet": {"input": 3.00, "output": 15.00},
        "claude-3-haiku": {"input": 0.25, "output": 1.25},
    },
    "anthropic": {
        "claude-3-opus-20240229": {"input": 15.00, "output": 75.00},
        "claude-3-sonnet-20240229": {"input": 3.00, "output": 15.00},
        "claude-3-haiku-20240307": {"input": 0.25, "output": 1.25},
        "claude-2.1": {"input": 8.00, "output": 24.00},
    },
    "google": {
        "gemini-pro": {"input": 0.50, "output": 1.50},
        "gemini-1.5-pro": {"input": 1.25, "output": 3.75},
        "gemini-1.5-flash": {"input": 0.075, "output": 0.30},
    },
    "azure": {
        "gpt-4": {"input": 3.00, "output": 6.00},
        "gpt-35-turbo": {"input": 0.50, "output": 1.50},
    },
    "custom": {
        # 自定义模型可使用此 provider
    },
}


class PricingCalculator:
    """定价计算器。

    为什么独立类：便于测试和扩展定价规则。
    """

    def __init__(self, custom_pricing: Optional[Dict] = None):
        self.pricing_table = PRICING_TABLE.copy()
        if custom_pricing:
            self.pricing_table.update(custom_pricing)

    def get_rate(self, provider: str, model: str) -> Optional[Tuple[float, float]]:
        """获取模型费率。

        Args:
            provider: 提供商
            model: 模型名称

        Returns:
            Optional[Tuple[float, float]]: (input_per_1k, output_per_1k) 或 None
        """
        provider_data = self.pricing_table.get(provider.lower(), {})

        # 精确匹配
        if model in provider_data:
            rates = provider_data[model]
            return rates.get("input", 0), rates.get("output", 0)

        # 模糊匹配（去除版本后缀）
        model_base = model.split("-")[0]
        for key, rates in provider_data.items():
            if key.split("-")[0] == model_base:
                return rates.get("input", 0), rates.get("output", 0)

        logger.warning(f"未找到定价: provider={provider}, model={model}")
        return None

    def calculate_cost(self, provider: str, model: str,
                       input_tokens: int, output_tokens: int) -> float:
        """计算费用。

        Args:
            provider: 提供商
            model: 模型名称
            input_tokens: 输入 token 数
            output_tokens: 输出 token 数

        Returns:
            float: 费用（美元）
        """
        rates = self.get_rate(provider, model)
        if rates is None:
            logger.warning(f"使用默认费率: provider={provider}, model={model}")
            return (input_tokens + output_tokens) * 0.001  # 默认 $0.001/1K tokens

        input_rate, output_rate = rates
        cost = (input_tokens * input_rate + output_tokens * output_rate) / 1000
        return round(cost, 6)

    def estimate_cost(self, provider: str, model: str,
                      estimated_tokens: int) -> float:
        """估算费用（假设输入输出比例 1:1）。

        Args:
            provider: 提供商
            model: 模型名称
            estimated_tokens: 预估总 token 数

        Returns:
            float: 估算费用
        """
        rates = self.get_rate(provider, model)
        if rates is None:
            return estimated_tokens * 0.001 / 1000

        input_rate, output_rate = rates
        # 假设输入输出各半
        half_tokens = estimated_tokens // 2
        cost = (half_tokens * input_rate + half_tokens * output_rate) / 1000
        return round(cost, 6)

    def get_all_models(self, provider: str) -> List[str]:
        """获取提供商支持的所有模型。

        Args:
            provider: 提供商名称

        Returns:
            List[str]: 模型名称列表
        """
        provider_data = self.pricing_table.get(provider.lower(), {})
        return list(provider_data.keys())

    def add_custom_pricing(self, provider: str, model: str,
                           input_rate: float, output_rate: float):
        """添加自定义定价。

        Args:
            provider: 提供商
            model: 模型名称
            input_rate: 输入费率（每 1K tokens）
            output_rate: 输出费率（每 1K tokens）
        """
        provider_key = provider.lower()
        if provider_key not in self.pricing_table:
            self.pricing_table[provider_key] = {}
        self.pricing_table[provider_key][model] = {
            "input": input_rate,
            "output": output_rate,
        }
        logger.info(f"添加自定义定价: {provider}/{model}")


# 全局计算器实例
_calculator: Optional[PricingCalculator] = None


def get_pricing_calculator() -> PricingCalculator:
    """获取全局定价计算器实例。"""
    global _calculator
    if _calculator is None:
        _calculator = PricingCalculator()
    return _calculator


def reset_pricing_calculator():
    """重置全局定价计算器（用于测试）。"""
    global _calculator
    _calculator = None


def calculate_cost(provider: str, model: str,
                   input_tokens: int, output_tokens: int) -> float:
    """便捷函数：计算费用。"""
    return get_pricing_calculator().calculate_cost(
        provider, model, input_tokens, output_tokens
    )


# 导出公共接口
__all__ = [
    "PricingCalculator",
    "PRICING_TABLE",
    "get_pricing_calculator",
    "reset_pricing_calculator",
    "calculate_cost",
]
