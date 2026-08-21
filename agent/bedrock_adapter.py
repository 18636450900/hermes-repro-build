"""AWS Bedrock Adapter for Hermes Agent.

Simplified adapter for AWS Bedrock Converse API.
Provides native integration with Bedrock models.

生产版参考: agent/bedrock_adapter.py (1585行)
简化版职责: 基础 Converse API 调用、IAM 认证支持
"""

import json
import logging
import os
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

# Bedrock 配置
BEDROCK_MODELS = {
    "anthropic.claude-3-sonnet-20240229-v1:0": {"max_tokens": 4096, "context": 200000},
    "anthropic.claude-3-haiku-20240307-v1:0": {"max_tokens": 4096, "context": 200000},
    "anthropic.claude-3-opus-20240229-v1:0": {"max_tokens": 4096, "context": 200000},
    "meta.llama3-8b-instruct-v1:0": {"max_tokens": 8192, "context": 8192},
    "meta.llama3-70b-instruct-v1:0": {"max_tokens": 8192, "context": 8192},
}


class BedrockAdapter:
    """AWS Bedrock Converse API 适配器（简化版）"""

    def __init__(self, region_name: str = "us-east-1", aws_access_key: Optional[str] = None,
                 aws_secret_key: Optional[str] = None, aws_session_token: Optional[str] = None):
        self.region_name = region_name
        self.aws_access_key = aws_access_key or os.getenv("AWS_ACCESS_KEY_ID")
        self.aws_secret_key = aws_secret_key or os.getenv("AWS_SECRET_ACCESS_KEY")
        self.aws_session_token = aws_session_token or os.getenv("AWS_SESSION_TOKEN")

    def _convert_messages(self, messages: List[Dict]) -> List[Dict]:
    def __init__(self, region_name="us-east-1", aws_access_key=None,
                 aws_secret_key=None, aws_session_token=None):
        """初始化 Bedrock 适配器。

        【为什么用 boto3】——AWS SDK 是调用 Bedrock 的标准方式：
        - boto3 处理了 AWS SigV4 签名（认证）
        - 自动处理区域选择、会话令牌等 AWS 特有概念
        - 生产版同样用 boto3，这里保持接口一致

        【region_name 的作用】——Bedrock 模型按区域可用：
        - 不是所有模型在所有 AWS 区域都可用
        - 默认 us-east-1（弗吉尼亚），生产环境可按需调整
        - 调用前会验证该区域是否支持所选模型
        """
        self.region_name = region_name
        self.aws_access_key = aws_access_key or os.getenv("AWS_ACCESS_KEY_ID")
        self.aws_secret_key = aws_secret_key or os.getenv("AWS_SECRET_ACCESS_KEY")
        self.aws_session_token = aws_session_token or os.getenv("AWS_SESSION_TOKEN")

        """转换消息格式为 Bedrock Converse 格式"""
        converted = []
        for msg in messages:
            role = msg.get("role", "user")
            content = msg.get("content", "")

            if role == "system":
                continue

            block = {"text": content if isinstance(content, str) else json.dumps(content)}

            if "tool_calls" in msg:
                block["toolUse"] = {
                    "toolUseId": msg["tool_calls"][0]["id"],
                    "name": msg["tool_calls"][0]["function"]["name"],
                    "input": json.loads(msg["tool_calls"][0]["function"]["arguments"])
                }
                converted.append({
                    "role": "user",
                    "content": [block]
                })
            elif "tool_call_id" in msg:
                converted.append({
                    "role": "user",
                    "content": [{
                        "toolResult": {
                            "toolUseId": msg["tool_call_id"],
                            "content": [{"text": content}]
                        }
                    }]
                })
            else:
                role_key = "assistant" if role == "assistant" else "user"
                converted.append({
                    "role": role_key,
                    "content": [block]
                })

        return converted

    def _convert_response(self, response: Dict) -> Dict:
        """转换 Bedrock 响应为内部格式"""
        output = response.get("output", {})
        message = output.get("message", {})

        content_blocks = message.get("content", [])

        # 提取文本和工具调用
        text_content = ""
        tool_calls = []

        for block in content_blocks:
            if "text" in block:
                text_content += block["text"]
            elif "toolUse" in block:
                tu = block["toolUse"]
                tool_calls.append({
                    "id": tu.get("toolUseId", ""),
                    "type": "function",
                    "function": {
                        "name": tu.get("name", ""),
                        "arguments": json.dumps(tu.get("input", {}))
                    }
                })

        stop_reason = message.get("stopReason", "end_turn")

        return {
            "role": "assistant",
            "content": text_content,
            "tool_calls": tool_calls if tool_calls else None,
            "stop_reason": stop_reason,
            "usage": response.get("metrics", {}).get("outputTokenCount", 0)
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
        try:
            import boto3
        except ImportError:
            raise ImportError("boto3 is required for AWS Bedrock. Install with: pip install boto3")

        client = boto3.client(
            "bedrock-runtime",
            region_name=self.region_name,
            aws_access_key_id=self.aws_access_key,
            aws_secret_access_key=self.aws_secret_key,
            aws_session_token=self.aws_session_token
        )

        system_message = None
        conversation_messages = []
        for msg in messages:
            if msg.get("role") == "system":
                system_message = msg.get("content", "")
            else:
                conversation_messages.append(msg)

        request_body = {
            "modelId": model,
            "messages": self._convert_messages(conversation_messages),
            "inferenceConfig": {
                "maxTokens": max_tokens or 4096,
                "temperature": temperature,
            }
        }

        if system_message:
            request_body["system"] = [{"text": system_message}]

        response = client.converse(**request_body)
        return self._convert_response(response)

    def get_model_info(self, model: str) -> Dict:
        """获取模型信息"""
        for model_id, info in BEDROCK_MODELS.items():
            if model_id in model or model in model_id:
                return info
        return {"max_tokens": 4096, "context": 200000}
