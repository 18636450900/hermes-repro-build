"""TTS (Text-to-Speech) Tool for Hermes Agent.

Provides text-to-speech functionality using OpenAI TTS API.
Simplified version of production tts_tool.py.

生产版参考: agent/tts_provider.py, tools/tts_tool.py
简化版职责: OpenAI TTS 文字转语音工具
"""

import json
import logging
import os
from typing import Dict, Optional
from pathlib import Path

logger = logging.getLogger(__name__)

# 支持的语音模型
TTS_MODELS = ["tts-1", "tts-1-hd"]

# 支持的语音
TTS_VOICES = ["alloy", "echo", "fable", "onyx", "nova", "shimmer"]

# 支持的声音格式
TTS_FORMATS = ["mp3", "flac", "aac", "opus", "wav"]


class TTSTool:
    """OpenAI TTS 文字转语音工具（简化版）"""

    def __init__(self, api_key: Optional[str] = None, model: str = "tts-1"):
        self.api_key = api_key or os.getenv("OPENAI_API_KEY")
        self.model = model

    def speak(
        self,
        text: str,
        voice: str = "alloy",
        speed: float = 1.0,
        response_format: str = "mp3",
        task_id: str = None
    ) -> str:
        """生成语音

        Args:
            text: 要转换的文本
            voice: 语音类型
            speed: 语速 (0.25-4.0)
            response_format: 输出格式
            task_id: 任务 ID

        Returns:
            JSON 格式的生成结果，包含音频路径
        """
        if not self.api_key:
            return json.dumps({
                "error": "OPENAI_API_KEY environment variable is not set"
            }, ensure_ascii=False)

        # 验证参数
        if voice not in TTS_VOICES:
            voice = "alloy"
        if response_format not in TTS_FORMATS:
            response_format = "mp3"
        speed = max(0.25, min(4.0, speed))

        # 限制文本长度
        if len(text) > 4096:
            text = text[:4096] + "..."
            logger.warning("Text truncated to 4096 characters")

        try:
            import httpx
            import time

            payload = {
                "model": self.model,
                "input": text,
                "voice": voice,
                "speed": speed,
                "response_format": response_format,
            }

            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            }

            url = "https://api.openai.com/v1/audio/speech"

            with httpx.Client(timeout=120) as client:
                response = client.post(url, json=payload, headers=headers)
                response.raise_for_status()

                # 保存音频文件
                filename = f"speech_{task_id or 'audio'}_{int(time.time())}.{response_format}"
                local_path = Path.home() / ".hermes" / "audio" / filename
                local_path.parent.mkdir(parents=True, exist_ok=True)
                local_path.write_bytes(response.content)

                return json.dumps({
                    "text_length": len(text),
                    "voice": voice,
                    "speed": speed,
                    "format": response_format,
                    "local_path": str(local_path),
                    "duration_estimate": f"{len(text) / 15:.1f}s"
                }, ensure_ascii=False, indent=2)

        except Exception as e:
            logger.error(f"TTS generation failed: {e}")
            return json.dumps({
                "error": str(e)
            }, ensure_ascii=False)


# 注册工具
def tts_speak_tool(
    text: str,
    voice: str = "alloy",
    speed: float = 1.0,
    response_format: str = "mp3",
    task_id: str = None
) -> str:
    """TTS 文字转语音工具（简化版）

    使用 OpenAI TTS API 将文本转换为语音。

    Args:
        text: 要转换的文本（最长 4096 字符）
        voice: 语音类型 (alloy/echo/fable/onyx/nova/shimmer)
        speed: 语速 (0.25-4.0)
        response_format: 输出格式 (mp3/flac/aac/opus/wav)
        task_id: 任务 ID

    Returns:
        JSON 格式的生成结果，包含音频本地路径
    """
    tool = TTSTool()
    return tool.speak(
        text=text,
        voice=voice,
        speed=speed,
        response_format=response_format,
        task_id=task_id
    )
