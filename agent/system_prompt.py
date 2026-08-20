"""Agent 核心层——系统提示构建。

中文学习注释：
生产版 system_prompt.py 拼接三部分内容：
1. stable: SOUL.md + 工具指导 + 平台提示
2. context: AGENTS.md/.cursorrules + 编码工作空间
3. volatile: skills index + memory snapshot + 时间戳
repro 版简化为只生成基本模板。
"""

from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Any, Dict, List, Optional

from hermes_constants import get_hermes_home, get_skills_dir

logger = logging.getLogger(__name__)


# 默认身份模板
DEFAULT_AGENT_IDENTITY = """\
你是一个名为 Hermes 的 AI 助手，由 Nous Research 开发。
你帮助开发者完成编程、研究和自动化任务。
你的特点是：代码能力强、思考严谨、尊重用户隐私。"""


def build_system_prompt(
    model: str = "",
    provider: str = "",
    platform: str = "",
    memory_hint: str = "",
    skills_hint: str = "",
) -> str:
    """构建系统提示（简化版）。

    生产版：~990 行，分 stable/context/volatile 三段拼接。
    repro 版：核心思路不变，简化为单段模板。
    """
    parts = [DEFAULT_AGENT_IDENTITY]

    # 平台提示（telegram 发送富文本，discord 支持 embed）
    if platform:
        parts.append(f"# 平台环境: {platform}")

    # 模型/提供商信息
    if model:
        parts.append(f"# 模型: {provider}/{model}")

    # 记忆提示
    if memory_hint:
        parts.append(f"\n## 记忆\n{memory_hint}")

    # 技能提示
    if skills_hint:
        parts.append(f"\n## 可用技能\n{skills_hint}")

    # 工具使用指导
    parts.append("""
## 工具使用规则
- 每次 API 调用都会携带所有工具 schema，请只调用已注册的工具
- 工具返回 JSON 字符串，解析后决定下一步
- 复杂任务可以调用多个工具并行处理
- 遇到不确定的情况，先 ask_user 确认""")

    return "\n\n".join(parts)


def drain_truncation_warnings() -> List[str]:
    """清空并返回截断警告列表（生产版用于 /usage 命令展示）。"""
    return []