"""Image Generation Tool for Hermes Agent.

Provides image generation via OpenAI DALL-E API.
Simplified version of production tools/image_generation_tool.py.

生产版参考: tools/image_generation_tool.py (2075行)
简化版职责: DALL-E 图像生成工具
"""

import json
import logging
import os
import base64
from typing import Dict, List, Optional
from pathlib import Path

logger = logging.getLogger(__name__)

# 支持的图像尺寸
IMAGE_SIZES = ["1024x1024", "1024x1792", "1792x1024"]

# 图像样式
IMAGE_STYLES = ["vivid", "natural"]

# 图像质量
IMAGE_QUALITIES = ["standard", "hd"]


class ImageGenerationTool:
    """OpenAI DALL-E 图像生成工具（简化版）"""

    def __init__(self, api_key: Optional[str] = None, model: str = "dall-e-3"):
        self.api_key = api_key or os.getenv("OPENAI_API_KEY")
        self.model = model
        self.output_dir = Path(os.getenv("HERMES_HOME", Path.home() / ".hermes")) / "images"
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def generate(
        self,
        prompt: str,
        size: str = "1024x1024",
        quality: str = "standard",
        style: str = "vivid",
        n: int = 1,
        task_id: str = None
    ) -> str:
        """生成图像

        Args:
            prompt: 图像描述提示词
            size: 图像尺寸
            quality: 图像质量 (standard/hd)
            style: 图像风格 (vivid/natural)
            n: 生成数量 (1-10)
            task_id: 任务 ID

        Returns:
            JSON 格式的生成结果，包含图像 URL 和本地路径
        """
        if not self.api_key:
            return json.dumps({
                "error": "OPENAI_API_KEY environment variable is not set",
                "images": []
            }, ensure_ascii=False)

        # 验证参数
        if size not in IMAGE_SIZES:
            size = "1024x1024"
        if quality not in IMAGE_QUALITIES:
            quality = "standard"
        if style not in IMAGE_STYLES:
            style = "vivid"
        n = min(max(n, 1), 10)

        try:
            import httpx

            payload = {
                "model": self.model,
                "prompt": prompt,
                "n": n,
                "size": size,
                "quality": quality,
                "style": style,
            }

            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            }

            url = "https://api.openai.com/v1/images/generations"

            with httpx.Client(timeout=120) as client:
                response = client.post(url, json=payload, headers=headers)
                response.raise_for_status()
                data = response.json()

            # 处理结果
            images = []
            for i, img_data in enumerate(data.get("data", [])):
                # 保存图像到本地
                local_path = None
                if "url" in img_data:
                    image_url = img_data["url"]
                    # 下载并保存
                    try:
                        img_response = httpx.get(image_url, timeout=60)
                        img_response.raise_for_status()
                        filename = f"generated_{task_id or 'img'}_{i+1}.png"
                        local_path = self.output_dir / filename
                        local_path.write_bytes(img_response.content)
                    except Exception as e:
                        logger.warning(f"Failed to save image: {e}")
                        local_path = None
                else:
                    # Base64 编码的数据
                    try:
                        image_data = base64.b64decode(img_data["b64_json"])
                        filename = f"generated_{task_id or 'img'}_{i+1}.png"
                        local_path = self.output_dir / filename
                        local_path.write_bytes(image_data)
                    except Exception as e:
                        logger.warning(f"Failed to decode base64 image: {e}")
                        local_path = None

                images.append({
                    "url": img_data.get("url"),
                    "local_path": str(local_path) if local_path else None,
                    "revised_prompt": img_data.get("revised_prompt", prompt),
                })

            return json.dumps({
                "prompt": prompt,
                "model": self.model,
                "size": size,
                "quality": quality,
                "style": style,
                "images": images
            }, ensure_ascii=False, indent=2)

        except Exception as e:
            logger.error(f"Image generation failed: {e}")
            return json.dumps({
                "error": str(e),
                "images": []
            }, ensure_ascii=False)


# 注册工具
def image_generation_tool(
    prompt: str,
    size: str = "1024x1024",
    quality: str = "standard",
    style: str = "vivid",
    n: int = 1,
    task_id: str = None
) -> str:
    """图像生成工具（简化版）

    使用 OpenAI DALL-E 模型根据文本描述生成图像。

    Args:
        prompt: 图像描述提示词（英文效果最佳）
        size: 图像尺寸 (1024x1024/1024x1792/1792x1024)
        quality: 图像质量 (standard/hd)
        style: 图像风格 (vivid/natural)
        n: 生成数量 (1-10)
        task_id: 任务 ID

    Returns:
        JSON 格式的生成结果，包含图像 URL 和本地路径
    """
    tool = ImageGenerationTool()
    return tool.generate(
        prompt=prompt,
        size=size,
        quality=quality,
        style=style,
        n=n,
        task_id=task_id
    )
