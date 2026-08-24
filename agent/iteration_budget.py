"""迭代预算控制模块。

【作用】限制 agent 的工具调用轮次，防止无限循环消耗 token。
【为什么需要】生产版 conversation_loop.py (8298行) 中核心保护机制。
【实现策略】使用计数器 + 最大值，每次工具调用后递减。
"""

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class IterationBudget:
    """迭代预算类，用于控制对话的最大轮次。
    
    【作用】防止 agent 陷入无限循环，保护 token 预算。
    【为什么这样设计】使用 dataclass 简化初始化，使用 field(default=...) 提供默认值。
    """
    
    max_iterations: int = 500
    """最大迭代次数，默认 500（生产版默认值）。"""
    
    remaining: int = field(init=False)
    """剩余迭代次数，初始化为 max_iterations。"""
    
    consumed: int = field(init=False, default=0)
    """已消耗的迭代次数。"""
    
    def __post_init__(self):
        """初始化后调用，设置 remaining 为 max_iterations。"""
        self.remaining = self.max_iterations
    
    def consume(self) -> bool:
        """消耗一次迭代预算。
        
        Returns:
            bool: 如果预算充足返回 True，否则返回 False。
        
        【实现逻辑】先检查剩余预算，再递减。
        """
        if self.remaining <= 0:
            return False
        self.remaining -= 1
        self.consumed += 1
        return True
    
    def is_exhausted(self) -> bool:
        """检查预算是否已耗尽。
        
        Returns:
            bool: 预算耗尽返回 True。
        """
        return self.remaining <= 0
    
    def reset(self):
        """重置预算到初始状态。
        
        【使用场景】新对话开始时调用。
        """
        self.remaining = self.max_iterations
        self.consumed = 0
    
    def get_usage_percentage(self) -> float:
        """获取已使用的预算百分比。
        
        Returns:
            float: 使用百分比（0.0 - 100.0）。
        """
        if self.max_iterations == 0:
            return 100.0
        return (self.consumed / self.max_iterations) * 100.0
    
    def __str__(self) -> str:
        """字符串表示。"""
        return f"IterationBudget(remaining={self.remaining}, consumed={self.consumed})"
    
    def __bool__(self) -> bool:
        """布尔值转换：预算未耗尽时为 True。"""
        return self.remaining > 0


class BudgetExceededError(Exception):
    """预算超限异常。
    
    【作用】当迭代预算耗尽时抛出，用于中断对话。
    """
    
    def __init__(self, consumed: int, max_iterations: int):
        self.consumed = consumed
        self.max_iterations = max_iterations
        super().__init__(
            f"迭代预算已耗尽：已使用 {consumed}/{max_iterations} 轮"
        )
