"""计费用量追踪模块（复现版补充）。

⚠️ [REPRO-ADDED] 此文件为复现版补充，生产版为 agent/billing_usage.py。
【作用】记录每次 API 调用的 token 数、费用、剩余额度。
【为什么需要】生产版预算控制核心功能。
【实现策略】用量记录 + 费用计算 + 阈值告警。
"""

import logging
import time
from datetime import datetime
from typing import Dict, List, Optional
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)

# 用量记录
@dataclass
class UsageRecord:
    """单次 API 调用用量记录。"""
    timestamp: float
    model: str
    provider: str
    input_tokens: int
    output_tokens: int
    total_tokens: int
    cost_usd: float
    duration_ms: int
    success: bool
    error: Optional[str] = None

    def to_dict(self) -> Dict:
        return {
            "timestamp": self.timestamp,
            "datetime": datetime.fromtimestamp(self.timestamp).isoformat(),
            "model": self.model,
            "provider": self.provider,
            "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens,
            "total_tokens": self.total_tokens,
            "cost_usd": self.cost_usd,
            "duration_ms": self.duration_ms,
            "success": self.success,
            "error": self.error,
        }


class BillingUsageTracker:
    """计费用量追踪器。

    为什么独立类：便于测试和扩展计费逻辑。
    """

    def __init__(self, budget_limit_usd: float = 100.0,
                 warning_threshold: float = 0.8):
        self.budget_limit_usd = budget_limit_usd
        self.warning_threshold = warning_threshold
        self._records: List[UsageRecord] = []
        self._session_start = time.time()

    def record_usage(self, model: str, provider: str,
                     input_tokens: int, output_tokens: int,
                     cost_usd: float, duration_ms: int,
                     success: bool = True, error: Optional[str] = None):
        """记录一次 API 调用用量。

        Args:
            model: 模型名称
            provider: 提供商
            input_tokens: 输入 token 数
            output_tokens: 输出 token 数
            cost_usd: 费用（美元）
            duration_ms: 耗时（毫秒）
            success: 是否成功
            error: 错误信息（可选）
        """
        record = UsageRecord(
            timestamp=time.time(),
            model=model,
            provider=provider,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            total_tokens=input_tokens + output_tokens,
            cost_usd=cost_usd,
            duration_ms=duration_ms,
            success=success,
            error=error,
        )

        self._records.append(record)

        # 检查预算
        self._check_budget()

        logger.debug(
            f"记录用量: model={model}, tokens={record.total_tokens}, "
            f"cost=${cost_usd:.4f}, duration={duration_ms}ms"
        )

    def _check_budget(self):
        """检查预算使用情况。"""
        total_cost = self.get_session_total_cost()

        if total_cost >= self.budget_limit_usd:
            logger.critical(f"预算已超限！总计: ${total_cost:.2f} >= ${self.budget_limit_usd:.2f}")
            raise BudgetExceededError(
                f"会话预算已超限: ${total_cost:.2f} >= ${self.budget_limit_usd:.2f}"
            )

        if total_cost >= self.budget_limit_usd * self.warning_threshold:
            logger.warning(f"预算即将超限: ${total_cost:.2f} / ${self.budget_limit_usd:.2f}")

    def get_session_total_cost(self) -> float:
        """获取本次会话总费用。

        Returns:
            float: 总费用（美元）
        """
        return sum(r.cost_usd for r in self._records)

    def get_session_total_tokens(self) -> Dict[str, int]:
        """获取本次会话总 token 数。

        Returns:
            Dict: {input_tokens, output_tokens, total_tokens}
        """
        input_total = sum(r.input_tokens for r in self._records)
        output_total = sum(r.output_tokens for r in self._records)
        return {
            "input_tokens": input_total,
            "output_tokens": output_total,
            "total_tokens": input_total + output_total,
        }

    def get_session_stats(self) -> Dict:
        """获取本次会话统计。

        Returns:
            Dict: 统计信息
        """
        total_cost = self.get_session_total_cost()
        tokens = self.get_session_total_tokens()
        successful = sum(1 for r in self._records if r.success)

        # 计算平均耗时和费用
        durations = [r.duration_ms for r in self._records]
        costs = [r.cost_usd for r in self._records if r.success]

        return {
            "session_duration_sec": time.time() - self._session_start,
            "total_calls": len(self._records),
            "successful_calls": successful,
            "failed_calls": len(self._records) - successful,
            "total_cost_usd": total_cost,
            "budget_remaining_usd": max(0, self.budget_limit_usd - total_cost),
            "budget_usage_pct": (total_cost / self.budget_limit_usd * 100) if self.budget_limit_usd > 0 else 0,
            **tokens,
            "avg_duration_ms": sum(durations) / len(durations) if durations else 0,
            "avg_cost_usd": sum(costs) / len(costs) if costs else 0,
        }

    def get_records(self, limit: int = 100) -> List[Dict]:
        """获取用量记录。

        Args:
            limit: 最大返回数量

        Returns:
            List[Dict]: 记录列表
        """
        return [r.to_dict() for r in self._records[-limit:]]

    def reset(self):
        """重置追踪器（开始新会话）。"""
        self._records.clear()
        self._session_start = time.time()


class BudgetExceededError(Exception):
    """预算超限异常。"""
    pass


# 全局追踪器实例
_tracker: Optional[BillingUsageTracker] = None


def get_usage_tracker(budget_limit_usd: float = 100.0) -> BillingUsageTracker:
    """获取全局用量追踪器实例。"""
    global _tracker
    if _tracker is None:
        _tracker = BillingUsageTracker(budget_limit_usd=budget_limit_usd)
    return _tracker


def reset_usage_tracker():
    """重置全局用量追踪器（用于测试）。"""
    global _tracker
    _tracker = None


# 导出公共接口
__all__ = [
    "BillingUsageTracker",
    "UsageRecord",
    "BudgetExceededError",
    "get_usage_tracker",
    "reset_usage_tracker",
]
