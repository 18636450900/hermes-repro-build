"""Azure OpenAI Adapter for Hermes Agent.

Simplified adapter for Azure OpenAI service.
Uses Azure's OpenAI-compatible API endpoint.

生产版参考: agent/azure_identity_adapter.py
简化版职责: Azure OpenAI 端点调用、API Key/Entra认证支持
"""

import json
import logging
import os
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

# Azure OpenAI 配置
AZURE_OPENAI_API_VERSION = "2024-06-01"


class AzureOpenAIAdapter:
    """Azure OpenAI 适配器（简化版）"""

    def __init__(self, azure_endpoint: Optional[str] = None, api_key: Optional[str] = None,
                 api_version: Optional[str] = None, azure_ad_token: Optional[str] = None):
        self.azure_endpoint = azure_endpoint or os.getenv("AZURE_OPENAI_ENDPOINT")
        self.api_key = api_key or os.getenv("AZURE_OPENAI_API_KEY")
        self.api_version = api_version or AZURE_OPENAI_API_VERSION
        self.azure_ad_token = azure_ad_token or os.getenv("AZURE_AD_TOKEN")

    def _build_headers(self) -> Dict[str, str]:
    def _build_headers(self):
        """构建 Azure OpenAI 认证头。

        【两种认证方式】：
        1. API Key：headers["api-key"] = self.api_key（最常见）
        2. Azure AD Token：headers["Authorization"] = f"Bearer {token}"（企业场景）
        优先使用 Azure AD Token，兼容企业身份管理

        【为什么 endpoint 不能省】——Azure 与 OpenAI 的差异：
        - OpenAI: https://api.openai.com/v1/chat/completions
        - Azure: https://<resource>.openai.azure.com/openai/deployments/<deployment>/chat/completions
        - 多了 resource 名称和 deployment 名称两层
        """
        headers = {"Content-Type": "application/json"}
        if self.azure_ad_token:
            headers["Authorization"] = f"Bearer {self.azure_ad_token}"
        elif self.api_key:
            headers["api-key"] = self.api_key
        return headers

        """构建认证头"""
        headers = {
            "Content-Type": "application/json",
        }
        if self.azure_ad_token:
            headers["Authorization"] = f"Bearer {self.azure_ad_token}"
        elif self.api_key:
            headers["api-key"] = self.api_key
        return headers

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

        if not self.azure_endpoint:
            raise ValueError("Azure OpenAI endpoint is required")

        # 构建 API URL
        # 格式: https://<resource>.openai.azure.com/openai/deployments/<deployment>/chat/completions?api-version=<version>
        deployment = model.split("/")[-1] if "/" in model else model
        api_url = f"{self.azure_endpoint.rstrip('/')}/openai/deployments/{deployment}/chat/completions?api-version={self.api_version}"

        payload = {
            "messages": messages,
            "temperature": temperature,
        }

        if max_tokens:
            payload["max_tokens"] = max_tokens

        headers = self._build_headers()

        async with httpx.AsyncClient() as client:
            response = await client.post(api_url, json=payload, headers=headers, timeout=120)
            response.raise_for_status()
            data = response.json()

            # 转换为标准格式
            choice = data["choices"][0]
            return {
                "role": choice["message"]["role"],
                "content": choice["message"].get("content", ""),
                "tool_calls": choice["message"].get("tool_calls"),
                "stop_reason": choice["finish_reason"],
                "usage": data.get("usage", {})
            }

    def get_model_info(self, model: str) -> Dict:
        """获取模型信息"""
        # Azure OpenAI 模型名称通常是部署名
        return {"max_tokens": 4096, "context": 128000}
