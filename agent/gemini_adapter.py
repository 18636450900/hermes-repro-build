"""Google Gemini API Adapter for Hermes Agent.

Simplified adapter for Google's Gemini native API.
Converts OpenAI-style messages to Gemini format.

生产版参考: agent/gemini_native_adapter.py (1217行)
简化版职责: 基础消息转换、工具调用支持
"""

import json
import logging
import os
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

# Gemini API 配置
GEMINI_API_BASE = "https://generativelanguage.googleapis.com/v1beta"
GEMINI_MODELS = {
    "gemini-2.5-flash-preview-05-20": {"max_tokens": 65536, "context": 1048576},
    "gemini-2.5-pro-preview-05-06": {"max_tokens": 65536, "context": 1048576},
    "gemini-1.5-flash": {"max_tokens": 8192, "context": 1048576},
    "gemini-1.5-pro": {"max_tokens": 8192, "context": 2000000},
}


class GeminiAdapter:
    """Google Gemini API 适配器（简化版）"""

    def __init__(self, api_key: Optional[str] = None, base_url: Optional[str] = None):
    def _convert_tools(self, tools):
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

        self.api_key = api_key or os.getenv("GOOGLE_API_KEY")
        self.base_url = base_url or GEMINI_API_BASE

    def _convert_tools(self, tools: List[Dict]) -> List[Dict]:
        """转换工具定义到 Gemini 格式"""
        gemini_tools = []
        for tool in tools:
            gemini_tool = {
                "functionDeclarations": []
            }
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
        """转换消息格式"""
        converted = []
        for msg in messages:
            role = msg.get("role", "user")
            content = msg.get("content", "")

            # 跳过 system 消息（Gemini 单独处理）
            if role == "system":
                continue

            # 转换角色
            part = {"text": content if isinstance(content, str) else json.dumps(content)}

            # 处理工具调用
            if "tool_calls" in msg:
                parts = [part]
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
                converted.append({"role": "user" if role == "user" else "model", "parts": [part]})

        return converted

    def _convert_response(self, response: Dict) -> Dict:
        """转换响应格式"""
        candidates = response.get("candidates", [])
        if not candidates:
            return {"role": "assistant", "content": "", "stop_reason": "no_candidates"}

        candidate = candidates[0]
        content_parts = candidate.get("content", {}).get("parts", [])

        # 检查是否有工具调用
        tool_calls = []
        text_content = ""
        for part in content_parts:
            if "functionCall" in part:
                fc = part["functionCall"]
                tool_calls.append({
                    "id": f"call_{len(tool_calls)}",
                    "type": "function",
                    "function": {
                        "name": fc["name"],
                        "arguments": json.dumps(fc.get("args", {}))
                    }
                })
            elif "text" in part:
                text_content += part["text"]

        if tool_calls:
            return {
                "role": "assistant",
                "content": text_content,
                "tool_calls": tool_calls,
                "stop_reason": "tool_calls"
            }

        return {
            "role": "assistant",
            "content": text_content,
            "stop_reason": candidate.get("finishReason", "stop"),
            "usage": candidate.get("tokenCount", {})
        }

    async def chat_completion(
        self,
        model: str,
        messages: List[Dict],
        max_tokens: Optional[int] = None,
        temperature: float = 1.0,
        stream: bool = False,
        tools: Optional[List[Dict]] = None,
        **kwargs
    ) -> Dict:
        """执行对话补全请求"""
        import httpx

        system_instruction = None
        conversation_messages = []
        for msg in messages:
            if msg.get("role") == "system":
                system_instruction = msg.get("content", "")
            else:
                conversation_messages.append(msg)

        url = f"{self.base_url}/models/{model}:generateContent"

        payload = {
            "contents": self._convert_messages(conversation_messages),
            "generationConfig": {
                "maxOutputTokens": max_tokens or 8192,
                "temperature": temperature,
            }
        }

        if system_instruction:
            payload["systemInstruction"] = {"parts": [{"text": system_instruction}]}

        if tools:
            payload["tools"] = self._convert_tools(tools)

        params = {"key": self.api_key}

        async with httpx.AsyncClient() as client:
            response = await client.post(url, json=payload, params=params, timeout=120)
            response.raise_for_status()
            return self._convert_response(response.json())

    def get_model_info(self, model: str) -> Dict:
        """获取模型信息"""
        for model_id, info in GEMINI_MODELS.items():
            if model_id.lower() in model.lower() or model.lower() in model_id.lower():
                return info
        return {"max_tokens": 8192, "context": 1048576}
