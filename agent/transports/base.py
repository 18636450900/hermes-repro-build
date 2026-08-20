"""LLM 传输层抽象（重现版）。"""

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional

# ============================================================
# 中文学习注释：
# 作用：ProviderTransport(ABC)——所有模型接入的统一契约：
#   stream_completion() 流式补全 + complete() 非流式封装。
# 为什么必须抽象：模型协议差异（Anthropic 消息 API / AWS SigV4 /
#   OpenAI Responses）是生态里最易变的层——抽象后新增模型 = 新增一个
#   transport 文件，引擎主循环（Commit 5 的 AIAgent）零改动。
# 生产版实现列表：anthropic/bedrock/chat_completions/codex 四个传输
#   （见上级拆解 03_核心运行时_AGENT.md），重现版先做一个最通用的。
# ============================================================


class ProviderTransport(ABC):
    """模型传输契约。所有传输实现必须满足这三个方法的语义。"""

    def __init__(self, model: str, api_key: Optional[str] = None, base_url: Optional[str] = None):
        self.model = model
        self.api_key = api_key
        self.base_url = base_url

    @abstractmethod
    def stream_completion(
        self,
        messages: List[Dict[str, Any]],
        tools: Optional[List[Dict[str, Any]]] = None,
    ):
        """流式补全：逐块产出文本增量或工具调用增量。

        产出物语义（引擎握手协议）：
        - {"type": "text", "delta": "..."}         文本增量
        - {"type": "tool_call", "id":..., "name":..., "arguments":{...}}  工具调用
        - {"type": "usage", "input_tokens":N, "output_tokens":M}  用量（最后一块）
        """
        raise NotImplementedError

    def complete(
        self,
        messages: List[Dict[str, Any]],
        tools: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        """非流式补全：聚合所有流式块，返回完整响应 dict。

        默认实现基于 stream_completion 聚合——子类只需实现流式版本。
        """
        text_parts: List[str] = []
        tool_calls: List[Dict[str, Any]] = []
        usage: Dict[str, int] = {}
        for event in self.stream_completion(messages, tools):
            if event["type"] == "text":
                text_parts.append(event["delta"])
            elif event["type"] == "tool_call":
                tool_calls.append(event)
            elif event["type"] == "usage":
                usage = event
        return {
            "text": "".join(text_parts),
            "tool_calls": tool_calls,
            "usage": usage,
        }