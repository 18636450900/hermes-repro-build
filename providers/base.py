"""模型提供商档案（重现版）。"""

from dataclasses import dataclass, field
from typing import List

# ============================================================
# 中文学习注释：
# 作用：ProviderProfile——描述一个模型提供商「是谁」：名称、默认模型、
#   端点、是否需要密钥。是模型接入的最小契约。
# 为什么这么轻：大多数提供商走 OpenAI 兼容端点（Commit 4 的
#   chat_completions 传输），档案 + 通用传输即可接入——
#   协议特殊的才需要写专属适配器（生产版 *adapter.py 的思路）。
# ============================================================


@dataclass
class ProviderProfile:
    name: str                       # 唯一标识（如 "openai"、"openrouter"）
    default_model: str              # 默认模型名
    base_url: str                   # API 端点（None 表示用官方默认）
    requires_api_key: bool = True   # 是否必须填密钥
    models: List[str] = field(default_factory=list)  # 可选：该提供商支持的模型清单

    def describe(self) -> str:
        """一行人类可读描述（CLI 列表展示用）。"""
        models = ", ".join(self.models[:5]) or self.default_model
        need_key = "需密钥" if self.requires_api_key else "免密钥"
        return f"{self.name}（默认 {self.default_model}，{need_key}）: {models}"