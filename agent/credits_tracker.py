"""积分追踪模块（复现版补充）。

⚠️ [REPRO-ADDED] 此文件为复现版补充，生产版为 agent/credits_tracker.py。
【作用】管理用户积分余额、消耗、充值记录。
【为什么需要】生产版计费系统核心组件。
【实现策略】余额管理 + 交易记录 + 阈值告警。
"""

import logging
import time
from datetime import datetime
from typing import Dict, List, Optional
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)

# 积分交易记录
@dataclass
class CreditsTransaction:
    """积分交易记录。"""
    transaction_id: str
    timestamp: float
    change: float  # 正数=充值，负数=消耗
    balance_after: float
    reason: str  # 交易原因
    metadata: Dict = field(default_factory=dict)

    def to_dict(self) -> Dict:
        return {
            "transaction_id": self.transaction_id,
            "timestamp": self.timestamp,
            "datetime": datetime.fromtimestamp(self.timestamp).isoformat(),
            "change": self.change,
            "balance_after": self.balance_after,
            "reason": self.reason,
            "metadata": self.metadata,
        }


class CreditsTracker:
    """积分追踪器。

    为什么独立类：便于测试和持久化存储。
    """

    def __init__(self, initial_balance: float = 0.0,
                 low_balance_threshold: float = 10.0):
        self.initial_balance = initial_balance
        self.low_balance_threshold = low_balance_threshold
        self._balance = initial_balance
        self._transactions: List[CreditsTransaction] = []
        self._transaction_counter = 0

    def _generate_transaction_id(self) -> str:
        """生成交易 ID。"""
        self._transaction_counter += 1
        return f"txn_{int(time.time())}_{self._transaction_counter:04d}"

    def add_credits(self, amount: float, reason: str = "充值",
                    metadata: Optional[Dict] = None) -> float:
        """充值积分。

        Args:
            amount: 充值数量
            reason: 充值原因
            metadata: 附加元数据

        Returns:
            float: 充值后的余额
        """
        if amount <= 0:
            raise ValueError(f"充值金额必须为正数: {amount}")

        old_balance = self._balance
        self._balance += amount

        transaction = CreditsTransaction(
            transaction_id=self._generate_transaction_id(),
            timestamp=time.time(),
            change=amount,
            balance_after=self._balance,
            reason=reason,
            metadata=metadata or {},
        )

        self._transactions.append(transaction)
        logger.info(f"充值积分: +{amount}, 余额: {old_balance} → {self._balance}")

        # 检查低余额告警
        self._check_low_balance()

        return self._balance

    def consume_credits(self, amount: float, reason: str = "API调用",
                        metadata: Optional[Dict] = None) -> float:
        """消耗积分。

        Args:
            amount: 消耗数量
            reason: 消耗原因
            metadata: 附加元数据

        Returns:
            float: 消耗后的余额

        Raises:
            InsufficientCreditsError: 积分不足
        """
        if amount <= 0:
            raise ValueError(f"消耗金额必须为正数: {amount}")

        if self._balance < amount:
            raise InsufficientCreditsError(
                f"积分不足: 需要 {amount}, 当前 {self._balance}"
            )

        old_balance = self._balance
        self._balance -= amount

        transaction = CreditsTransaction(
            transaction_id=self._generate_transaction_id(),
            timestamp=time.time(),
            change=-amount,
            balance_after=self._balance,
            reason=reason,
            metadata=metadata or {},
        )

        self._transactions.append(transaction)
        logger.debug(f"消耗积分: -{amount}, 余额: {old_balance} → {self._balance}")

        # 检查低余额告警
        self._check_low_balance()

        return self._balance

    def _check_low_balance(self):
        """检查低余额告警。"""
        if self._balance <= self.low_balance_threshold:
            logger.warning(f"积分余额过低: {self._balance} <= {self.low_balance_threshold}")

    def get_balance(self) -> float:
        """获取当前余额。

        Returns:
            float: 当前余额
        """
        return self._balance

    def get_transaction_history(self, limit: int = 100) -> List[Dict]:
        """获取交易历史。

        Args:
            limit: 最大返回数量

        Returns:
            List[Dict]: 交易记录列表
        """
        return [t.to_dict() for t in self._transactions[-limit:]]

    def get_stats(self) -> Dict:
        """获取统计信息。

        Returns:
            Dict: 统计信息
        """
        total_added = sum(t.change for t in self._transactions if t.change > 0)
        total_consumed = abs(sum(t.change for t in self._transactions if t.change < 0))

        return {
            "current_balance": self._balance,
            "total_added": total_added,
            "total_consumed": total_consumed,
            "transaction_count": len(self._transactions),
            "low_balance_threshold": self.low_balance_threshold,
            "is_low_balance": self._balance <= self.low_balance_threshold,
        }

    def reset(self, initial_balance: Optional[float] = None):
        """重置追踪器。

        Args:
            initial_balance: 初始余额（可选）
        """
        self._balance = initial_balance if initial_balance is not None else self.initial_balance
        self._transactions.clear()
        self._transaction_counter = 0
        logger.info(f"重置积分追踪器，初始余额: {self._balance}")


class InsufficientCreditsError(Exception):
    """积分不足异常。"""
    pass


# 全局追踪器实例
_tracker: Optional[CreditsTracker] = None


def get_credits_tracker(initial_balance: float = 0.0) -> CreditsTracker:
    """获取全局积分追踪器实例。"""
    global _tracker
    if _tracker is None:
        _tracker = CreditsTracker(initial_balance=initial_balance)
    return _tracker


def reset_credits_tracker():
    """重置全局积分追踪器（用于测试）。"""
    global _tracker
    _tracker = None


# 导出公共接口
__all__ = [
    "CreditsTracker",
    "CreditsTransaction",
    "InsufficientCreditsError",
    "get_credits_tracker",
    "reset_credits_tracker",
]
