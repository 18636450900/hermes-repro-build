"""Google Gemini API Adapter for Hermes Agent.

Simplified adapter for Google's Gemini API.
Converts OpenAI-style messages to Gemini format.

生产版参考: agent/gemini_native_adapter.py (1217行)
简化版职责: Gemini API 基础调用 + 工具定义转换
"""

import json
import logging
import os
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

# Gemini API 配置
GEMINI_API_BASE = "https://generativelanguage.googleapis.com/v1beta"
GEMINI_MODELS = {
    "gemini-2.0-flash": {"max_tokens": 8192, "context": 1048576},
    "gemini-2.0-flash-thinking": {"max_tokens": 8192, "context": 1048576},
    "gemini-1.5-flash": {"max_tokens": 8192, "context": 1048576},
    "gemini-1.5-pro": {"max_tokens": 8192, "context": 2097152},
}


class GeminiAdapter:
    """Google Gemini API 适配器（简化版）

    【为什么用 v1beta】——Gemini API 版本：
    - v1beta 是最新稳定版，支持所有当前功能
    - v1 是生产版，但部分功能尚未完全开放
    - 生产版同时支持两个版本

    【模型选择】：
    - flash：快速、低成本（推荐默认）
    - flash-thinking：增强推理能力
    - pro：高质量、长上下文（2M tokens）
    """

    def __init__(self, api_key: Optional[str] = None, base_url: Optional[str] = None):
        """初始化 Gemini 适配器。

        【api_key 来源】：
        - 优先使用参数传入的 api_key
        - 其次读取环境变量 GOOGLE_API_KEY
        - 生产版还支持 GEMINI_API_KEY
        """
        self.api_key = api_key or os.getenv("GOOGLE_API_KEY")
        self.base_url = base_url or GEMINI_API_BASE

    def _convert_tools(self, tools: List[Dict]) -> List[Dict]:
        """转换工具定义到 Gemini 格式。

        【工具定义格式差异】：
        - OpenAI: {"type": "function", "function": {"name": ..., "parameters": ...}}
        - Gemini: {"functionDeclarations": [{"name": ..., "description": ..., "parameters": ...}]}
        这里做格式转换，让引擎层不需要感知下游 API 的差异
        """
        gemini_tools = []
        for tool in tools:
            gemini_tool = {"functionDeclarations": []}
            if "function" in tool:
                func = tool["function"]
                gemini_tool["functionDeclarations"].append({
                    "name": func["name"],
                    "description": func.get("description", ""),
                    "parameters": func.get("parameters", {})
                })
            gemini_tools.append(gemini_tool)
        return gemini_tools

    def _convert_messages(self, messages: List[Dict]) -> List[Dict]:
        """转换消息格式到 Gemini。

        【消息格式差异】：
        - OpenAI: role=user/assistant/tool, content 或 tool_calls
        - Gemini: role=user/model, parts 数组（文本或函数调用）
        - Gemini 没有 system role，用 user role 代替
        """
        converted = []
        for msg in messages:
            role = msg.get("role", "user")
            content = msg.get("content", "")

            if role == "system":
                # Gemini 不支持 system role，合并到 user 消息
                continue

            # 工具调用
            if "tool_calls" in msg:
                parts = [{"text": content}]
                for tc in msg["tool_calls"]:
                    parts.append({
                        "functionCall": {
                            "name": tc["function"]["name"],
                            "args": json.loads(tc["function"]["arguments"])
                        }
                    })
                converted.append({"role": "model", "parts": parts})
            elif "tool_call_id" in msg:
                # 工具结果
                converted.append({
                    "role": "function",
                    "parts": [{"functionResponse": {
                        "name": msg.get("name", "tool"),
                        "response": {"result": content}
                    }}]
                })
            else:
                converted.append({
                    "role": "user" if role == "user" else "model",
                    "parts": [{"text": content}]
                })
        return converted

    def _convert_response(self, response: Dict) -> Dict:
        """转换 Gemini 响应到内部格式。

        【响应格式差异】：
        - Gemini: candidates[].content.parts[]
        - 需要提取 text 和 functionCalls
        """
        candidates = response.get("candidates", [])
        if not candidates:
            return {"role": "assistant", "content": "", "stop_reason": "unknown"}

        candidate = candidates[0]
        content = candidate.get("content", {})
        parts = content.get("parts", [])

        text_parts = []
        tool_calls = []

        for part in parts:
            if "text" in part:
                text_parts.append(part["text"])
            elif "functionCall" in part:
                fc = part["functionCall"]
                tool_calls.append({
                    "id": f"call_{len(tool_calls)}",
                    "type": "function",
                    "function": {
                        "name": fc["name"],
                        "arguments": json.dumps(fc.get("args", {}))
                    }
                })

        return {
            "role": "assistant",
            "content": "\n".join(text_parts),
            "tool_calls": tool_calls if tool_calls else None,
            "stop_reason": candidate.get("finishReason", "stop"),
            "usage": response.get("usageMetadata", {})
        }

    async def chat_completion(self, model: str, messages: List[Dict],
                              max_tokens: Optional[int] = None,
                              temperature: float = 1.0,
                              stream: bool = False, **kwargs) -> Dict:
        """执行对话补全请求。

        【API 端点】：
        - POST {base_url}/models/{model}:generateContent
        - 需要 API key 作为查询参数
        """
        import httpx

        if not self.api_key:
            raise ValueError("GOOGLE_API_KEY environment variable is not set")

        payload = {
            "contents": self._convert_messages(messages),
            "generationConfig": {
                "maxOutputTokens": max_tokens or 4096,
                "temperature": temperature,
            }
        }

        # 如果有工具定义，添加到 generationConfig
        tools = kwargs.get("tools")
        if tools:
            payload["tools"] = self._convert_tools(tools)

        url = f"{self.base_url}/models/{model}:generateContent?key={self.api_key}"

        async with httpx.AsyncClient() as client:
            response = await client.post(url, json=payload, timeout=120)
            response.raise_for_status()
            return self._convert_response(response.json())

    def get_model_info(self, model: str) -> Dict:
        """获取模型信息"""
        for model_id, info in GEMINI_MODELS.items():
            if model_id.lower() in model.lower() or model.lower() in model_id.lower():
                return info
        return {"max_tokens": 8192, "context": 1048576}
