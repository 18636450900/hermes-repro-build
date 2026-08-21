"""Anthropic Claude API Adapter for Hermes Agent.

Simplified adapter for Anthropic's Messages API.
Translates between Hermes's internal message format and Anthropic's API.

生产版参考: agent/anthropic_adapter.py (3239行)
简化版职责: 基础消息转换、流式响应支持
"""

import json
import logging
import os
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

# Anthropic API 配置
ANTHROPIC_API_BASE = "https://api.anthropic.com"
ANTHROPIC_MODELS = {
    "claude-sonnet-4-20250514": {"max_tokens": 64000, "context": 200000},
    "claude-opus-4-20250514": {"max_tokens": 64000, "context": 200000},
    "claude-haiku-4-20250514": {"max_tokens": 64000, "context": 200000},
    "claude-3-5-sonnet-20241022": {"max_tokens": 8192, "context": 200000},
    "claude-3-5-haiku-20241022": {"max_tokens": 8192, "context": 200000},
}


class AnthropicAdapter:
    """Anthropic Claude API 适配器（简化版）"""

    def __init__(self, api_key: Optional[str] = None, base_url: Optional[str] = None):
    def __init__(self, api_key=None, base_url=None):
        """初始化 Anthropic 适配器。

        【为什么 base_url 可配置】——支持 Claude API 的不同端点：
        - 默认 https://api.anthropic.com（官方）
        - 可指向企业级代理或本地部署
        - 生产版支持 ANTHROPIC_AUTH_TOKEN / ANTHROPIC_BASE_URL 环境变量
        """
        self.api_key = api_key or os.getenv("ANTHROPIC_API_KEY")
        self.base_url = base_url or ANTHROPIC_API_BASE

    def _convert_messages(self, messages):
        """将内部消息格式转换为 Anthropic 格式。

        【格式差异】——Anthropic 与 OpenAI 的关键区别：
        - Anthropic 用 "tool_use"/"tool_result" 角色，OpenAI 用 "tool_calls"/"tool"
        - Anthropic 的 system message 单独传递，不在 messages 数组里
        - Anthropic 的工具调用是 content blocks 形式，不是独立字段
        这里做最小兼容转换，让同一套引擎代码能对接两家 API
        """
        self.api_key = api_key or os.getenv("ANTHROPIC_API_KEY")
        self.base_url = base_url or ANTHROPIC_API_BASE

    def _convert_messages(self, messages: List[Dict]) -> List[Dict]:
        """将内部消息格式转换为 Anthropic 格式"""
        converted = []
        for msg in messages:
            role = msg.get("role", "user")
            content = msg.get("content", "")

            # System messages 单独处理
            if role == "system":
                continue

            # 转换为 Anthropic 格式
            anthropic_msg = {
                "role": "assistant" if role == "assistant" else "user",
                "content": content if isinstance(content, str) else json.dumps(content)
            }

            # 处理工具调用
            if "tool_calls" in msg:
                anthropic_msg["stop_reason"] = "tool_use"
                anthropic_msg["tool_calls"] = msg["tool_calls"]

            if "tool_calls" in msg or "tool_call_id" in msg:
                anthropic_msg["role"] = "user"
                if "tool_calls" in msg:
                    anthropic_msg["tool_calls"] = msg["tool_calls"]

            converted.append(anthropic_msg)

        return converted

    def _convert_response(self, response: Dict) -> Dict:
        """将 Anthropic 响应转换为内部格式"""
        return {
            "role": "assistant",
            "content": response.get("content", []),
            "model": response.get("model", ""),
            "stop_reason": response.get("stop_reason", "end_turn"),
            "usage": {
                "input_tokens": response.get("usage", {}).get("input_tokens", 0),
                "output_tokens": response.get("usage", {}).get("output_tokens", 0),
            }
        }

    async def chat_completion(
        self,
        model: str,
        messages: List[Dict],
        max_tokens: Optional[int] = None,
        temperature: float = 1.0,
        stream: bool = False,
        **kwargs
    ) -> Dict:
        """执行对话补全请求"""
        import httpx

        system_message = None
        conversation_messages = []
        for msg in messages:
            if msg.get("role") == "system":
                system_message = msg.get("content", "")
            else:
                conversation_messages.append(msg)

        payload = {
            "model": model,
            "max_tokens": max_tokens or 4096,
            "messages": self._convert_messages(conversation_messages),
            "temperature": temperature,
        }

        if system_message:
            payload["system"] = system_message

        headers = {
            "x-api-key": self.api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }

        url = f"{self.base_url}/v1/messages"

        async with httpx.AsyncClient() as client:
            response = await client.post(url, json=payload, headers=headers, timeout=120)
            response.raise_for_status()
            return self._convert_response(response.json())

    def get_model_info(self, model: str) -> Dict:
        """获取模型信息"""
        for model_id, info in ANTHROPIC_MODELS.items():
            if model_id.lower() in model.lower() or model.lower() in model_id.lower():
                return info
        return {"max_tokens": 4096, "context": 200000}
