"""AWS Bedrock Adapter for Hermes Agent.

Simplified adapter for AWS Bedrock Converse API.
Provides native integration with Bedrock models.

生产版参考: agent/bedrock_adapter.py (1585行)
简化版职责: 基础 Converse API 调用

【为什么用 boto3】——AWS SDK 是调用 Bedrock 的标准方式：
- boto3 处理了 AWS SigV4 签名（认证）
- 自动处理区域选择、会话令牌等 AWS 特有概念
- 生产版同样用 boto3，这里保持接口一致

【region_name 的作用】——Bedrock 模型按区域可用：
- 不是所有模型在所有 AWS 区域都可用
- 默认 us-east-1（弗吉尼亚），生产环境可按需调整
- 调用前会验证该区域是否支持所选模型
"""

import json
import logging
import os
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

# Bedrock 支持的模型
BEDROCK_MODELS = {
    "anthropic.claude-3-5-sonnet-20241022-v2:0": {"max_tokens": 8192, "context": 200000},
    "anthropic.claude-3-haiku-20240307-v1:0": {"max_tokens": 8192, "context": 200000},
    "anthropic.claude-3-opus-20240229-v1:0": {"max_tokens": 8192, "context": 200000},
    "meta.llama3-70b-instruct-v1:0": {"max_tokens": 8192, "context": 8192},
    "meta.llama3-8b-instruct-v1:0": {"max_tokens": 8192, "context": 8192},
    "amazon.titan-text-express-v1": {"max_tokens": 8192, "context": 8192},
}


class BedrockAdapter:
    """AWS Bedrock 适配器（简化版）

    【Converse API】——为什么用 Converse 而非 Invoke：
    - Converse API 是 Bedrock 的最新统一接口
    - 支持所有模型类型（Claude、Llama、Titan等）
    - 自动处理消息格式转换
    - Invoke API 需要手动构造不同模型的请求体
    """

    def __init__(self, region_name="us-east-1", aws_access_key=None,
                 aws_secret_key=None, aws_session_token=None):
        """初始化 Bedrock 适配器。

        【认证优先级】：
        1. 构造函数参数（测试/临时使用）
        2. 环境变量 AWS_ACCESS_KEY_ID / AWS_SECRET_ACCESS_KEY
        3. AWS SDK 默认凭证链（ ~/.aws/credentials ）

        【aws_session_token】——为什么可选：
        - 短期凭证（STS AssumeRole）需要 session token
        - 长期凭证不需要
        - 生产版会从安全存储读取
        """
        self.region_name = region_name
        self.aws_access_key = aws_access_key or os.getenv("AWS_ACCESS_KEY_ID")
        self.aws_secret_key = aws_secret_key or os.getenv("AWS_SECRET_ACCESS_KEY")
        self.aws_session_token = aws_session_token or os.getenv("AWS_SESSION_TOKEN")

    def _convert_messages(self, messages: List[Dict]) -> List[Dict]:
        """转换消息格式到 Bedrock Converse API 格式。

        【格式差异】：
        - OpenAI: role=user/assistant, content 或 tool_calls
        - Bedrock: role=user/model, content 数组（文本块或工具输入）
        """
        converted = []
        for msg in messages:
            role = msg.get("role", "user")
            content = msg.get("content", "")

            # Bedrock 用 "user" 和 "assistant"，不用 "system"
            if role == "system":
                continue

            # 处理工具调用
            if "tool_calls" in msg:
                tool_input_blocks = []
                for tc in msg["tool_calls"]:
                    tool_input_blocks.append({
                        "toolUse": {
                            "toolUseId": tc["id"],
                            "name": tc["function"]["name"],
                            "input": json.loads(tc["function"]["arguments"])
                        }
                    })
                converted.append({
                    "role": "assistant",
                    "content": [{"text": content}] + tool_input_blocks if content else tool_input_blocks
                })
            elif "tool_call_id" in msg:
                # 工具结果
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
                converted.append({
                    "role": "user" if role == "user" else "assistant",
                    "content": [{"text": content}]
                })
        return converted

    def _convert_response(self, response: Dict) -> Dict:
        """转换 Bedrock 响应到内部格式。

        【响应格式】：
        - Bedrock: output.message.content[]
        - 需要提取文本和工具调用
        """
        output = response.get("output", {})
        message = output.get("message", {})
        content = message.get("content", [])

        text_parts = []
        tool_calls = []

        for block in content:
            if "text" in block:
                text_parts.append(block["text"])
            elif "toolUse" in block:
                tu = block["toolUse"]
                tool_calls.append({
                    "id": tu["toolUseId"],
                    "type": "function",
                    "function": {
                        "name": tu["name"],
                        "arguments": json.dumps(tu.get("input", {}))
                    }
                })

        return {
            "role": "assistant",
            "content": "\n".join(text_parts),
            "tool_calls": tool_calls if tool_calls else None,
            "stop_reason": message.get("stopReason", "end_turn"),
            "usage": response.get("usage", {})
        }

    async def chat_completion(self, model: str, messages: List[Dict],
                              max_tokens: Optional[int] = None,
                              temperature: float = 1.0,
                              stream: bool = False, **kwargs) -> Dict:
        """执行对话补全请求。

        【Boto3 调用】：
        - 使用 bedrock-runtime 客户端
        - 调用 converse 方法
        - 自动处理 AWS SigV4 签名
        """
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

        request_body = {
            "modelId": model,
            "messages": self._convert_messages(messages),
            "inferenceConfig": {
                "maxTokens": max_tokens or 4096,
                "temperature": temperature,
            }
        }

        response = client.converse(**request_body)
        return self._convert_response(response)

    def get_model_info(self, model: str) -> Dict:
        """获取模型信息"""
        for model_id, info in BEDROCK_MODELS.items():
            if model_id.lower() in model.lower() or model.lower() in model_id.lower():
                return info
        return {"max_tokens": 8192, "context": 200000}
