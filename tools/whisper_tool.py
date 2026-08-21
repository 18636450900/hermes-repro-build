"""Whisper Audio Transcription Tool for Hermes Agent.

Provides speech-to-text functionality using OpenAI Whisper API.
Simplified version of production transcription tools.

生产版参考: agent/transcription_provider.py, tools/transcription_tools.py
简化版职责: Whisper 语音转文字工具
"""

import json
import logging
import os
from typing import Dict, Optional
from pathlib import Path

logger = logging.getLogger(__name__)

# Whisper 模型
WHISPER_MODELS = ["whisper-1"]

# 音频格式支持
AUDIO_FORMATS = {
    ".mp3": "mp3",
    ".mp4": "mp4",
    ".mpeg": "mpeg",
    ".mpga": "mpga",
    ".m4a": "m4a",
    ".wav": "wav",
    ".webm": "webm",
}


class WhisperTranscriptionTool:
    """OpenAI Whisper 语音转文字工具（简化版）"""

    def __init__(self, api_key: Optional[str] = None, model: str = "whisper-1"):
        self.api_key = api_key or os.getenv("OPENAI_API_KEY")
        self.model = model

    def transcribe(
        self,
        audio_path: str,
        language: Optional[str] = None,
        prompt: Optional[str] = None,
        response_format: str = "json",
        task: str = "transcribe",
        timestamp_granularities: list = None,
        task_id: str = None
    ) -> str:
        """转录音频文件

        Args:
            audio_path: 音频文件路径
            language: 语言代码（如 zh, en），可选
            prompt: 提示文本，用于改善转录质量
            response_format: 响应格式 (json/text/srt/verbose_json/vtt)
            task: 任务类型 (transcribe/detect)
            timestamp_granularities: 时间戳粒度
            task_id: 任务 ID

        Returns:
            JSON 格式的转录结果
        """
        if not self.api_key:
            return json.dumps({
                "error": "OPENAI_API_KEY environment variable is not set"
            }, ensure_ascii=False)

        # 验证文件路径
        audio_file = Path(audio_path)
        if not audio_file.exists():
            return json.dumps({
                "error": f"Audio file not found: {audio_path}"
            }, ensure_ascii=False)

        # 验证格式
        ext = audio_file.suffix.lower()
        if ext not in AUDIO_FORMATS:
            return json.dumps({
                "error": f"Unsupported audio format: {ext}. Supported: {list(AUDIO_FORMATS.keys())}"
            }, ensure_ascii=False)

        try:
            import httpx

            # 准备请求
            with open(audio_file, "rb") as f:
                files = {
                    "file": (audio_file.name, f, AUDIO_FORMATS[ext]),
                    "model": (None, self.model),
                }

                data = {
                    "task": task,
                    "response_format": response_format,
                }

                if language:
                    data["language"] = language
                if prompt:
                    data["prompt"] = prompt
                if timestamp_granularities:
                    data["timestamp_granularities"] = json.dumps(timestamp_granularities)

                headers = {
                    "Authorization": f"Bearer {self.api_key}",
                }

                url = "https://api.openai.com/v1/audio/transcriptions"

                with httpx.Client(timeout=300) as client:
                    response = client.post(url, files=files, data=data, headers=headers)
                    response.raise_for_status()

                    # 解析响应
                    if response_format == "json" or response_format == "verbose_json":
                        result = response.json()
                    elif response_format == "text":
                        result = {"text": response.text}
                    else:
                        result = {"text": response.text}

                    # 标准化输出
                    output = {
                        "language": result.get("language"),
                        "duration": result.get("duration"),
                        "text": result.get("text", ""),
                        "words": result.get("words", []),
                        "segments": result.get("segments", []),
                    }

                    return json.dumps(output, ensure_ascii=False, indent=2)

        except Exception as e:
            logger.error(f"Transcription failed: {e}")
            return json.dumps({
                "error": str(e)
            }, ensure_ascii=False)


# 注册工具
def whisper_transcription_tool(
    audio_path: str,
    language: Optional[str] = None,
    prompt: Optional[str] = None,
    response_format: str = "json",
    task_id: str = None
) -> str:
    """Whisper 语音转文字工具（简化版）

    使用 OpenAI Whisper API 将音频文件转换为文本。

    Args:
        audio_path: 音频文件路径（支持 mp3, wav, m4a, etc.）
        language: 语言代码（如 zh, en），可选
        prompt: 提示文本
        response_format: 响应格式 (json/text/srt/vtt)
        task_id: 任务 ID

    Returns:
        JSON 格式的转录结果
    """
    tool = WhisperTranscriptionTool()
    return tool.transcribe(
        audio_path=audio_path,
        language=language,
        prompt=prompt,
        response_format=response_format,
        task_id=task_id
    )
