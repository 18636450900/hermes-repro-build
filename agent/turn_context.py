"""单轮对话上下文管理模块。

【作用】管理每轮对话的输入/输出、工具调用、消息历史。
【为什么需要】生产版 1408 行核心模块，负责单轮对话的完整生命周期。
【实现策略】使用 TurnContext 类封装单轮对话的状态。
"""

from dataclasses import dataclass, field
from typing import List, Optional, Any, Dict
import json


@dataclass
class ToolCallResult:
    """工具调用结果。
    
    【作用】封装工具调用的返回值，供后续处理。
    """
    tool_name: str
    """工具名称。"""
    
    result: Any
    """工具返回结果。"""
    
    success: bool = True
    """是否成功执行。"""
    
    error: Optional[str] = None
    """错误信息（如果失败）。"""
    
    def to_dict(self) -> dict:
        """转换为字典。"""
        return {
            "tool_name": self.tool_name,
            "result": self.result if isinstance(self.result, str) else json.dumps(self.result, ensure_ascii=False),
            "success": self.success,
            "error": self.error
        }


@dataclass
class TurnContext:
    """单轮对话上下文。
    
    【作用】封装单轮对话的完整状态，包括输入消息、工具调用结果、输出等。
    【为什么这样设计】使用 dataclass 简化初始化，field(default_factory=...) 提供可变默认值。
    """
    
    user_message: str = ""
    """用户输入消息。"""
    
    messages: List[Dict[str, Any]] = field(default_factory=list)
    """消息历史列表。"""
    
    tool_calls: List[Dict[str, Any]] = field(default_factory=list)
    """待执行的工具调用列表。"""
    
    tool_results: List[ToolCallResult] = field(default_factory=list)
    """工具执行结果列表。"""
    
    assistant_response: Optional[str] = None
    """助手响应文本。"""
    
    is_complete: bool = False
    """对话是否完成。"""
    
    metadata: Dict[str, Any] = field(default_factory=dict)
    """附加元数据。"""
    
    def add_tool_call(self, tool_name: str, args: dict):
        """添加工具调用。
        
        Args:
            tool_name: 工具名称。
            args: 工具参数。
        """
        self.tool_calls.append({
            "name": tool_name,
            "args": args,
            "id": f"call_{len(self.tool_calls)}"
        })
    
    def add_tool_result(self, result: ToolCallResult):
        """添加工具执行结果。
        
        Args:
            result: ToolCallResult 对象。
        """
        self.tool_results.append(result)
        # 同时添加到消息历史
        self.messages.append({
            "role": "tool",
            "tool_call_id": result.tool_name,
            "content": str(result.result)
        })
    
    def has_pending_tools(self) -> bool:
        """检查是否有待执行的工具。
        
        Returns:
            bool: 有则返回 True。
        """
        return len(self.tool_calls) > 0 and not self.is_complete
    
    def finalize(self) -> dict:
        """最终化对话上下文。
        
        Returns:
            dict: 包含对话摘要的字典。
        """
        self.is_complete = True
        return {
            "user_message": self.user_message,
            "assistant_response": self.assistant_response,
            "tool_calls_count": len(self.tool_calls),
            "messages_count": len(self.messages),
            "summary": self._generate_summary()
        }
    
    def _generate_summary(self) -> str:
        """生成对话摘要。
        
        Returns:
            str: 摘要文本。
        """
        parts = []
        if self.user_message:
            parts.append(f"用户: {self.user_message[:50]}...")
        if self.assistant_response:
            parts.append(f"助手: {self.assistant_response[:50]}...")
        if self.tool_calls:
            parts.append(f"工具调用: {len(self.tool_calls)} 次")
        return " | ".join(parts) if parts else "空对话"
    
    def reset(self):
        """重置上下文到初始状态。"""
        self.tool_calls.clear()
        self.tool_results.clear()
        self.assistant_response = None
        self.is_complete = False
        self.metadata.clear()
    
    def __str__(self) -> str:
        """字符串表示。"""
        return f"TurnContext(messages={len(self.messages)}, tools={len(self.tool_calls)})"
