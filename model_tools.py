"""工具编排层（重现版 6b）。"""

from typing import Any, Dict, List, Optional

from tools.registry import ToolEntry, get_tool, list_tools
from toolsets import resolve_toolset

# ============================================================
# 中文学习注释：
# 作用：引擎与工具注册表之间的「薄编排层」——
#   get_tool_definitions()：按启用的工具集过滤出模型可见的 schema 列表；
#   dispatch()：按名字分发到 handler。
# 为什么是薄层：真正的注册/实现在 tools/registry 与各工具文件，
#   这里只做查询 + 过滤 + 分发——调用链短、debug 路径清晰（生产版同，
#   见 07_工具系统_TOOLS.md 的 model_tools.py）。
# ============================================================


def get_tool_definitions(
    enabled_toolsets: Optional[List[str]] = None,
) -> List[Dict[str, Any]]:
    """按启用的工具集过滤，返回 OpenAI tools 协议格式列表。

    enabled_toolsets 为 None 时返回全部注册工具（调试/兜底）。
    为什么工具集过滤在这里做：引擎只传「启用的工具集」，具体哪些工具
    可见由编排层裁决——引擎不感知工具集细节。
    """
    if enabled_toolsets is None:
        return [t.to_openai_tool() for t in list_tools()]

    allowed: set[str] = set()
    for ts in enabled_toolsets:
        allowed.update(resolve_toolset(ts))

    return [t.to_openai_tool() for t in list_tools() if t.name in allowed]


def dispatch(name: str, arguments: Dict[str, Any]) -> str:
    """分发工具调用到 handler，返回字符串结果（引擎 _execute_tool 的接口）。

    为什么异常在这里捕获：handler 抛错时给引擎一个可回填的错误文本，
    而不是让整轮对话崩溃（与引擎 _execute_tool 的容错语义一致）。
    """
    entry: Optional[ToolEntry] = get_tool(name)
    if entry is None or entry.handler is None:
        return f"工具 <{name}> 未注册（占位结果）"
    try:
        result = entry.handler(arguments)
        return result if isinstance(result, str) else str(result)
    except Exception as exc:
        return f"工具 <{name}> 执行失败: {exc}"