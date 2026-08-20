"""OpenAI 兼容端点传输（重现版）。"""

import json
from typing import Any, Dict, List, Optional

import httpx

from agent.transports.base import ProviderTransport

# ============================================================
# 中文学习注释：
# 作用：OpenAI 兼容协议（/chat/completions）的传输实现——
#   覆盖 OpenAI/OpenRouter/本地端点（LM Studio/vLLM）等绝大多数提供商。
# 为什么先做它：90% 的提供商兼容此协议，「一个传输吃下大多数」——
#   生产版同样以 chat_completions 为默认传输（见 11_模型提供商）。
# 为什么 httpx：同步+异步双支持、代理友好；生产版核心依赖即 httpx。
# ============================================================


class ChatCompletionsTransport(ProviderTransport):
    """走 OpenAI /chat/completions 协议的传输。"""

    def __init__(self, model: str, api_key: Optional[str] = None, base_url: Optional[str] = None):
        super().__init__(model, api_key, base_url or "https://api.openai.com/v1")
        # client 纳入实例：可注入（测试用 MockTransport）也便于统一生命周期——
        # 生产版同样如此（AIAgent 持有的 client 可被 mock/patch，见引擎模块）
        self.client = httpx.Client(timeout=60.0)

    def stream_completion(
        self,
        messages: List[Dict[str, Any]],
        tools: Optional[List[Dict[str, Any]]] = None,
    ):
        """流式补全（SSE 协议逐行解析，生成引擎握手事件）。"""
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"

        payload: Dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "stream": True,
        }
        if tools:
            payload["tools"] = tools

        with self.client.stream(
            "POST",
            f"{self.base_url.rstrip('/')}/chat/completions",
            headers=headers,
            json=payload,
        ) as resp:
            resp.raise_for_status()
            text_buffer: List[str] = []
            tool_call_buffer: Dict[str, Any] = {}
            for line in resp.iter_lines():
                if not line or not line.startswith("data: "):
                    continue
                data = line[6:]
                if data == "[DONE]":
                    break
                chunk = json.loads(data)
                delta: Dict[str, Any] = chunk.get("choices", [{}])[0].get("delta", {})
                if delta.get("content"):
                    text_buffer.append(delta["content"])
                    yield {"type": "text", "delta": delta["content"]}
                if delta.get("tool_calls"):
                    for tc in delta["tool_calls"]:
                        idx = tc.get("index", 0)
                        fn = tc.get("function", {})
                        if idx not in tool_call_buffer:
                            tool_call_buffer[idx] = {
                                "type": "tool_call",
                                "id": tc.get("id") or f"call_{idx}",
                                "name": fn.get("name", ""),
                                "arguments": "",
                            }
                        if fn.get("name"):
                            tool_call_buffer[idx]["name"] = fn["name"]
                        if fn.get("arguments"):
                            # 流式参数是分片 JSON——逐步拼装，结束时整体解析
                            tool_call_buffer[idx]["arguments"] += fn["arguments"]
            # 聚合工具调用事件（参数拼装完整后一次性产出）
            for tc in tool_call_buffer.values():
                args = tc["arguments"]
                try:
                    parsed = json.loads(args) if args else {}
                except json.JSONDecodeError:
                    parsed = {"_raw": args}
                yield {"type": "tool_call", "id": tc["id"], "name": tc["name"], "arguments": parsed}
            # 用量（非流式响应才有 usage 字段；流式下通常以此估算，重构版简化）
            yield {"type": "usage", "input_tokens": 0, "output_tokens": sum(len(t) for t in text_buffer)}