"""Azure OpenAI Adapter for Hermes Agent.

Simplified adapter for Azure OpenAI service.
Uses Azure's OpenAI-compatible API endpoint.

生产版参考: agent/azure_identity_adapter.py
简化版职责: Azure OpenAI 端点调用、API Key 认证

【Azure vs OpenAI】——关键差异：
1. Endpoint 格式: https://<resource>.openai.azure.com/openai/deployments/<deployment>/...
2. API Key 认证: headers["api-key"] 而非 Authorization: Bearer
3. API 版本: 必须通过 api-version 查询参数指定
4. Deployment: 模型部署名，不是模型名本身
"""

import json
import logging
import os
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

# Azure OpenAI 配置
AZURE_OPENAI_API_VERSION = "2024-06-01"


class AzureOpenAIAdapter:
    """Azure OpenAI 适配器（简化版）

    【两种认证方式】：
    1. API Key: headers["api-key"] = self.api_key（最常见）
    2. Azure AD Token: headers["Authorization"] = f"Bearer {token}"（企业场景）
    优先使用 Azure AD Token，兼容企业身份管理

    【endpoint 组成】：
    - resource: Azure 资源名称（如 my-openai-resource）
    - deployment: 模型部署名称（如 gpt-4o）
    - api-version: API 版本号
    """

    def __init__(self, azure_endpoint=None, api_key=None,
                 api_version=None, azure_ad_token=None):
        """初始化 Azure OpenAI 适配器。

        【参数优先级】：
        1. 构造函数参数
        2. 环境变量 AZURE_OPENAI_ENDPOINT / AZURE_OPENAI_API_KEY
        3. 环境变量 AZURE_AD_TOKEN（可选）

        【azure_endpoint 格式】：
        - 正确: https://my-resource.openai.azure.com/
        - 错误: https://api.openai.com/（这是 OpenAI 官方端点）
        """
        self.azure_endpoint = azure_endpoint or os.getenv("AZURE_OPENAI_ENDPOINT")
        self.api_key = api_key or os.getenv("AZURE_OPENAI_API_KEY")
        self.api_version = api_version or AZURE_OPENAI_API_VERSION
        self.azure_ad_token = azure_ad_token or os.getenv("AZURE_AD_TOKEN")

    def _build_headers(self) -> Dict[str, str]:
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
        else:
            raise ValueError("Azure OpenAI requires either api_key or azure_ad_token")
        return headers

    async def chat_completion(self, model: str, messages: List[Dict],
                              max_tokens: Optional[int] = None,
                              temperature: float = 1.0,
                              stream: bool = False, **kwargs) -> Dict:
        """执行对话补全请求。

        【Azure 端点格式】：
        - 路径: /openai/deployments/{deployment}/chat/completions
        - 查询参数: ?api-version={version}
        - deployment 从 model 参数提取（通常是部署名，不是模型名）
        """
        import httpx

        if not self.azure_endpoint:
            raise ValueError("Azure OpenAI endpoint is required (set AZURE_OPENAI_ENDPOINT)")

        # Azure 格式: https://<resource>.openai.azure.com/openai/deployments/<deployment>/chat/completions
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

            choice = data["choices"][0]
            return {
                "role": choice["message"]["role"],
                "content": choice["message"].get("content", ""),
                "tool_calls": choice["message"].get("tool_calls"),
                "stop_reason": choice["finish_reason"],
                "usage": data.get("usage", {})
            }

    def get_model_info(self, model: str) -> Dict:
        """获取模型信息（Azure 模型信息有限）"""
        # Azure 模型信息通常从 Azure 门户获取，这里返回默认值
        return {"max_tokens": 4096, "context": 128000}
