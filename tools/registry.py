"""工具中央注册表（重现版 6a：自注册模式）。"""

from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional

# ============================================================
# 中文学习注释：
# 作用：工具的中央注册表——register()/get_tool()/list_tools()，
#   外加 get_tool_to_toolset_map()（引擎/编排层查询用）。
# 为什么自注册模式：每个工具文件在模块级调用 registry.register(...)
#   自声明（schema + handler + 归属工具集）——加工具 = 一个文件 + 一段
#   注册，零样板；生产版 124 个工具都靠这个模式增长（见 07_工具系统）。
# 6a 范围：注册/查询/映射（数据面）；6b 加工具集分组与编排；
#   6c 加首批真实工具 + 引擎接入。
# ============================================================


@dataclass
class ToolEntry:
    """一个已注册工具的元数据。"""

    name: str                       # 工具名（模型调用标识，如 "get_weather"）
    toolset: str = "safe"           # 归属工具集（Commit 6b 用于分组过滤）
    schema: Optional[Dict[str, Any]] = None   # JSON Schema（工具参数声明）
    handler: Optional[Callable] = None        # 执行函数（接收 arguments dict）
    description: str = ""           # 一句话描述（模型选工具的依据）

    def to_openai_tool(self) -> Dict[str, Any]:
        """转成 OpenAI tools 协议格式（引擎组装 payload 用）。"""
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.schema or {"type": "object", "properties": {}},
            },
        }


_registry: Dict[str, ToolEntry] = {}


def register(
    name: str,
    toolset: str = "safe",
    schema: Optional[Dict[str, Any]] = None,
    handler: Optional[Callable] = None,
    description: str = "",
) -> ToolEntry:
    """注册（或覆盖）一个工具。

    为什么允许覆盖：插件/用户工具可替换内建实现（生产版同语义）。
    """
    entry = ToolEntry(
        name=name, toolset=toolset, schema=schema, handler=handler, description=description
    )
    _registry[name] = entry
    return entry


def get_tool(name: str) -> Optional[ToolEntry]:
    """按名取工具；不存在返回 None。"""
    return _registry.get(name)


def list_tools(toolset: Optional[str] = None) -> List[ToolEntry]:
    """列出全部（或某工具集下）的工具，按注册顺序。"""
    if toolset is None:
        return list(_registry.values())
    return [t for t in _registry.values() if t.toolset == toolset]


def get_tool_to_toolset_map() -> Dict[str, str]:
    """工具名 → 工具集 映射（引擎/编排层一次性查询用）。"""
    return {name: entry.toolset for name, entry in _registry.items()}