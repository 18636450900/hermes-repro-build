"""显示逻辑模块（复现版补充）。

⚠️ [REPRO-ADDED] 此文件为复现版补充，生产版显示逻辑分散在 cli.py/banner.py/display.py。
【作用】渲染对话历史、工具调用、流式输出到终端。
【为什么需要】生产版 TUI 和 CLI 的共同显示层。
【实现策略】分层渲染：banner → 消息 → 工具调用 → 响应。
"""

import sys
from typing import Dict, List, Optional

# 终端颜色代码（ANSI escape codes）
COLOR_RESET = "\033[0m"
COLOR_BOLD = "\033[1m"
COLOR_DIM = "\033[2m"
COLOR_GREEN = "\033[92m"
COLOR_BLUE = "\033[94m"
COLOR_YELLOW = "\033[93m"
COLOR_RED = "\033[91m"
COLOR_CYAN = "\033[96m"

# Banner 样式
BANNER_BORDER = "━"
BANNER_WIDTH = 60


def render_banner(title: str = "Hermes Agent") -> str:
    """渲染应用标题 Banner。

    为什么独立函数：可复用于 CLI 和 TUI。
    
    Args:
        title: 标题文本
        
    Returns:
        str: Banner 字符串
    """
    # 计算内容宽度
    content_width = BANNER_WIDTH - 4  # 左右各留 2 字符
    title_padded = title.center(content_width)

    lines = [
        "",
        f"{COLOR_CYAN}{BANNER_BORDER * BANNER_WIDTH}{COLOR_RESET}",
        f"{COLOR_CYAN}{BANNER_BORDER} {COLOR_BOLD}{title_padded} {BANNER_BORDER}{COLOR_RESET}",
        f"{COLOR_CYAN}{BANNER_BORDER} {COLOR_DIM}Zero-to-Hermes Learning Path{BANNER_BORDER}{COLOR_RESET}",
        f"{COLOR_CYAN}{BANNER_BORDER * BANNER_WIDTH}{COLOR_RESET}",
        "",
    ]
    return "\n".join(lines)


def render_message(role: str, content: str, indent: int = 2) -> str:
    """渲染单条消息。

    为什么按 role 着色：快速区分用户/AI/工具消息。
    
    Args:
        role: 消息角色（user/assistant/tool/system）
        content: 消息内容
        indent: 缩进字符数
        
    Returns:
        str: 渲染后的消息字符串
    """
    prefix = " " * indent

    # 根据角色选择颜色和前缀
    role_colors = {
        "user": COLOR_GREEN,
        "assistant": COLOR_BLUE,
        "tool": COLOR_YELLOW,
        "system": COLOR_DIM,
    }
    role_prefix = {
        "user": "👤",
        "assistant": "🤖",
        "tool": "🔧",
        "system": "⚙️",
    }

    color = role_colors.get(role, COLOR_RESET)
    emoji = role_prefix.get(role, "")

    # 处理长消息（截断显示）
    if len(content) > 200:
        content = content[:197] + "..."

    lines = [
        f"{prefix}{color}{emoji} {role.upper()}: {COLOR_RESET}{content}",
    ]
    return "\n".join(lines)


def render_tool_call(tool_name: str, args: Dict, result: Optional[str] = None) -> str:
    """渲染工具调用。

    为什么显示参数和结果：方便调试和理解模型决策。
    
    Args:
        tool_name: 工具名称
        args: 工具参数
        result: 工具结果（可选）
        
    Returns:
        str: 渲染后的工具调用字符串
    """
    lines = [
        f"{COLOR_YELLOW}🔧 Tool Call: {tool_name}{COLOR_RESET}",
        f"   {COLOR_DIM}Args:{COLOR_RESET} {args}",
    ]

    if result is not None:
        # 截断结果显示
        result_str = str(result)[:100]
        if len(str(result)) > 100:
            result_str += "..."
        lines.append(f"   {COLOR_DIM}Result:{COLOR_RESET} {result_str}")

    return "\n".join(lines)


def render_streaming_chunk(chunk: str, first_chunk: bool = True) -> str:
    """渲染流式输出片段。

    为什么独立处理：流式输出需要特殊格式（无换行）。
    
    Args:
        chunk: 流式片段
        first_chunk: 是否为首个片段
        
    Returns:
        str: 渲染后的片段
    """
    if first_chunk:
        return f"{COLOR_BLUE}🤖 {COLOR_RESET}{chunk}", True
    return chunk, False


def render_thinking_indicator(iteration: int, tool_name: Optional[str] = None) -> str:
    """渲染思考指示器（spinner 效果）。

    为什么显示迭代次数：让用户了解进度。
    
    Args:
        iteration: 当前迭代次数
        tool_name: 当前工具名称（可选）
        
    Returns:
        str: 思考指示器字符串
    """
    spinner = ["⠋", "⠙", "⠹", "⠸", "⠼", "⠴", "⠦", "⠧"]
    spinner_idx = iteration % len(spinner)

    if tool_name:
        return f"{COLOR_CYAN}{spinner[spinner_idx]} {tool_name}{COLOR_RESET}"
    return f"{COLOR_CYAN}{spinner[spinner_idx]} Thinking...{COLOR_RESET}"


def render_progress_bar(current: int, total: int, width: int = 40) -> str:
    """渲染进度条。

    为什么显示进度：让用户了解任务完成度。
    
    Args:
        current: 当前进度
        total: 总进度
        width: 进度条宽度
        
    Returns:
        str: 进度条字符串
    """
    if total == 0:
        percent = 0
    else:
        percent = min(100, int(current / total * 100))

    filled = int(width * current / total) if total > 0 else 0
    bar = "█" * filled + "░" * (width - filled)

    return f"{COLOR_BLUE}[{bar}] {percent}%{COLOR_RESET}"


def render_summary(stats: Dict[str, any]) -> str:
    """渲染对话摘要。

    为什么显示统计：让用户了解对话规模。
    
    Args:
        stats: 统计数据字典
        
    Returns:
        str: 摘要字符串
    """
    lines = [
        "",
        f"{COLOR_DIM}{'─' * 40}{COLOR_RESET}",
        f"{COLOR_DIM}对话统计:{COLOR_RESET}",
        f"  轮次: {stats.get('iterations', 0)}",
        f"  工具调用: {stats.get('tool_calls', 0)}",
        f"  消息数: {stats.get('message_count', 0)}",
        f"  Token 使用: {stats.get('tokens_used', 0)}",
        f"{COLOR_DIM}{'─' * 40}{COLOR_RESET}",
    ]
    return "\n".join(lines)


class ConsoleRenderer:
    """终端渲染器类（面向对象封装）。

    为什么封装成类：便于状态管理和批量渲染。
    """

    def __init__(self, verbose: bool = True):
        self.verbose = verbose
        self._last_output = ""

    def print_banner(self):
        """打印 Banner。"""
        print(render_banner())

    def print_message(self, role: str, content: str):
        """打印消息。"""
        print(render_message(role, content))

    def print_tool_call(self, tool_name: str, args: Dict, result: Optional[str] = None):
        """打印工具调用。"""
        if self.verbose:
            print(render_tool_call(tool_name, args, result))

    def print_thinking(self, iteration: int, tool_name: Optional[str] = None):
        """打印思考指示器。"""
        if self.verbose:
            print(render_thinking_indicator(iteration, tool_name))

    def flush(self):
        """刷新输出缓冲区。"""
        sys.stdout.flush()


# 全局渲染器实例
_renderer = ConsoleRenderer()


def get_renderer() -> ConsoleRenderer:
    """获取全局渲染器实例。

    Returns:
        ConsoleRenderer: 全局渲染器
    """
    return _renderer


# 导出公共接口
__all__ = [
    "render_banner",
    "render_message",
    "render_tool_call",
    "render_streaming_chunk",
    "render_thinking_indicator",
    "render_progress_bar",
    "render_summary",
    "ConsoleRenderer",
    "get_renderer",
]
